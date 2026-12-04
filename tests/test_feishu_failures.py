"""Official CLI 1.0.58 typed errors, bounded retries and durable source progress."""
import json
import subprocess
from types import SimpleNamespace

import pytest

from smm_local import feishu_cli
from smm_local.core import Archive
from smm_local.feishu_cli import FeishuCLI, FeishuError
from feishu_fixture import Rig


SECRET = 'synthetic-secret-must-not-be-exposed'


def failure(command, error):
    return subprocess.CompletedProcess(command, 4, b'', json.dumps({
        'ok': False, 'identity': 'user', 'error': {**error, 'message': SECRET},
    }).encode())


@pytest.mark.parametrize('error,code,retryable', [
    ({'type': 'network', 'subtype': 'transport', 'retryable': True}, 'network', True),
    ({'type': 'network', 'subtype': 'tls'}, 'network', False),
    ({'type': 'network', 'retryable': 'true'}, 'network', False),
    ({'type': 'authentication', 'subtype': 'token_missing'}, 'authorization', False),
    ({'type': 'authorization', 'subtype': 'missing_scope'}, 'permission', False),
    ({'type': 'config', 'subtype': 'not_configured'}, 'dependency', False),
    ({'type': 'api', 'subtype': 'rate_limit', 'retryable': True}, 'rate_limit', True),
    ({'type': 'api', 'subtype': 'rate_limit'}, 'rate_limit', True),
    ({'type': 'unknown', 'retryable': True}, 'upstream', False),
    ({'type': [], 'retryable': True}, 'upstream', False),
    ({'code': 230001, 'type': 'network', 'retryable': True}, 'pagination', False),
    ({'code': 99991663}, 'authorization', False),
    ({'code': 99991672}, 'permission', False),
    ({'code': 99991400}, 'rate_limit', True),
])
def test_cli_typed_and_legacy_errors_are_safe(tmp_path, error, code, retryable):
    client = FeishuCLI({'cli': 'controlled-cli', 'config_dir': str(tmp_path)},
                       runner=lambda command, **kw: failure(command, error))
    with pytest.raises(FeishuError) as result:
        client._run(['api', 'GET', '/open-apis/im/v1/messages'])
    assert result.value.code == code
    assert result.value.retryable is retryable
    assert SECRET not in str(result.value) and SECRET not in json.dumps(result.value.result())


class Clock:
    def __init__(self):
        self.value = 0.0

    def monotonic(self):
        return self.value

    def sleep(self, seconds):
        assert 0 < seconds <= 60
        self.value += seconds


def clock_for(monkeypatch):
    clock = Clock()
    monkeypatch.setattr(feishu_cli, 'time', SimpleNamespace(
        monotonic=clock.monotonic, sleep=clock.sleep, time=lambda:1700000000+clock.value))
    return clock


@pytest.mark.parametrize('category,subtype,expected,attempts,retryable', [
    ('network', 'transport', 'network', 4, True),
    ('api', 'rate_limit', 'rate_limit', 4, True),
    ('api', 'rate_limit', 'rate_limit', 4, None),
    ('authentication', 'token_missing', 'authorization', 1, False),
])
def test_exhausted_cli_error_preserves_page_and_other_source_then_resumes(
        tmp_path, monkeypatch, category, subtype, expected, attempts, retryable):
    clock = clock_for(monkeypatch)
    monkeypatch.setattr('smm_local.feishu.time.time',lambda:1700000000)
    rig = Rig(Archive(tmp_path/'archive.sqlite3'), tmp_path/'config')
    rig.configure()
    sources = rig.choose('group-a', 'human-dm')
    original = rig.runner
    failed_reads = []
    blocked = True

    def runner(command, **kw):
        result = original(command, **kw)
        if 'api' in command and '/open-apis/im/v1/messages' in command:
            params = json.loads(command[-1])
            if (blocked and params['container_id'] == 'group-a'
                    and params.get('page_token') == '2'):
                failed_reads.append(clock.value)
                assert len(failed_reads) <= attempts
                error = {'type': category, 'subtype': subtype}
                if retryable is not None:
                    error['retryable'] = retryable
                return failure(command, error)
        return result

    rig.runner = runner
    job = rig.sync(full=True)
    state = rig.manager.status()
    by_chat = {source['chat_id']: source for source in state['sources']}
    assert job['status'] == 'failed'
    assert by_chat['group-a']['status'] == ('needs_authorization' if expected == 'authorization' else 'failed')
    assert json.loads(by_chat['group-a']['error'])['code'] == expected
    assert by_chat['group-a']['last_full'] is None
    assert by_chat['human-dm']['status'] == 'complete'
    assert len(failed_reads) == attempts
    if attempts == 4:
        assert all(b > a for a,b in zip(failed_reads, failed_reads[1:]))
    with rig.db.connect() as con:
        retained = {row[0] for row in con.execute(
            'SELECT message_id FROM feishu_message_metadata WHERE source=?', (sources[0]['id'],))}
        assert retained == {m['message_id'] for m in rig.state['chat']['group-a'][:2]}
        assert con.execute('SELECT cursor FROM feishu_sources WHERE id=?', (sources[0]['id'],)).fetchone()[0] == '2'
    assert SECRET not in json.dumps(state)

    blocked = False
    resumed = rig.sync(full=True)
    assert resumed['id'] == job['id'] and resumed['upper_ms'] == job['upper_ms']
    assert resumed['status'] == 'complete'
    for source in sources:
        messages = rig.db.read(source['conversation_id'])['messages']
        assert len(messages) == len(rig.expected(source['chat_id']))
        assert {m['feishu']['message_id'] for m in messages} == rig.expected(source['chat_id'])
        truth = {m['message_id']: json.loads(m['body']['content'])['text']
                 for m in rig.state['chat'][source['chat_id']]}
        for tid in {m.get('thread_id') for m in rig.state['chat'][source['chat_id']]} - {None}:
            truth.update({m['message_id']: json.loads(m['body']['content'])['text']
                          for m in rig.state['thread'][tid]})
        assert {m['feishu']['message_id']: m['text'] for m in messages} == truth


@pytest.mark.parametrize('fault', ['network', 'rate_limit', 'timeout'])
def test_transient_read_can_succeed_on_last_allowed_attempt(tmp_path, monkeypatch, fault):
    clock = clock_for(monkeypatch)
    rig = Rig(Archive(tmp_path/'archive.sqlite3'), tmp_path/'config')
    rig.configure()
    client = rig.manager._client()
    original = client.runner
    reads = []

    def runner(command, **kw):
        if 'api' in command:
            reads.append(clock.value)
            assert len(reads) <= 4
            if len(reads) <= 3:
                if fault == 'timeout':
                    raise subprocess.TimeoutExpired(command, 60)
                return failure(command, {'type': 'network' if fault == 'network' else 'api',
                                         'subtype': 'transport' if fault == 'network' else 'rate_limit',
                                         'retryable': True})
        return original(command, **kw)

    client.runner = runner
    page = client.messages('chat', 'group-a', upper_ms=10000)
    assert len(reads) == 4
    assert all(b > a for a,b in zip(reads, reads[1:]))
    assert page['items'] == rig.state['chat']['group-a'][:2]
    assert page['has_more'] is True and page['page_token'] == '2'


def test_network_backoff_is_cancellable_before_another_read(tmp_path, monkeypatch):
    clock = clock_for(monkeypatch)
    rig = Rig(Archive(tmp_path/'archive.sqlite3'), tmp_path/'config')
    rig.configure()
    client = rig.manager._client()
    client.cancelled = lambda: clock.value >= .1
    original = client.runner
    reads = []

    def runner(command, **kw):
        if 'api' in command:
            reads.append(command)
            return failure(command, {'type': 'network', 'subtype': 'transport', 'retryable': True})
        return original(command, **kw)

    client.runner = runner
    with pytest.raises(FeishuError) as result:
        client.messages('chat', 'group-a')
    assert result.value.code == 'stopped'
    assert len(reads) == 1 and clock.value <= 60
