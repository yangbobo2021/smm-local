"""Project upload pause preserves legitimate local publication and cold privacy."""
from copy import deepcopy
import json
import os
from pathlib import Path
import stat
import sys

import pytest

from document_helpers import observe
from document_formats_late_result import sha
from smm_local import federation
from smm_local.archive_protocol import digest
from smm_local.core import Archive
from test_document_formats_late_source_revocation import guarded_creator, preserve_guards, start_guard
from test_document_formats_retry import ENGINE, DATA, FONT, keep
from test_document_formats_upload_restart import Server

pytestmark = pytest.mark.skipif(not all((ENGINE, DATA, FONT)), reason='requires actual prepared OCR assets')


def receiver_mutex_names(archive):
    return {'capacity.lock', 'upload-queue.lock', 'reclamation/metadata.lock',
            'services/hub-processing-' + digest(str(archive.resolve())) + '.lock'}


def cold_receiver_inventory(root, cold, native_mutexes=()):
    protected = [value for item in cold for value in
        (item['raw_sha256'].encode(), item['result_sha256'].encode(), item['raw'], item['canonical'])]
    prior = {};deferred = []
    for path in root.rglob('*'):
        if not path.is_file() or path.is_symlink():continue
        for item in cold:
            assert item['raw_sha256'] not in path.name and item['result_sha256'] not in path.name
        relative = path.relative_to(root).as_posix()
        if relative in native_mutexes:
            info = path.lstat()
            # Windows denies reads of another handle's locked byte. These
            # exact protocol mutexes contain one NUL, never document data.
            # Length alone excludes every protected value while they are live;
            # their identity and actual byte are verified after service stop.
            assert stat.S_ISREG(info.st_mode) and info.st_size == 1
            assert all(len(value) > info.st_size for value in protected)
            deferred.append({'path': str(path), 'device': info.st_dev, 'inode': info.st_ino})
            prior[relative] = {'bytes': 1, 'native_coordination_byte': True,
                               'body_read': 'deferred_until_service_stopped'}
        else:
            body = path.read_bytes()
            assert all(value not in body for value in protected)
            prior[relative] = {'bytes': len(body), 'sha256': sha(body)}
    return prior, deferred


def verify_deferred_mutex_bytes(deferred):
    rows = []
    for entry in deferred:
        path = Path(entry['path']);info = path.lstat()
        assert stat.S_ISREG(info.st_mode) and (info.st_dev, info.st_ino, info.st_size) == (
            entry['device'], entry['inode'], 1)
        body = path.read_bytes();assert body == b'\0'
        rows.append({**entry, 'bytes': 1, 'sha256': sha(body), 'actual_body_hex': body.hex()})
    return rows


@pytest.mark.parametrize('condition', ['valid', 'wrong-byte', 'oversize', 'foreign', 'unreadable-foreign', 'replaced'])
def test_cold_inventory_mutex_observer_rejects_hidden_or_changed_bytes(tmp_path, monkeypatch, condition):
    root = tmp_path/'snapshots';root.mkdir();lock = root/'upload-queue.lock';lock.write_bytes(b'\0')
    cold = [{'raw': b'cold-original', 'canonical': b'{"text":"cold-result"}',
             'raw_sha256': sha(b'cold-original'), 'result_sha256': sha(b'cold-result')}]
    allowed = receiver_mutex_names(tmp_path/'archive.sqlite3')
    if condition == 'oversize':
        lock.write_bytes(cold[0]['raw'])
        with pytest.raises(AssertionError):cold_receiver_inventory(root, cold, allowed)
        return
    if condition in {'foreign', 'unreadable-foreign'}:
        foreign = root/'services'/('hub-processing-' + 'f'*64 + '.lock');foreign.parent.mkdir()
        foreign.write_bytes(cold[0]['canonical'] if condition == 'foreign' else b'\0')
        original = Path.read_bytes
        def guarded(path):
            if path == foreign and condition == 'unreadable-foreign':raise PermissionError('unknown file remains a hard failure')
            return original(path)
        monkeypatch.setattr(Path, 'read_bytes', guarded)
        with pytest.raises(AssertionError if condition == 'foreign' else PermissionError):
            cold_receiver_inventory(root, cold, allowed)
        return
    payload = root/'raw';payload.write_bytes(b'legitimate published bytes')
    original = Path.read_bytes;reads = []
    def guarded(path):
        reads.append(path)
        if path == lock:raise PermissionError('simulated live native byte lock')
        return original(path)
    monkeypatch.setattr(Path, 'read_bytes', guarded)
    inventory, deferred = cold_receiver_inventory(root, cold, allowed)
    assert lock not in reads and payload in reads and inventory['raw']['sha256'] == sha(payload.read_bytes())
    monkeypatch.setattr(Path, 'read_bytes', original)
    if condition == 'wrong-byte':lock.write_bytes(b'x')
    if condition == 'replaced':
        replacement = root/'replacement';replacement.write_bytes(b'\0');replacement.replace(lock)
    if condition == 'valid':assert verify_deferred_mutex_bytes(deferred)[0]['actual_body_hex'] == '00'
    else:
        with pytest.raises(AssertionError):verify_deferred_mutex_bytes(deferred)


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
    # choose() synchronously sends this project's saved document set as well.
    result = c.server.call('POST', '/documents/sync-policy', {'project_key': row['project_key'], 'enabled': enabled,
        'expected_hub_id': status['hub_id'], 'expected_generation': row['generation']}, timeout=180).json()
    current, = [p for p in result['projects'] if p['project_id'] == project['id']]
    assert current['enabled'] is enabled and current['generation'] == row['generation'] + 1
    return result


def bulk_sync(c):
    # This operation transfers/indexes a whole document set. It has no 10s
    # response SLA; keep the ordinary query/control client's deadline intact.
    return c.server.call('POST', '/documents/sync', {}, timeout=180).json()


def test_paused_projects_still_publish_locally_but_send_no_cold_bundle(tmp_path, monkeypatch):
    # TC-008-post-result-pause. Q is independent: it never supports paused targets.
    hub = Server(tmp_path / 'receiver', 'hub');hub.db = hub.root / 'smm-hub.sqlite3'
    readonly = hub.root / 'zero-processing.jsonl'
    direct = hub.root / 'direct-processing.jsonl'
    monkeypatch.setenv('SMM_008_WEB_READ_ONLY', str(readonly))
    monkeypatch.setenv('SMM_008_RECEIVER_NO_PROCESSING', str(direct))
    with (hub.hooks / 'sitecustomize.py').open('a', encoding='utf-8') as output:
        output.write('from document_formats_receiver_no_processing import install\ninstall()\n')
    c = None;wire = None;deferred_mutexes = []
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
        bulk_sync(c)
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
        prior, deferred_mutexes = cold_receiver_inventory(snapshot_root, cold,
            receiver_mutex_names(hub.db) if os.name == 'nt' else ())
        observe('late-pause-cold-receiver-before-pause', {'inventory': prior,
            'cold': [{k: v for k, v in item.items() if k not in {'raw', 'canonical', 'text'}} for item in cold],
            'lifetime_wire': events()})
        before_pause = len(events())
        for project in c.projects: policy(c, project, False)
        for item, child, attempt, marker in held:
            c.release(marker);c.finish_cli(child, success=True)
            c.published(item, {'capture_id': attempt['capture_id'], 'attempt_id': attempt['attempt_id']}, 2, 2)
            c.full(item, 2)
        bulk_sync(c)
        for item in [*targets, *controls]: remote_bundle(c, hub, item, 1, item['remote_old'])
        positive['path'].write_bytes(positive['versions'][2][0]);c.cli('refresh', '--source-id', positive['sources'][1])
        e = c.entry(positive);positive['capture_raw'][e['latest_attempt']['capture_id']] = sha(positive['versions'][2][0])
        c.published(positive, {'capture_id': e['latest_attempt']['capture_id'], 'attempt_id': e['latest_attempt']['attempt_id']}, 2, 2)
        bulk_sync(c);remote_bundle(c, hub, positive, 2)
        paused = events()[before_pause:];assert paused
        bodies = [(wire / e['sha256']).read_bytes() for e in paused]
        assert all(len(b) == e['bytes'] and sha(b) == e['sha256'] for b, e in zip(bodies, paused, strict=True))
        no_cold(events())
        assert positive['versions'][2][0] in bodies, 'allowed independent Q must exercise the same actual wire observer'
        qresult = c.entry(positive)['published_snapshot']['result_sha256']
        assert (c.server.root / '.document-snapshots/results' / qresult).read_bytes() in bodies
        guard_unchanged = start_guard(c, [*targets, *controls, positive])
        for project in c.projects: policy(c, project, True)
        bulk_sync(c)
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
                original_error = sys.exception()
                try:
                    observe('late-pause-native-mutexes-after-cleanup', verify_deferred_mutex_bytes(deferred_mutexes))
                except BaseException as error:
                    observe('late-pause-native-mutex-verification-failed', {'error': str(error)})
                    if original_error is None:raise
