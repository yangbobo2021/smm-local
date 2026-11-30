"""Removal after extraction cannot be undone by an old result or upload receipt."""
import json
import sqlite3

import pytest

from document_helpers import observe
from document_formats_late_result import LateCreator, sha
from test_document_formats_late_result import current_job, retry_args
from test_document_formats_retry import ENGINE, DATA, FONT

pytestmark = pytest.mark.skipif(not all((ENGINE, DATA, FONT)),
    reason='requires prepared real creator assets; skipped is not acceptance')


@pytest.mark.parametrize('owner', ['local', 'hub'])
def test_removing_a_document_after_real_result_prevents_late_resurrection(tmp_path, monkeypatch, owner):
    # TC-008-late-result-removal; retain other late-result obligations separately.
    creator = LateCreator(tmp_path, owner, monkeypatch)
    try:
        creator.start();controls = [];targets = []
        for group, project in enumerate(creator.projects):
            control = creator.make_item(project, owner[0] + 'Mctl' + str(group), 'ready')
            receipt = creator.upload(control, 1);creator.published(control, receipt, 1, 1)
            controls.append((control, creator.full(control, 1)))
            for status in ('ready', 'partial'):
                for before in ('none', 'published'):
                    for index in (1, 2):
                        item = creator.make_item(project, owner[0] + 'M' + str(group) + status[0] + before[0] + str(index), status)
                        item['before'] = before
                        if before == 'published':
                            receipt = creator.upload(item, 1);creator.published(item, receipt, 1, 1)
                            item['old'] = creator.full(item, 1)
                        targets.append(item)
        live = {item['id'] for item in targets if 'id' in item} | {c['id'] for c, _ in controls}
        def frozen():
            with sqlite3.connect(creator.server.db) as c:
                c.row_factory = sqlite3.Row
                names = [r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table' AND (name='documents' OR name LIKE 'document_%' OR name='hub_document_processing_jobs')")]
                return {name: sorted([dict(r) for r in c.execute('SELECT * FROM "' + name + '"')], key=lambda r: json.dumps(r, sort_keys=True, default=str)) for name in names}
        for item in targets:
            version = 1 if item['before'] == 'none' else 2
            creator.arm(item, version);receipt = creator.upload(item, version, update=item['before'] == 'published')
            marker = creator.wait_gate(item, version, receipt['attempt_id'])
            live.add(item['id']);entry = creator.entry(item);transfer = item['last_transfer'];target = entry['retry_target']
            assert target and target['capture_id'] == receipt['capture_id']
            assert target['expected_attempt_id'] == receipt['attempt_id']
            if 'old' in item: assert creator.full(item, 1, reference=item['old']['reference']) == item['old']
            answer = creator.call('DELETE', '/documents/library/' + item['id'],
                {**creator.project(item), **creator.comparison(entry)})
            assert answer['removed'] == item['id'];live.remove(item['id'])
            creator.release(marker)
            creator.wait(lambda: current_job(creator, item)['state'] in {'done', 'failed'},
                         'removed old caller did not retire')
            rows = creator.library()
            assert len(rows) == len({r['id'] for r in rows}) == len(live)
            assert {r['id'] for r in rows} == live
            baseline = frozen()
            result = creator.cli(*retry_args(item, target), success=False)
            assert result['exit'] != 0 and frozen() == baseline
            for method, path, body in (
                ('POST', '/documents/uploads', transfer['body']),
                ('POST', '/documents/uploads/' + transfer['begin']['upload_id'] + '/commit', creator.server.context),
                ('DELETE', '/documents/library/' + item['id'], {**creator.project(item), **creator.comparison(entry)}),
            ):
                response = creator.server.client.request(method, creator.server.prefix + path, json=body)
                observe('late-removal-replay-rejected', {'owner': owner, 'method': method,
                    'path': path, 'body': body, 'status': response.status_code, 'response': response.json()})
                assert 400 <= response.status_code < 500 and frozen() == baseline
            part = transfer['raw'][:transfer['begin']['block_bytes']]
            response = creator.server.client.put(creator.server.prefix + '/documents/uploads/' + transfer['begin']['upload_id'] + '/parts/0',
                content=part, headers={'X-Chunk-SHA256': sha(part)})
            observe('late-removal-old-part', {'owner': owner, 'status': response.status_code, 'response': response.json()})
            assert response.status_code == 200 or 400 <= response.status_code < 500
            assert frozen() == baseline
            queries = {truth['words'][0].split()[0] for _, truth in item['versions'].values()}
            for query in queries:
                hits = creator.call('POST', '/documents/search', {**creator.server.context, 'query': query,
                    'scope': 'project', 'project_id': item['project']['id'], 'limit': 50,
                    **({'local': True} if owner == 'local' else {})})['results']
                assert all(h['id'] != item['id'] for h in hits)
            if 'old' in item:
                body = {**creator.server.context, 'reference': item['old']['reference']}
                requests = [('/documents/read', {'view': 'text'}), ('/documents/read', {'view': 'original-info'}),
                    *[('/documents/read', {'view': 'table', 'table_id': t['table_id']}) for t in item['old']['tables']],
                    ('/documents/original', {})]
                for path, fields in requests:
                    response = creator.server.client.post(creator.server.prefix + path, json={**body, **fields})
                    observe('late-removal-old-reference-rejected', {'path': path, 'fields': fields, 'status': response.status_code})
                    assert response.status_code == 400
            assert frozen() == baseline
            for control, saved in controls:
                assert creator.full(control, 1, reference=saved['reference']) == saved
            for other in targets:
                if 'id' in other and other['id'] in live and 'old' in other:
                    assert creator.full(other, 1, reference=other['old']['reference']) == other['old']
            observe('late-removal-target-complete', {'owner': owner, 'status': item['status'],
                'before': item['before'], 'id': item['id'], 'result_marker': marker,
                'remaining_ids': sorted(live), 'job': current_job(creator, item)})
        assert {r['id'] for r in creator.library()} == {c['id'] for c, _ in controls}
        assert len(targets) == 16 and len({i['id'] for i in targets}) == 16
        for control, saved in controls: assert creator.full(control, 1, reference=saved['reference']) == saved
    finally:
        creator.close()
