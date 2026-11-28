"""A completed old extraction must not overwrite a new capture or attempt."""
from copy import deepcopy
import json

import pytest

from document_helpers import observe
from document_formats_late_result import LateCreator
from test_document_formats_retry import ENGINE, DATA, FONT

pytestmark = pytest.mark.skipif(not all((ENGINE, DATA, FONT)),
    reason='requires prepared real creator OCR assets; skipped is not acceptance')


def retry_args(item, target):
    return ['reprocess', '--document-id', item['id']] + [part
        for key in ('capture_id', 'expected_attempt_id', 'expected_version', 'expected_processing_version')
        for part in ('--' + key.replace('_', '-'), target[key])]


def current_job(creator, item):
    rows = creator.jobs()['document_upload_jobs']
    row, = [r for r in rows if r['document_id'] == item['id']]
    return row


@pytest.mark.parametrize('owner', ['local', 'hub'])
@pytest.mark.parametrize('action', ['new-capture', 'new-attempt'])
def test_late_completed_result_preserves_the_new_capture_attempt_and_ticket(tmp_path, owner, action, monkeypatch):
    # TC-008-late-result-heir / existing late-publish-after-result obligations.
    creator = LateCreator(tmp_path, owner, monkeypatch)
    try:
        creator.start()
        controls = []
        for group, project in enumerate(creator.projects):
            control = creator.make_item(project, owner + 'control' + str(group), 'ready')
            receipt = creator.upload(control, 1);creator.published(control, receipt, 1, 1)
            controls.append((control, creator.full(control, 1), deepcopy(creator.entry(control))))
        targets = []
        for group, project in enumerate(creator.projects):
            for status in ('ready', 'partial'):
                for before in ('none', 'published'):
                    for index in (1, 2):
                        # Keep the independent PDF anchor inside its 300pt
                        # page; a long diagnostic label is not source text.
                        key = owner[0] + ('C' if action == 'new-capture' else 'A') + str(group) + status[0] + before[0] + str(index)
                        item = creator.make_item(project, key, status);item['before'] = before
                        if before == 'published':
                            receipt = creator.upload(item, 1);creator.published(item, receipt, 1, 1)
                            item['old'] = creator.full(item, 1)
                        targets.append(item)
        assert len(targets) == 16
        completed = []
        for item in targets:
            version = 1 if item['before'] == 'none' else 2
            creator.arm(item, version)
            old_receipt = creator.upload(item, version, update=item['before'] == 'published')
            old_marker = creator.wait_gate(item, version, old_receipt['attempt_id'])
            old_job = current_job(creator, item)
            assert old_job['state'] == 'pending'
            if 'old' in item:
                assert creator.full(item, 1, reference=item['old']['reference']) == item['old']
            if action == 'new-capture':
                final_version = version + 1;creator.arm(item, final_version)
                heir = creator.upload(item, final_version, update=True)
                assert heir['capture_id'] != old_receipt['capture_id']
                assert heir['attempt_id'] != old_receipt['attempt_id']
                heir_job = current_job(creator, item)
                payload = json.loads(heir_job['payload'])
                assert heir_job['state'] == 'pending'
                assert payload['token']['capture_id'] == heir['capture_id']
                assert payload['token']['attempt_id'] == heir['attempt_id']
                creator.release(old_marker)
                marker = creator.wait_gate(item, final_version, heir['attempt_id'])
                # This new upload is drained only after the old queue caller
                # has returned. The stale completion cannot clear its payload.
                assert current_job(creator, item) == heir_job
            else:
                final_version = version
                target = creator.entry(item)['retry_target']
                assert target['capture_id'] == old_receipt['capture_id']
                assert target['expected_attempt_id'] == old_receipt['attempt_id']
                child, _ = creator.start_cli(*retry_args(item, target))
                def new_attempt():
                    latest = creator.entry(item)['latest_attempt']
                    return latest if latest['attempt_id'] != old_receipt['attempt_id'] else None
                latest = creator.wait(new_attempt, 'public reprocess did not create its new AID')
                heir = {'capture_id': latest['capture_id'], 'attempt_id': latest['attempt_id']}
                assert heir['capture_id'] == old_receipt['capture_id']
                if owner == 'hub':
                    def new_ticket():
                        return next((r for r in creator.jobs()['hub_document_processing_jobs']
                                     if r['attempt_id'] == heir['attempt_id']), None)
                    ticket = creator.wait(new_ticket, 'new Hub handoff ticket was not durable')
                    assert ticket['state'] == 'pending'
                creator.release(old_marker)
                marker = creator.wait_gate(item, final_version, heir['attempt_id'])
                creator.wait(lambda: current_job(creator, item)['state'] in {'failed', 'done'},
                             'stale old upload caller did not retire')
                retired = current_job(creator, item)
                assert retired['payload'] == old_job['payload']
                if retired['state'] == 'failed': assert retired['error']
                if owner == 'hub': assert new_ticket() == ticket
            e = creator.entry(item)
            assert e['latest_attempt']['attempt_id'] == heir['attempt_id']
            assert e['latest_attempt']['capture_id'] == heir['capture_id']
            assert e['latest_attempt']['status'] == item['status'] and e['publication_pending']
            assert (e['version'], e['processing_version']) == ((0, 0) if item['before'] == 'none' else (1, 1))
            if 'old' in item:
                assert creator.full(item, 1, reference=item['old']['reference']) == item['old']
            else: assert e['published_snapshot'] is None and not e['original_available']
            for control, saved, entry in controls:
                assert creator.entry(control) == entry
                assert creator.full(control, 1, reference=saved['reference']) == saved
            for other, other_version, saved in completed:
                assert creator.full(other, other_version, reference=saved['reference']) == saved
            observe('late-result-heir-still-held', {'owner': owner, 'action': action,
                'before': item['before'], 'status': item['status'], 'old': old_receipt,
                'new': heir, 'marker': marker, 'jobs': creator.jobs(), 'entry': e})
            creator.release(marker)
            if action == 'new-attempt': creator.finish_cli(child, success=True)
            expected = 1 if item['before'] == 'none' else 2
            final = creator.published(item, heir, expected, expected)
            assert final['published_snapshot']['capture_id'] == heir['capture_id']
            saved = creator.full(item, final_version);completed.append((item, final_version, saved))
            if 'old' in item:
                body = {**creator.server.context, 'reference': item['old']['reference']}
                for fields in ({'view': 'text'}, {'view': 'original-info'},
                               *({'view': 'table', 'table_id': t['table_id']} for t in item['old']['tables'])):
                    response = creator.server.client.post(creator.server.prefix + '/documents/read', json={**body, **fields})
                    observe('late-result-oldref-rejected', {'fields': fields, 'status': response.status_code})
                    assert response.status_code == 400
                response = creator.server.client.post(creator.server.prefix + '/documents/original', json=body)
                observe('late-result-old-original-rejected', {'status': response.status_code})
                assert response.status_code == 400
        rows = creator.library()
        assert len(rows) == len({r['id'] for r in rows}) == 18
        assert {r['id'] for r in rows} == {i['id'] for i in targets} | {c['id'] for c, _, _ in controls}
        observe('late-result-heirs-complete', {'owner': owner, 'action': action,
            'target_ids': sorted(i['id'] for i in targets), 'controls': sorted(c['id'] for c, _, _ in controls)})
    finally:
        creator.close()
