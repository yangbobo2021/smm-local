"""Identical processed documents from genuine distinct archives stay independent."""
import pytest

from document_helpers import observe, deny_source_reads
from document_formats_fixtures import docx_fixture
from smm_local import references
from test_document_formats_processed_crash import NetworkWorld
from test_document_formats_shared_qualification import freeze_local, hub_bundle, reject_reference
from test_document_formats_retry import keep
from test_document_formats_upload_restart import Server


def test_equal_names_bytes_and_versions_from_two_real_devices_do_not_merge(tmp_path, monkeypatch):
    hub = Server(tmp_path/'receiver', 'hub');hub.db = hub.root/'smm-hub.sqlite3'
    try:
        hub.start();worlds = [NetworkWorld(hub, tmp_path/('sender'+str(i))) for i in (1, 2)]
        assert worlds[0].device != worlds[1].device and worlds[0].archive != worlds[1].archive
        raw, truth = docx_fixture('SAMEBYTESDISTINCTORIGINS');keep('distinct-origins/input.docx', raw)
        actors = []
        for world in worlds:
            project = world.local.request('POST', '/api/projects', {'name': 'Identical project name'})
            path = world.local.file('same.docx', raw=raw)
            source = world.local.add(path, projects=[project['id']]);world.local.refresh(source)
            row, = world.local.files(source)
            item = {'id': row['id'], 'status': 'ready', 'qsource': source, 'versions': {1: (raw, truth)}}
            freeze_local(world, item, 1, (1, 1));world.policy(project['id'], True)
            assert not world.sync()['pending']
            actors.append({'world': world, 'item': item, 'path': path, 'project': project, 'source': source})
        assert actors[0]['project']['id'] == actors[1]['project']['id']
        assert actors[0]['item']['id'] != actors[1]['item']['id']
        identities = {(a['world'].device, a['world'].archive, a['item']['id']) for a in actors}
        for actor in actors:
            actor['old_local_reference'] = actor['item']['frozen'][1]['row']['original_reference']
            actor['query_references'] = []
        by_device = {actor['world'].device: actor for actor in actors}
        result_shas = {a['item']['frozen'][1]['value']['result_sha256'] for a in actors}
        assert len(result_shas) == 1
        def assert_both():
            for actor in actors:
                w = actor['world'];hits = w.search_hub(truth['words'][0].split()[0], limit=50)['results']
                assert len(hits) == len({h['id'] for h in hits}) == 2
                assert {tuple(h['origin'][k] for k in ('device_id', 'archive_id', 'document_id')) for h in hits} == identities
                assert {h['result_sha256'] for h in hits} == result_shas
                ref = hub_bundle(w, actor['item'], 1, actor['project']['id'])
                actor.setdefault('original_hub_reference', ref)
                combined = w.local.search(truth['words'][0].split()[0], limit=50)['results']
                assert len(combined) == 2
                assert {tuple(h['origin'][k] for k in ('device_id', 'archive_id', 'document_id')) for h in combined} == identities
                assert next(h for h in combined if h['origin']['device_id'] == w.device)['archive_scope'] == 'combined'
                first_query = not actor['query_references']
                for hit in combined:
                    value = w.local.read(hit, start=0, end=hit['text_length'])
                    assert value['origin'] == hit['origin'] and value['text'] == actor['item']['frozen'][1]['value']['text']
                    assert value['result_sha256'] in result_shas
                    if first_query:
                        actor['query_references'].append({'reference': hit['reference'], 'origin': hit['origin']})
                observe('distinct-origin-set', {'querying_device': w.device, 'hub_hits': hits, 'combined': combined})
        def frozen_routes(valid_devices):
            for querying in actors:
                w = querying['world']
                routes = [{'reference': querying['old_local_reference'],
                    'origin': {'device_id': w.device, 'archive_id': w.archive, 'document_id': querying['item']['id']}},
                    *querying['query_references']]
                assert len(routes) == 3
                for route in routes:
                    subject = by_device[route['origin']['device_id']]
                    frozen = subject['item']['frozen'][1];result = frozen['result'];ref = route['reference']
                    valid = route['origin']['device_id'] in valid_devices
                    packet = references.routing_metadata(ref)
                    remote = packet['kind'] == 'remote_reference'
                    expected_status = 200 if valid else (503 if remote else 400)
                    for fields in ({'start': 0, 'end': len(result['text'])}, {'view': 'original-info'},
                                   *({'view': 'table', 'table_id': t['table_id'], 'row_start': 1, 'row_end': t['rows']+1,
                                      'column_start': 1, 'column_end': t['columns']+1} for t in result['tables'])):
                        response = w.local.client.post('/api/documents/read', json={'reference': ref, **fields})
                        observe('distinct-origin-frozen-route', {'querying_device': w.device, 'origin': route['origin'],
                            'reference': ref, 'fields': fields, 'expected_valid': valid, 'status': response.status_code, 'response': response.json()})
                        assert response.status_code == expected_status
                        if not valid:
                            if remote:
                                assert response.json()['detail'] == '汇总服务返回 HTTP 400'
                                backend = w.hub.post('/v1/documents/read', json={**w.context(),
                                    'reference': packet['hub_reference'], **fields})
                                assert backend.status_code == 400
                                observe('distinct-origin-proxy-backend-refusal', {'fields': fields,
                                    'origin': route['origin'], 'status': backend.status_code, 'response': backend.json()})
                            continue
                        value = response.json();assert value['origin'] == route['origin']
                        for key in ('version', 'processing_version', 'sha256', 'text_sha256', 'result_sha256', 'format'):
                            assert value[key] == frozen['value'][key]
                        if fields.get('view') == 'table':
                            expected, = [t for t in result['tables'] if t['table_id'] == fields['table_id']]
                            assert all(value[k] == v for k, v in expected.items())
                        elif fields.get('view') == 'original-info':
                            assert value['available'] and value['bytes'] == len(raw)
                        else:
                            for key in ('text', 'locations', 'coverage', 'profile'): assert value[key] == result[key]
                            assert value['tables'] == [{k: v for k, v in t.items() if k != 'cells'} for t in result['tables']]
                    response = w.local.client.post('/api/documents/original', json={'reference': ref})
                    assert response.status_code == expected_status
                    if valid:
                        assert response.content == raw;keep('distinct-origins/frozen-downloads/'+subject['world'].device+'.docx', response.content)
                    elif remote:
                        assert response.json()['detail'] == '汇总服务返回 HTTP 400'
                        backend = w.hub.post('/v1/documents/original', json={**w.context(), 'reference': packet['hub_reference']})
                        assert backend.status_code == 400
                        observe('distinct-origin-proxy-backend-original', {'origin': route['origin'],
                            'status': backend.status_code, 'response': backend.json()})
                    observe('distinct-origin-frozen-original', {'querying_device': w.device, 'origin': route['origin'],
                        'reference': ref, 'expected_valid': valid, 'status': response.status_code,
                        'bytes': len(response.content), 'error': None if valid else response.json()})
        assert_both()
        frozen_routes(set(by_device))
        for actor in actors: actor['path'].unlink()
        first, second = actors
        with monkeypatch.context() as guard:
            reads = deny_source_reads(guard, *[a['path'] for a in actors])
            with pytest.raises(AssertionError): first['path'].read_bytes()
            baseline = list(reads);assert len(baseline) == 1
            assert_both()
            frozen_routes(set(by_device))
            first['world'].local.remove(first['source']);assert not first['world'].sync()['pending']
            reject_reference(first['world'], first['item'], first['original_hub_reference'], 1)
            hub_bundle(second['world'], second['item'], 1, second['project']['id'], second['original_hub_reference'])
            hits = second['world'].search_hub(truth['words'][0].split()[0], limit=50)['results']
            remaining = (second['world'].device, second['world'].archive, second['item']['id'])
            assert len(hits) == 1 and tuple(hits[0]['origin'][k] for k in ('device_id', 'archive_id', 'document_id')) == remaining
            for querying in actors:
                fresh = querying['world'].local.search(truth['words'][0].split()[0], limit=50)['results']
                assert len(fresh) == 1 and {tuple(h['origin'][k] for k in ('device_id', 'archive_id', 'document_id')) for h in fresh} == {remaining}
                value = querying['world'].local.read(fresh[0], start=0, end=fresh[0]['text_length'])
                assert value['origin'] == fresh[0]['origin'] and value['text'] == second['item']['frozen'][1]['result']['text']
                observe('distinct-origin-withdrawn-fresh-set', {'querying_device': querying['world'].device, 'hits': fresh, 'read': value})
            frozen_routes({second['world'].device})
            assert reads == baseline
        first['path'].write_bytes(raw)
        source = first['world'].local.add(first['path'], projects=[first['project']['id']]);first['world'].local.refresh(source)
        assert source['id'] != first['source']['id'];first['item']['qsource'] = source
        row = freeze_local(first['world'], first['item'], 1, (1, 1))['row']
        assert row['id'] == first['item']['id']
        assert not first['world'].sync()['pending'];assert_both()
        reject_reference(first['world'], first['item'], first['original_hub_reference'], 1)
        hub_bundle(second['world'], second['item'], 1, second['project']['id'], second['original_hub_reference'])
        frozen_routes({second['world'].device})
        observe('distinct-origins-complete', {'identities': sorted(identities), 'same_result_sha256': sorted(result_shas),
            'new_first_source': source, 'unaffected_second_source': second['source']})
    finally: hub.stop()
