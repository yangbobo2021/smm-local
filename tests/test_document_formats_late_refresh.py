"""A completed old path extraction cannot overwrite a later source refresh."""
from copy import deepcopy
import json
import sqlite3

import pytest

from document_helpers import observe
from document_formats_late_result import sha
from test_document_formats_late_source_revocation import guarded_creator, preserve_guards
from test_document_formats_retry import ENGINE, DATA, FONT, keep

pytestmark = pytest.mark.skipif(not all((ENGINE, DATA, FONT)), reason='requires actual prepared OCR assets')


def source_state(c, sid):
    with sqlite3.connect(c.server.db.as_uri() + '?mode=ro', uri=True) as db:
        db.row_factory = sqlite3.Row
        row = dict(db.execute('SELECT * FROM document_sources WHERE id=?', (sid,)).fetchone())
        members = [dict(r) for r in db.execute('SELECT * FROM document_memberships WHERE source_id=? ORDER BY document_pk', (sid,))]
        projects = [tuple(r) for r in db.execute('SELECT * FROM document_source_projects WHERE source_id=? ORDER BY project_id', (sid,))]
    return {'source': row, 'memberships': members, 'projects': projects}


@pytest.mark.parametrize('owner', ['local', 'hub'])
@pytest.mark.parametrize('action', ['revision', 'refresh-empty', 'refresh-heir'])
def test_old_completed_path_result_cannot_overwrite_the_new_source_state(tmp_path, owner, action, monkeypatch):
    c = guarded_creator(tmp_path, owner, monkeypatch)
    try:
        c.start();targets = [];controls = []
        for group, project in enumerate(c.projects):
            control = c.prepare(project, owner[0] + 'fc' + str(group), 'ready')
            controls.append((control, c.full(control, 1), deepcopy(c.entry(control))))
            for status in ('ready', 'partial'):
                for index in (1, 2):
                    item = c.prepare(project, owner[0] + 'f' + str(group) + status[0] + str(index), status)
                    item['old'] = c.full(item, 1);targets.append(item)
        completed = []
        for item in targets:
            sid = item['sources'][1]  # Original directory S; file T continues authorizing v1.
            before = c.entry(item);item['path'].write_bytes(item['versions'][2][0]);c.arm(item, 2)
            old_child, _ = c.start_cli('refresh', '--source-id', sid)
            latest = c.wait(lambda: (a if (a := c.entry(item)['latest_attempt'])['capture_id'] != before['latest_attempt']['capture_id'] else None),
                            'real v2 source refresh did not capture its bytes')
            item['capture_raw'][latest['capture_id']] = sha(item['versions'][2][0])
            old_marker = c.wait_gate(item, 2, latest['attempt_id'])
            held = source_state(c, sid)
            assert held['source']['status'] == 'refreshing' and held['source']['refresh_id']
            c.full(item, 1, reference=item['old']['reference'])
            if action == 'revision':
                c.server.call('PUT', '/documents/sources/' + sid, {**c.server.context,
                    'project_ids': [item['project']['id']], 'exclude': [item['path'].name], 'recursive': True})
                changed = source_state(c, sid)
                assert changed['source']['revision'] == held['source']['revision'] + 1
                assert changed['source']['status'] == 'pending' and changed['source']['refresh_id'] is None
            elif action == 'refresh-empty':
                outside = c.server.root / ('outside-' + item['path'].name)
                item['path'].rename(outside)
                c.cli('refresh', '--source-id', sid)
                changed = source_state(c, sid)
                assert changed['source']['revision'] == held['source']['revision']
                assert changed['source']['refresh_id'] != held['source']['refresh_id']
                assert changed['source']['request_seq'] > held['source']['request_seq']
                assert changed['source']['status'] == 'ready'
                assert json.loads(changed['source']['counts'])['candidates'] == 0
                member, = changed['memberships'];assert member['status'] == 'missing'
                assert c.entry(item)['latest_attempt']['attempt_id'] == latest['attempt_id']
            else:
                item['path'].write_bytes(item['versions'][3][0]);c.arm(item, 3)
                new_child, _ = c.start_cli('refresh', '--source-id', sid)
                heir = c.wait(lambda: (a if (a := c.entry(item)['latest_attempt'])['capture_id'] != latest['capture_id'] else None),
                              'new real refresh did not establish its heir CID/AID')
                item['capture_raw'][heir['capture_id']] = sha(item['versions'][3][0])
                changed = source_state(c, sid)
                assert changed['source']['revision'] == held['source']['revision']
                assert changed['source']['refresh_id'] != held['source']['refresh_id']
                assert changed['source']['request_seq'] > held['source']['request_seq']
                assert changed['source']['status'] == 'refreshing'
                if owner == 'hub':
                    def new_ticket():
                        return next((r for r in c.jobs()['hub_document_processing_jobs']
                                     if r['attempt_id'] == heir['attempt_id']), None)
                    ticket = c.wait(new_ticket, 'new Hub refresh handoff ticket was not durable')
                    assert ticket['state'] == 'pending'
                    payload = json.loads(ticket['payload'])
                    assert payload['context'] == c.server.context
                    assert payload['token']['capture_id'] == heir['capture_id']
                    assert payload['token']['attempt_id'] == heir['attempt_id']
                jobs = c.jobs()
                keep('late-refresh/' + item['key'] + '-new-durable-jobs.json', json.dumps(jobs, default=str).encode())
            keep('late-refresh/' + item['key'] + '-new-source-state.json', json.dumps(changed, default=str).encode())
            c.release(old_marker);old_result = c.finish_cli(old_child, success=True)
            assert source_state(c, sid) == changed
            if action == 'refresh-heir':
                current = c.entry(item)['latest_attempt']
                assert (current['capture_id'], current['attempt_id']) == (heir['capture_id'], heir['attempt_id'])
                # Hub serializes the new caller behind the old one. Its real
                # processing may now advance pending -> ready; it must retain
                # the new target/payload throughout that legitimate progress.
                for table, previous in jobs.items():
                    now = {r.get('attempt_id', r.get('document_id')): r for r in c.jobs()[table]}
                    for row in previous:
                        key = row.get('attempt_id', row.get('document_id'))
                        assert key in now
                        for field in ('attempt_id', 'document_id', 'payload'):
                            if field in row: assert now[key][field] == row[field]
                marker = c.wait_gate(item, 3, heir['attempt_id'])
                heir = c.entry(item)['latest_attempt']
                assert source_state(c, sid) == changed
                if owner == 'hub': assert new_ticket() == ticket
                keep('late-refresh/' + item['key'] + '-new-jobs-after-old.json', json.dumps(c.jobs(), default=str).encode())
                c.full(item, 1, reference=item['old']['reference'])
                c.release(marker);c.finish_cli(new_child, success=True)
                c.published(item, {'capture_id': heir['capture_id'], 'attempt_id': heir['attempt_id']}, 2, 2)
                final = c.full(item, 3);completed.append((item, 3, final))
                body = {**c.server.context, 'reference': item['old']['reference']}
                for fields in ({'view': 'text'}, {'view': 'original-info'},
                               *({'view': 'table', 'table_id': t['table_id']} for t in item['old']['tables'])):
                    r = c.server.client.post(c.server.prefix + '/documents/read', json={**body, **fields})
                    observe('refresh-heir-oldref', {'id': item['id'], 'fields': fields, 'status': r.status_code})
                    assert r.status_code == 400
                r = c.server.client.post(c.server.prefix + '/documents/original', json=body)
                assert r.status_code == 400
            else:
                assert (c.entry(item)['version'], c.entry(item)['processing_version']) == (1, 1)
                c.full(item, 1, reference=item['old']['reference'])
                new_anchor = item['versions'][2][1]['words'][0].split()[0]
                hits = c.call('POST', '/documents/search', {**c.server.context, 'query': new_anchor, 'scope': 'project',
                    'project_id': item['project']['id'], 'limit': 50, **({'local': True} if owner == 'local' else {})})['results']
                assert hits == []
            for control, saved, entry in controls:
                assert c.entry(control) == entry and c.full(control, 1, reference=saved['reference']) == saved
            for other, version, saved in completed: assert c.full(other, version, reference=saved['reference']) == saved
            observe('post-result-old-refresh-retired', {'owner': owner, 'action': action, 'id': item['id'],
                'old_gate': old_marker, 'old_source': held, 'new_source': changed, 'old_result': old_result})
        observe('post-result-refreshes-complete', {'owner': owner, 'action': action,
            'targets': [i['id'] for i in targets], 'controls': [i['id'] for i, _, _ in controls]})
    finally:
        preserve_guards(c);c.close()
