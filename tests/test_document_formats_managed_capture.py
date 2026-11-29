"""B5: new managed submissions create captures even with overlapping sources."""
from copy import deepcopy
from pathlib import Path

import pytest

from document_helpers import observe
from document_formats_late_result import LateCreator, sha
from test_document_formats_late_source_revocation import preserve_guards
from test_document_formats_same_profile import counts, semantic_state, workers
from test_document_formats_retry import ENGINE, DATA, FONT, keep

pytestmark = pytest.mark.skipif(not all((ENGINE, DATA, FONT)), reason='requires actual prepared OCR assets')


@pytest.mark.parametrize('owner', ['local', 'hub'])
@pytest.mark.parametrize('change_config', [False, True])
def test_new_managed_submission_never_reuses_capture_from_surviving_path_source(tmp_path, owner, change_config, monkeypatch):
    c = LateCreator(tmp_path, owner, monkeypatch)
    try:
        c.start()
        targets = []
        for group, project in enumerate(c.projects):
            for index in (1, 2):
                item = c.make_item(project, owner + str(group) + str(index), 'ready')
                receipt = c.upload(item, 1)
                c.published(item, receipt, 1, 1)
                saved = c.full(item, 1)
                entry = deepcopy(c.entry(item))
                item['path'] = Path(entry['path'])
                source = c.cli('add', item['path'], '--project-id', project['id'])
                c.cli('refresh', '--source-id', source['id'])
                assert c.entry(item)['published_snapshot'] == entry['published_snapshot']
                assert counts(c, item) == (1, 1)
                targets.append((item, saved, entry, source['id']))
        revision = c.cli('processing-status')['config']['revision']
        if change_config:
            configured = c.cli('processing-configure', '--expected-revision', revision,
                '--ocr-executable', ENGINE, '--ocr-data-dir', DATA, '--languages', 'eng+chi_sim')
            assert configured['ocr']['ready'] and configured['config']['revision'] == revision + 1
        expected_revision = revision + int(change_config)
        for item, saved, before, sid in targets:
            previous_workers = workers(c)
            receipt = c.upload(item, 1, update=True)
            observe('managed-capture-new-submission', {'owner': owner, 'change_config': change_config,
                'id': item['id'], 'before': before, 'receipt': receipt})
            assert receipt['capture_id'] != before['latest_attempt']['capture_id']
            assert receipt['attempt_id'] != before['latest_attempt']['attempt_id']
            current = c.published(item, receipt, 1, 1 + int(change_config))
            assert current['latest_attempt']['config_revision'] == expected_revision
            actual = c.full(item, 1)
            assert actual['text']['profile']['config_revision'] == expected_revision
            assert counts(c, item) == (2, 2)
            tokens = {r['task_token'] for r in previous_workers}
            launched = [r for r in workers(c) if r['task_token'] not in tokens]
            assert len(launched) == 1 and launched[0]['task_token'] == receipt['attempt_id']
            semantic = semantic_state(c, item)
            profile = {'rendering': 'smm-document-text-v1', 'format': item['format'],
                       'config_revision': expected_revision}
            from smm_local.document_snapshots import encode
            assert semantic['snapshot']['profile_sha256'] == sha(encode(profile))
            assert semantic['snapshot']['result_sha256'] == actual['text']['result_sha256']
            old_auth = [a for a in semantic['authorizations']
                        if a['capture_id'] == before['latest_attempt']['capture_id'] and a['source_id'] == sid]
            assert len(old_auth) == 1 and old_auth[0]['active'] == 1
            if change_config:
                body = {**c.server.context, 'reference': saved['reference']}
                for fields in ({'view': 'text'}, {'view': 'original-info'},
                               *({'view': 'table', 'table_id': t['table_id']} for t in saved['tables'])):
                    r = c.server.client.post(c.server.prefix + '/documents/read', json={**body, **fields})
                    assert r.status_code == 400, r.text
                r = c.server.client.post(c.server.prefix + '/documents/original', json=body)
                assert r.status_code == 400, r.text
            else:
                assert actual['text']['result_sha256'] == saved['text']['result_sha256']
                c.full(item, 1, reference=saved['reference'])
            # Recover the same submission; only a different valid submission is new work.
            transfer = item['last_transfer']
            before_replay = semantic_state(c, item)
            prior_workers = workers(c)
            resumed = c.call('POST', '/documents/uploads', transfer['body'])
            assert resumed == {'upload_id': transfer['begin']['upload_id'],
                'block_bytes': transfer['begin']['block_bytes'],
                'received_parts': list(range((len(transfer['raw']) + transfer['begin']['block_bytes'] - 1)
                                             // transfer['begin']['block_bytes'])), 'committed': True}
            repeated = c.call('POST', '/documents/uploads/' + resumed['upload_id'] + '/commit', c.server.context)
            assert all(repeated[k] == receipt[k] for k in ('document_id', 'capture_id', 'attempt_id'))
            assert repeated['status'] == 'ready'
            assert semantic_state(c, item) == before_replay and workers(c) == prior_workers
            c.full(item, 1)
            observe('managed-capture-published-and-replayed', {'owner': owner,
                'change_config': change_config, 'id': item['id'], 'current': current,
                'semantic': semantic, 'repeated': repeated, 'launched': launched})
        assert len({i['id'] for i, _, _, _ in targets}) == 4
    finally:
        audit = c.server.root / 'cli-audit.jsonl'
        if audit.exists():
            keep('managed-capture/' + owner + '/' + str(change_config) + '/cli-audit.jsonl', audit.read_bytes())
        preserve_guards(c)
        c.close()
