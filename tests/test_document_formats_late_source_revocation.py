"""Real completed results cannot restore removed or revised source authority."""
import json
import sqlite3
import subprocess
import sys
from copy import deepcopy

import pytest

from document_helpers import observe
from test_document_formats_late_source import PathCreator
from test_document_formats_late_result import retry_args
from test_document_formats_retry import ENGINE, DATA, FONT, keep

pytestmark = pytest.mark.skipif(not all((ENGINE, DATA, FONT)), reason='requires actual prepared OCR assets')


def guarded_creator(tmp_path, owner, monkeypatch):
    c = PathCreator(tmp_path, owner, monkeypatch)
    monkeypatch.setenv('SMM_008_LATE_SOURCE_ROOT', str(c.server.root))
    c.env['SMM_008_LATE_SOURCE_ROOT'] = str(c.server.root)
    with (c.server.hooks / 'sitecustomize.py').open('a', encoding='utf-8') as hook:
        hook.write('from document_formats_late_source_observer import install\ninstall()\n')
    return c


def start_guard(c, items):
    paths = [item['path'] for item in items]
    c.env['SMM_008_RESTART_DENY'] = json.dumps(list(map(str, paths)))
    forbidden = subprocess.run([sys.executable, '-B', '-c',
        'from pathlib import Path;import sys;Path(sys.argv[1]).read_bytes()', str(paths[0])],
        env=c.env, capture_output=True, timeout=10)
    assert forbidden.returncode != 0 and b'restart source read denied' in forbidden.stderr
    keep('late-source/deny.stderr', forbidden.stderr)
    (c.server.root / 'late-source-allowed').write_bytes(b'allowed')
    (c.server.root / 'sources' / 'observer-probe.txt').write_bytes(b'protected')
    (c.server.root / 'late-source-protect').touch()
    probe = c.server.client.post('/__test_late_source_probe')
    assert probe.status_code == 200 and probe.json() == {
        'pid': c.server.serving_stamp['pid'], 'blocked': 'source', 'allowed': 'ordinary-file'}
    observe('late-source-guard-control', probe.json())
    def state():
        audit = c.server.root / 'cli-audit.jsonl'
        return {'cli_opens': [json.loads(l) for l in audit.read_bytes().splitlines() if json.loads(l)['event'] == 'open'],
                'all_owner_opens': (c.server.root / 'late-source-opens.jsonl').read_bytes()}
    baseline = state()
    for path in paths: path.unlink()
    return lambda: state() == baseline


def preserve_guards(c):
    for name in ('cli-audit.jsonl', 'late-source-opens.jsonl'):
        path = c.server.root / name
        if path.exists(): keep('late-source/' + name, path.read_bytes())


def reject_old_views(c, item):
    old = item['old'];body = {**c.server.context, 'reference': old['reference']}
    for fields in ({'view': 'text'}, {'view': 'original-info'},
                   *({'view': 'table', 'table_id': t['table_id']} for t in old['tables'])):
        r = c.server.client.post(c.server.prefix + '/documents/read', json={**body, **fields})
        observe('revoked-source-old-read', {'id': item['id'], 'fields': fields, 'status': r.status_code, 'response': r.json()})
        assert r.status_code == 400
    r = c.server.client.post(c.server.prefix + '/documents/original', json=body)
    observe('revoked-source-old-original', {'id': item['id'], 'status': r.status_code, 'response': r.json()})
    assert r.status_code == 400


@pytest.mark.parametrize('owner', ['local', 'hub'])
@pytest.mark.parametrize('action', ['last', 'revision'])
def test_completed_result_cannot_restore_revoked_original_authorizations(tmp_path, owner, action, monkeypatch):
    c = guarded_creator(tmp_path, owner, monkeypatch)
    try:
        c.start();targets = [];controls = []
        for group, project in enumerate(c.projects):
            control = c.prepare(project, owner[0] + 'vc' + str(group), 'ready')
            controls.append((control, c.full(control, 1), deepcopy(c.entry(control))))
            for status in ('ready', 'partial'):
                for index in (1, 2):
                    item = c.prepare(project, owner[0] + 'v' + str(group) + status[0] + str(index), status)
                    item['old'] = c.full(item, 1);targets.append(item)
        revision = c.cli('processing-status')['config']['revision']
        c.cli('processing-configure', '--expected-revision', revision, '--ocr-executable', ENGINE,
              '--ocr-data-dir', DATA, '--languages', 'chi_sim+eng')
        guards_unchanged = start_guard(c, [*targets, *(i for i, _, _ in controls)])
        for item in targets:
            target = c.entry(item)['retry_target'];c.arm(item, 1)
            child, _ = c.start_cli(*retry_args(item, target))
            latest = c.wait(lambda: (a if (a := c.entry(item)['latest_attempt'])['attempt_id'] != target['expected_attempt_id'] else None),
                            'saved retry did not start')
            marker = c.wait_gate(item, 1, latest['attempt_id'])
            for sid in item['sources']:
                if action == 'last': c.server.call('DELETE', '/documents/sources/' + sid, c.server.context if owner == 'hub' else None)
                else:
                    c.server.call('PUT', '/documents/sources/' + sid,
                        {**c.server.context, 'project_ids': [item['project']['id']], 'exclude': [item['path'].name], 'recursive': True})
            sources = {s['id']: s for s in c.call('GET', '/documents/sources')}
            expected = {sid: deepcopy(sources[sid]) for sid in item['sources'] if sid in sources}
            if action == 'last': assert expected == {}
            else:
                assert set(expected) == set(item['sources'])
                assert all(s['revision'] == 2 and s['status'] == 'pending' and s['refresh_id'] is None for s in expected.values())
            with sqlite3.connect(c.server.db.as_uri() + '?mode=ro', uri=True) as db:
                assert db.execute('SELECT count(*) FROM document_capture_authorizations a JOIN document_sources s '
                    'ON s.id=a.source_id AND s.revision=a.revision WHERE a.capture_id=? AND a.active=1',
                    (target['capture_id'],)).fetchone()[0] == 0
            reject_old_views(c, item)
            c.release(marker);c.finish_cli(child, success=False)
            current = {s['id']: s for s in c.call('GET', '/documents/sources')}
            assert {sid: current[sid] for sid in item['sources'] if sid in current} == expected
            with sqlite3.connect(c.server.db.as_uri() + '?mode=ro', uri=True) as db:
                attempt = db.execute('SELECT state,error FROM document_processing_attempts WHERE id=?', (latest['attempt_id'],)).fetchone()
                assert attempt[0] == 'failed' and attempt[1]
                state = db.execute('SELECT d.version,s.processing_version,s.current_capture,s.latest_attempt '
                    'FROM documents d JOIN document_snapshot_state s ON s.document_pk=d.pk WHERE d.id=?', (item['id'],)).fetchone()
                assert state == (1, 1, target['capture_id'], latest['attempt_id'])
                count = db.execute('SELECT count(*) FROM document_processing_attempts').fetchone()[0]
            stale = {**target, 'expected_attempt_id': latest['attempt_id']}
            c.cli(*retry_args(item, stale), success=False)
            with sqlite3.connect(c.server.db.as_uri() + '?mode=ro', uri=True) as db:
                assert db.execute('SELECT count(*) FROM document_processing_attempts').fetchone()[0] == count
            reject_old_views(c, item)
            query = item['versions'][1][1]['words'][0].split()[0]
            hits = c.call('POST', '/documents/search', {**c.server.context, 'query': query, 'scope': 'project',
                'project_id': item['project']['id'], 'limit': 50, **({'local': True} if owner == 'local' else {})})['results']
            assert hits == []
            for control, saved, entry in controls:
                assert c.entry(control) == entry and c.full(control, 1, reference=saved['reference']) == saved
            assert guards_unchanged()
            observe('post-result-source-revoked', {'owner': owner, 'action': action, 'id': item['id'],
                'original': target, 'marker': marker, 'sources_after_action': expected, 'attempt': attempt})
        observe('post-result-source-revocations-complete', {'owner': owner, 'action': action,
            'targets': [i['id'] for i in targets], 'controls': [i['id'] for i, _, _ in controls]})
    finally:
        preserve_guards(c);c.close()
