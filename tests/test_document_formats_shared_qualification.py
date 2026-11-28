"""Shared processed bundles follow file versions and never revive old qualifications."""
from copy import deepcopy
import json
from pathlib import Path

import pytest

from document_helpers import observe, deny_source_reads
from document_formats_fixtures import docx_fixture
from document_formats_partial_fixture import partial_pdf
from document_formats_late_result import sha
from scripts.acceptance.document_formats_protocol_positions import text_positions, table_positions
from smm_local import federation
from test_document_formats_processed_crash import NetworkWorld
from test_document_formats_retry import ENGINE, DATA, FONT, cli, keep
from test_document_formats_source_budget import read_complete
from test_document_formats_unreadable_auth import source_truth
from test_document_formats_upload_restart import Server

pytestmark = pytest.mark.skipif(not all((ENGINE, DATA, FONT)), reason='requires actual creator/OCR components')


def current(world, item):
    rows = world.local.files(item['qsource']);assert len(rows) == 1 and rows[0]['id'] == item['id']
    return rows[0]


def freeze_local(world, item, version, expected_version):
    row = current(world, item);raw, truth = item['versions'][version]
    assert (row['version'], row['processing_version']) == expected_version
    assert row['latest_attempt']['status'] == item['status'] and not row['publication_pending']
    value, tables = read_complete(world.local, row, raw)
    source_truth(value['text'], tables, {'status': item['status'], 'truth': truth})
    if item['status'] == 'ready':
        positions = {'part_positions': truth['anchors']};text_positions(value, positions)
        for table in tables: table_positions(table, positions)
        assert [value['text'].index(w) for w in truth['body_order']] == sorted(value['text'].index(w) for w in truth['body_order'])
    else:
        assert value['text'] == truth['anchor'] and any(e['page'] == 2 and truth['known_failure']['reason_contains'] in e['reason'] for e in value['coverage']['errors'])
    canonical = (world.pair.local.db_path.parent/'.document-snapshots/results'/row['published_snapshot']['result_sha256']).read_bytes()
    assert sha(canonical) == value['result_sha256'];result = json.loads(canonical)
    assert result['raw_sha256'] == sha(raw) and result['text'] == value['text']
    for field in ('locations', 'coverage', 'profile'): assert result[field] == value[field]
    keep('shared-qualification/canonical/'+sha(canonical)+'.json', canonical)
    item.setdefault('frozen', {})[version] = {'row': deepcopy(row), 'value': value, 'tables': tables,
        'result': result, 'canonical': canonical, 'version': expected_version}
    return item['frozen'][version]


def hub_bundle(world, item, version, project=None, reference=None):
    frozen = item['frozen'][version];raw, truth = item['versions'][version]
    query = truth['words'][0].split()[0] if item['status'] == 'ready' else truth['anchor']
    options = {'scope': 'project', 'project_id': world.hub_project_for(project)['id']} if project is not None else {}
    hits = world.search_hub(query, limit=50, **options)['results']
    origin = {'device_id': world.device, 'archive_id': world.archive, 'document_id': item['id']}
    hit, = [h for h in hits if h['origin'] == origin]
    identity = {'origin': origin, 'version': frozen['version'][0], 'processing_version': frozen['version'][1],
        'sha256': sha(raw), 'text_sha256': frozen['result']['text_sha256'], 'result_sha256': sha(frozen['canonical'])}
    assert all(hit[k] == v for k, v in identity.items())
    ref = reference or hit['reference'];body = {**world.context(), 'reference': ref}
    text = world.remote('POST', '/documents/read', {**body, 'start': 0, 'end': len(frozen['result']['text'])})
    assert text['id'] == hit['id'] and text['processing_status'] == item['status']
    assert all(text[k] == v for k, v in identity.items())
    for field in ('text', 'locations', 'coverage', 'profile'): assert text[field] == frozen['result'][field]
    assert text['tables'] == [{k: v for k, v in t.items() if k != 'cells'} for t in frozen['result']['tables']]
    tables = []
    for table in frozen['result']['tables']:
        view = world.remote('POST', '/documents/read', {**body, 'view': 'table', 'table_id': table['table_id'],
            'row_start': 1, 'row_end': table['rows']+1, 'column_start': 1, 'column_end': table['columns']+1})
        assert view['id'] == hit['id'] and all(view[k] == v for k, v in identity.items())
        assert all(view[k] == v for k, v in table.items());tables.append(view)
    source_truth(text['text'], tables, {'status': item['status'], 'truth': truth})
    info = world.remote('POST', '/documents/read', {**body, 'view': 'original-info'})
    assert info['id'] == hit['id'] and all(info[k] == v for k, v in identity.items())
    assert info['available'] and info['bytes'] == len(raw)
    downloaded = world.hub.post('/v1/documents/original', json=body)
    assert downloaded.status_code == 200 and downloaded.content == raw
    keep('shared-qualification/downloads/'+sha(raw), downloaded.content)
    observe('shared-qualification-full', {'origin': origin, 'project': project, 'hit': hit,
        'read': text, 'info': info, 'download_sha256': sha(downloaded.content)})
    return ref


def reject_reference(world, item, reference, version):
    body = {**world.context(), 'reference': reference}
    for fields in ({'view': 'text'}, {'view': 'original-info'},
                   *({'view': 'table', 'table_id': t['table_id']} for t in item['frozen'][version]['tables'])):
        response = world.hub.post('/v1/documents/read', json={**body, **fields})
        assert response.status_code == 400
        observe('shared-qualification-old-read', {'id': item['id'], 'fields': fields, 'status': response.status_code, 'response': response.json()})
    response = world.hub.post('/v1/documents/original', json=body);assert response.status_code == 400
    observe('shared-qualification-old-original', {'id': item['id'], 'status': response.status_code, 'response': response.json()})


def test_shared_paused_projects_advance_with_allowed_peer_then_withdraw_and_requalify(tmp_path, monkeypatch):
    hub = Server(tmp_path/'hub', 'hub');hub.db = hub.root/'smm-hub.sqlite3'
    direct = hub.root/'direct-processing.jsonl';readonly = hub.root/'processing.jsonl'
    network = hub.root/'network.jsonl'
    predicted = [tmp_path/'sender-side/client/docs/shared'/('g'+str(g)+s+str(i))/('same.'+('docx' if s=='r' else 'pdf'))
                 for g in (0, 1) for s in ('r', 'p') for i in (1, 2)]
    monkeypatch.setenv('SMM_008_WEB_READ_ONLY', str(readonly));monkeypatch.setenv('SMM_008_RECEIVER_NO_PROCESSING', str(direct))
    monkeypatch.setenv('SMM_008_REMOTE_QUERY', '1');monkeypatch.setenv('SMM_008_REMOTE_QUERY_LOG', str(network))
    (hub.root/'query-allowed').write_bytes(b'allowed query control')
    with (hub.hooks/'sitecustomize.py').open('a', encoding='utf-8') as hook:
        hook.write('from document_formats_receiver_no_processing import install\ninstall()\n')
        hook.write('from document_formats_remote_observer import install\ninstall()\n')
    try:
        hub.start(deny=predicted)
        a = hub.client.post('/__test_processing_probe');b = hub.client.post('/__test_direct_receiver_guard')
        assert a.status_code == b.status_code == 200
        assert set(a.json()['blocked']) == {'processing', 'subprocess'} and len(b.json()['blocked']) == 10
        assert a.json()['pid'] == b.json()['pid'] == hub.serving_stamp['pid']
        probe = hub.client.post('/__test_remote_query_probe');assert probe.status_code == 200
        assert set(probe.json()['blocked']) == {'source', 'resolve', 'connect'}
        assert set(probe.json()['positive']) == {'internal_socketpair', 'allowed_file'}
        assert probe.json()['pid'] == hub.serving_stamp['pid']
        observe('shared-receiver-guard-controls', {'processing': a.json(), 'direct': b.json(), 'source_network': probe.json()})
        baseline = {direct: direct.read_bytes(), readonly: readonly.read_bytes(), network: network.read_bytes(), hub.log: hub.log.read_bytes()}
        monkeypatch.delenv('SMM_008_WEB_READ_ONLY');monkeypatch.delenv('SMM_008_RECEIVER_NO_PROCESSING')
        monkeypatch.delenv('SMM_008_REMOTE_QUERY');monkeypatch.delenv('SMM_008_REMOTE_QUERY_LOG')
        w = NetworkWorld(hub, tmp_path/'sender-side')
        revision = cli(w.local, 'processing-status')['config']['revision']
        cli(w.local, 'processing-configure', '--expected-revision', revision,
            '--ocr-executable', ENGINE, '--ocr-data-dir', DATA, '--languages', 'chi_sim+eng')
        groups = [w.local.request('POST', '/api/projects', {'name': 'shared ordinary'}),
                  w.local.request('POST', '/api/projects/global')]
        targets = [];controls = []
        for group, p in enumerate(groups):
            q = w.local.request('POST', '/api/projects', {'name': 'allowed Q'+str(group)})
            for status in ('ready', 'partial'):
                for index in (1, 2):
                    key = 'g'+str(group)+status[0]+str(index);versions = {}
                    for v in (1, 2):
                        raw, truth = docx_fixture(key+'v'+str(v)) if status == 'ready' else partial_pdf(key+'v'+str(v), FONT)
                        versions[v] = (raw, truth);keep('shared-qualification/inputs/'+key+'v'+str(v)+'.bin', raw)
                    path = w.local.file('shared/'+key+'/same.'+('docx' if status == 'ready' else 'pdf'), raw=versions[1][0])
                    ps = w.local.add(path, projects=[p['id']]);w.local.refresh(ps)
                    qs = w.local.add(path.parent, projects=[q['id']]);w.local.refresh(qs)
                    row, = w.local.files(qs)
                    item = {'id': row['id'], 'path': path, 'status': status, 'versions': versions,
                        'p': p['id'], 'q': q['id'], 'psource': ps, 'qsource': qs}
                    freeze_local(w, item, 1, (1, 1));targets.append(item)
            control_raw, control_truth = docx_fixture('SHARECONTROL'+str(group))
            cs = w.local.add(w.local.file('control'+str(group)+'/same.docx', raw=control_raw), projects=[q['id']]);w.local.refresh(cs)
            row, = w.local.files(cs)
            control = {'id': row['id'], 'status': 'ready', 'versions': {1: (control_raw, control_truth)},
                'qsource': cs, 'q': q['id']}
            freeze_local(w, control, 1, (1, 1));controls.append(control)
            w.policy(p['id'], True);w.policy(q['id'], True)
        assert {str(p.resolve()) for p in predicted} == {str(i['path'].resolve()) for i in targets}
        w.sync()
        for item in targets:
            item['old_p'] = hub_bundle(w, item, 1, item['p']);item['old_q'] = hub_bundle(w, item, 1, item['q'])
        for p in groups: w.policy(p['id'], False)
        for item in targets:
            item['path'].write_bytes(item['versions'][2][0]);w.local.refresh(item['qsource'])
            freeze_local(w, item, 2, (2, 2))
        w.sync()
        for item in targets:
            item['paused_p'] = hub_bundle(w, item, 2, item['p']);item['advanced_q'] = hub_bundle(w, item, 2, item['q'])
            reject_reference(w, item, item['old_p'], 1);reject_reference(w, item, item['old_q'], 1)
        for control in controls: control['reference'] = hub_bundle(w, control, 1, control['q'])
        original_request = federation._request;original_binary = federation._request_binary
        def offline(*args, **kwargs): raise federation.HubUnavailable('synthetic disconnected sender')
        with monkeypatch.context() as disconnected:
            disconnected.setattr(federation, '_request', offline);disconnected.setattr(federation, '_request_binary', offline)
            for item in targets:
                item['path'].unlink();w.local.refresh(item['psource']);w.local.refresh(item['qsource'])
            result = w.sync();status = w.status()
            assert result['pending'] and status['pending']
            assert all(next(p for p in status['projects'] if p['project_id'] == project['id'])['state'] == 'paused' for project in groups)
            observe('shared-qualification-offline-pending', {'sync': result, 'status': status})
            # Until the sender can report revocation, the disconnected Hub
            # honestly retains its last accepted bundle. Pending is not ACK.
            for item in targets: hub_bundle(w, item, 2, item['p'], item['paused_p'])
        assert federation._request is original_request and federation._request_binary is original_binary
        with monkeypatch.context() as query_guard:
            reads = deny_source_reads(query_guard, *[i['path'] for i in targets])
            with pytest.raises(AssertionError): targets[0]['path'].read_bytes()
            read_baseline = list(reads);assert len(read_baseline) == 1
            assert not w.sync()['pending']
            for item in targets:
                query = item['versions'][2][1]['words'][0].split()[0] if item['status'] == 'ready' else item['versions'][2][1]['anchor']
                assert w.search_hub(query, limit=50)['results'] == []
                reject_reference(w, item, item['paused_p'], 2);reject_reference(w, item, item['advanced_q'], 2)
            for control in controls: hub_bundle(w, control, 1, control['q'], control['reference'])
            assert reads == read_baseline
        for item in targets:
            previous = item['frozen'][2]['row']['latest_attempt']
            item['path'].write_bytes(item['versions'][2][0]);w.local.refresh(item['qsource'])
            now = freeze_local(w, item, 2, (2, 2))['row']['latest_attempt']
            assert now['capture_id'] != previous['capture_id'] and now['attempt_id'] != previous['attempt_id']
        w.sync()
        for item in targets:
            hub_bundle(w, item, 2, item['q'])
            reject_reference(w, item, item['paused_p'], 2);reject_reference(w, item, item['advanced_q'], 2)
            query = item['versions'][2][1]['words'][0].split()[0] if item['status'] == 'ready' else item['versions'][2][1]['anchor']
            assert w.search_hub(query, scope='project', project_id=w.hub_project_for(item['p'])['id'], limit=50)['results'] == []
            w.local.refresh(item['psource'])
        assert not w.sync()['pending']
        for item in targets:
            # The local P source is now valid again; only its upload choice
            # remains paused. Missing local membership cannot explain this.
            p_rows = w.local.files(item['psource'])
            assert len(p_rows) == 1 and p_rows[0]['status'] == 'ready' and p_rows[0]['original_available']
            assert next(p for p in w.status()['projects'] if p['project_id'] == item['p'])['state'] == 'paused'
            query = item['versions'][2][1]['words'][0].split()[0] if item['status'] == 'ready' else item['versions'][2][1]['anchor']
            assert w.search_hub(query, scope='project', project_id=w.hub_project_for(item['p'])['id'], limit=50)['results'] == []
            hub_bundle(w, item, 2, item['q'])
            reject_reference(w, item, item['paused_p'], 2);reject_reference(w, item, item['advanced_q'], 2)
        for p in groups: w.policy(p['id'], True)
        assert not w.sync()['pending']
        for item in targets:
            hub_bundle(w, item, 2, item['p']);hub_bundle(w, item, 2, item['q'])
            for old, version in ((item['old_p'], 1), (item['old_q'], 1), (item['paused_p'], 2), (item['advanced_q'], 2)):
                reject_reference(w, item, old, version)
        for control in controls: hub_bundle(w, control, 1, control['q'], control['reference'])
        assert all(path.read_bytes() == raw for path, raw in baseline.items())
        observe('shared-qualification-complete', {'targets': [i['id'] for i in targets], 'controls': [i['id'] for i in controls],
            'status': w.status(), 'receiver_processing_events_unchanged': True})
    finally:
        try:
            for path in (direct, readonly, network, getattr(hub, 'log', hub.root/'not-started')):
                if path.exists(): keep('shared-qualification/guards/'+path.name, path.read_bytes())
        finally: hub.stop()
