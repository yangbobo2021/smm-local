"""Project upload pause preserves legitimate local publication and cold privacy."""
from copy import deepcopy
import json
from pathlib import Path

import pytest

from document_helpers import observe
from document_formats_late_result import sha
from smm_local import federation
from smm_local.core import Archive
from test_document_formats_late_source_revocation import guarded_creator, preserve_guards, start_guard
from test_document_formats_retry import ENGINE, DATA, FONT, keep
from test_document_formats_upload_restart import Server

pytestmark = pytest.mark.skipif(not all((ENGINE, DATA, FONT)), reason='requires actual prepared OCR assets')


def remote_bundle(c, hub, item, version, reference=None):
    """Compare every supported view against independently checked creator output."""
    if c.entry(item)['version'] == version:
        local = c.full(item, version)
        item.setdefault('local_views', {})[version] = deepcopy(local)
    else:
        local = item['local_views'][version]
    raw = item['versions'][version][0]
    origin = {'device_id': c.device_id, 'archive_id': c.archive_id, 'document_id': item['id']}
    hits = hub.call('POST', '/documents/search', {**hub.context,
        'query': item['versions'][version][1]['words'][0].split()[0], 'limit': 50}).json()['results']
    own = [h for h in hits if h['origin'] == origin];assert len(own) == 1
    hit = own[0];reference = reference or hit['reference'];body = {**hub.context, 'reference': reference}
    identity = {k: local['text'][k] for k in ('origin', 'version', 'processing_version', 'sha256',
        'text_sha256', 'result_sha256', 'format')}
    assert all(hit[k] == v for k, v in identity.items())
    text = hub.call('POST', '/documents/read', {**body, 'start': 0, 'end': len(local['text']['text'])}).json()
    assert text['id'] == hit['id']
    assert all(text[k] == v for k, v in identity.items())
    for k in ('text', 'tables', 'locations', 'coverage', 'profile', 'processing_status'):
        assert text[k] == local['text'][k]
    for table in local['tables']:
        view = hub.call('POST', '/documents/read', {**body, 'view': 'table', 'table_id': table['table_id'],
            'row_start': 1, 'row_end': table['rows'] + 1, 'column_start': 1,
            'column_end': table['columns'] + 1}).json()
        assert view['id'] == hit['id']
        assert all(view[k] == v for k, v in identity.items())
        for k in ('table_id', 'location', 'rows', 'columns', 'header_rows', 'cells', 'window', 'header_context'):
            assert view[k] == table[k]
    info = hub.call('POST', '/documents/read', {**body, 'view': 'original-info'}).json()
    assert info['id'] == hit['id']
    assert all(info[k] == v for k, v in identity.items())
    assert info['available'] and info['bytes'] == len(raw)
    downloaded = hub.call('POST', '/documents/original', body).content
    assert downloaded == raw;keep('late-pause/downloads/' + sha(raw), downloaded)
    observe('late-pause-remote-complete', {'origin': origin, 'hit': hit, 'text': text, 'info': info})
    return reference


def policy(c, project, enabled):
    status = c.call('GET', '/documents/sync-status')
    row, = [p for p in status['projects'] if p['project_id'] == project['id']]
    result = c.call('POST', '/documents/sync-policy', {'project_key': row['project_key'], 'enabled': enabled,
        'expected_hub_id': status['hub_id'], 'expected_generation': row['generation']})
    current, = [p for p in result['projects'] if p['project_id'] == project['id']]
    assert current['enabled'] is enabled and current['generation'] == row['generation'] + 1
    return result


def test_paused_projects_still_publish_locally_but_send_no_cold_bundle(tmp_path, monkeypatch):
    # TC-008-post-result-pause. Q is independent: it never supports paused targets.
    hub = Server(tmp_path / 'receiver', 'hub');hub.db = hub.root / 'smm-hub.sqlite3'
    readonly = hub.root / 'zero-processing.jsonl'
    direct = hub.root / 'direct-processing.jsonl'
    monkeypatch.setenv('SMM_008_WEB_READ_ONLY', str(readonly))
    monkeypatch.setenv('SMM_008_RECEIVER_NO_PROCESSING', str(direct))
    with (hub.hooks / 'sitecustomize.py').open('a', encoding='utf-8') as output:
        output.write('from document_formats_receiver_no_processing import install\ninstall()\n')
    c = None;wire = None
    try:
        hub.start()
        probe = hub.client.post('/__test_processing_probe')
        assert probe.status_code == 200 and set(probe.json()['blocked']) == {'processing', 'subprocess'}
        zero_before = readonly.read_bytes();observe('late-pause-receiver-guard', probe.json())
        probe = hub.client.post('/__test_direct_receiver_guard')
        assert probe.status_code == 200 and len(probe.json()['blocked']) == 10
        assert probe.json()['pid'] == hub.serving_stamp['pid']
        direct_before = direct.read_bytes();assert len(direct_before.splitlines()) == 10
        observe('late-pause-direct-receiver-guard', probe.json())
        monkeypatch.delenv('SMM_008_WEB_READ_ONLY')
        monkeypatch.delenv('SMM_008_RECEIVER_NO_PROCESSING')
        c = guarded_creator(tmp_path, 'local', monkeypatch)
        wire = c.server.root / 'outbound';wire.mkdir()
        monkeypatch.setenv('SMM_008_PAUSE_WIRE', str(wire));monkeypatch.setenv('SMM_008_PAUSE_HUB_PORT', str(hub.port))
        c.env.update(SMM_008_PAUSE_WIRE=str(wire), SMM_008_PAUSE_HUB_PORT=str(hub.port))
        hook = 'from document_formats_pause_wire import install\ninstall()\n'
        with (c.server.hooks / 'sitecustomize.py').open('a', encoding='utf-8') as output: output.write(hook)
        c.start()
        token = c.server.root / 'task-token';token.write_text(hub.token, encoding='ascii')
        db = Archive(c.server.db)
        configured = federation.configure_hub(db, 'http://127.0.0.1:' + str(hub.port), 'pause sender', str(token))
        assert configured['connected'];c.device_id = federation.hub_config(db)['device_id']
        targets = [];controls = []
        for group, project in enumerate(c.projects):
            control = c.prepare(project, 'pc' + str(group), 'ready');controls.append(control)
            for status in ('ready', 'partial'):
                for index in (1, 2): targets.append(c.prepare(project, 'pp' + str(group) + status[0] + str(index), status))
            policy(c, project, True)
        q = c.call('POST', '/projects', {'name': 'independent allowed Q'})
        positive = c.prepare(q, 'pqpositive', 'ready');policy(c, q, True)
        c.call('POST', '/documents/sync', {})
        for item in [*targets, *controls, positive]: item['remote_old'] = remote_bundle(c, hub, item, 1)
        held = []
        for item in targets:
            old = c.entry(item);item['path'].write_bytes(item['versions'][2][0]);c.arm(item, 2)
            child, _ = c.start_cli('refresh', '--source-id', item['sources'][1])
            attempt = c.wait(lambda: (a if (a := c.entry(item)['latest_attempt'])['capture_id'] != old['latest_attempt']['capture_id'] else None), 'new candidate absent')
            item['capture_raw'][attempt['capture_id']] = sha(item['versions'][2][0])
            marker = c.wait_gate(item, 2, attempt['attempt_id']);held.append((item, child, attempt, marker))
        def events():
            return [json.loads(line) for line in (wire / 'events.jsonl').read_bytes().splitlines()]
        cold = []
        for item, _, _, marker in held:
            raw = item['versions'][2][0]
            canonical = (c.server.root / '.document-snapshots/results' / marker['result_sha256']).read_bytes()
            cold.append({'id': item['id'], 'raw': raw, 'canonical': canonical,
                'raw_sha256': sha(raw), 'result_sha256': sha(canonical),
                'text': json.loads(canonical)['text'], 'anchor': item['versions'][2][1]['words'][0]})
        # Check the entire observed lifetime, including held-but-still-allowed
        # preparation. A prior cache leak must not masquerade as pause privacy.
        def no_cold(records):
            for event in records:
                b = (wire / event['sha256']).read_bytes()
                assert len(b) == event['bytes'] and sha(b) == event['sha256']
                for item in cold:
                    for secret in (item['raw'], item['canonical'], item['raw_sha256'].encode(),
                                   item['result_sha256'].encode(), item['text'].encode(), item['anchor'].encode()):
                        assert secret not in b
        no_cold(events())
        snapshot_root = hub.root / '.document-snapshots'
        prior = {}
        for path in snapshot_root.rglob('*'):
            if path.is_file() and not path.is_symlink():
                body = path.read_bytes();prior[path.relative_to(snapshot_root).as_posix()] = {'bytes': len(body), 'sha256': sha(body)}
                for item in cold:
                    assert item['raw_sha256'] not in path.name and item['result_sha256'] not in path.name
                    assert item['raw_sha256'].encode() not in body and item['result_sha256'].encode() not in body
                    assert item['raw'] not in body and item['canonical'] not in body
        observe('late-pause-cold-receiver-before-pause', {'inventory': prior,
            'cold': [{k: v for k, v in item.items() if k not in {'raw', 'canonical', 'text'}} for item in cold],
            'lifetime_wire': events()})
        before_pause = len(events())
        for project in c.projects: policy(c, project, False)
        for item, child, attempt, marker in held:
            c.release(marker);c.finish_cli(child, success=True)
            c.published(item, {'capture_id': attempt['capture_id'], 'attempt_id': attempt['attempt_id']}, 2, 2)
            c.full(item, 2)
        c.call('POST', '/documents/sync', {})
        for item in [*targets, *controls]: remote_bundle(c, hub, item, 1, item['remote_old'])
        positive['path'].write_bytes(positive['versions'][2][0]);c.cli('refresh', '--source-id', positive['sources'][1])
        e = c.entry(positive);positive['capture_raw'][e['latest_attempt']['capture_id']] = sha(positive['versions'][2][0])
        c.published(positive, {'capture_id': e['latest_attempt']['capture_id'], 'attempt_id': e['latest_attempt']['attempt_id']}, 2, 2)
        c.call('POST', '/documents/sync', {});remote_bundle(c, hub, positive, 2)
        paused = events()[before_pause:];assert paused
        bodies = [(wire / e['sha256']).read_bytes() for e in paused]
        assert all(len(b) == e['bytes'] and sha(b) == e['sha256'] for b, e in zip(bodies, paused, strict=True))
        no_cold(events())
        assert positive['versions'][2][0] in bodies, 'allowed independent Q must exercise the same actual wire observer'
        qresult = c.entry(positive)['published_snapshot']['result_sha256']
        assert (c.server.root / '.document-snapshots/results' / qresult).read_bytes() in bodies
        guard_unchanged = start_guard(c, [*targets, *controls, positive])
        for project in c.projects: policy(c, project, True)
        c.call('POST', '/documents/sync', {})
        for item in targets:
            remote_bundle(c, hub, item, 2)
            for fields in ({'view': 'text'}, {'view': 'original-info'}, *({'view': 'table', 'table_id': t['table_id']} for t in item['local_views'][1]['tables'])):
                response = hub.client.post('/v1/documents/read', json={**hub.context, 'reference': item['remote_old'], **fields})
                assert response.status_code == 400
                observe('late-pause-oldref', {'id': item['id'], 'fields': fields, 'status': response.status_code, 'response': response.json()})
            response = hub.client.post('/v1/documents/original', json={**hub.context, 'reference': item['remote_old']})
            assert response.status_code == 400;observe('late-pause-oldraw', {'id': item['id'], 'status': response.status_code})
        for item in controls: remote_bundle(c, hub, item, 1, item['remote_old'])
        remote_bundle(c, hub, positive, 2)
        assert guard_unchanged() and readonly.read_bytes() == zero_before and direct.read_bytes() == direct_before
        observe('late-pause-complete', {'targets': [i['id'] for i in targets], 'controls': [i['id'] for i in controls],
            'allowed_Q': positive['id'], 'paused_wire_events': paused, 'receiver_guard_unchanged': True})
    finally:
        try:
            if c is not None:
                try:
                    preserve_guards(c)
                    if wire is not None:
                        for path in wire.iterdir():
                            if path.is_file(): keep('late-pause/wire/' + path.name, path.read_bytes())
                finally:
                    c.close()
        finally:
            try:
                if readonly.exists(): keep('late-pause/receiver-guard.jsonl', readonly.read_bytes())
                if direct.exists(): keep('late-pause/direct-receiver-guard.jsonl', direct.read_bytes())
            finally:
                hub.stop()
