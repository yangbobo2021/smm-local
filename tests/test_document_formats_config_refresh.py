"""B4/B5: a configuration edit does not reprocess unchanged path originals."""
from copy import deepcopy

import pytest

from document_helpers import observe
from test_document_formats_late_result import retry_args
from test_document_formats_late_source import PathCreator
from test_document_formats_late_source_revocation import preserve_guards
from test_document_formats_same_profile import counts, semantic_state, workers
from test_document_formats_retry import ENGINE, DATA, FONT, keep

pytestmark = pytest.mark.skipif(not all((ENGINE, DATA, FONT)), reason='requires actual prepared OCR assets')


@pytest.mark.parametrize('owner', ['local', 'hub'])
@pytest.mark.parametrize('status', ['ready', 'partial'])
def test_configuration_change_then_unchanged_refresh_preserves_snapshot_until_explicit_retry(tmp_path, owner, status, monkeypatch):
    c = PathCreator(tmp_path, owner, monkeypatch)
    try:
        c.start()
        targets = []
        for group, project in enumerate(c.projects):
            for index in (1, 2):
                item = c.prepare(project, owner + status + str(group) + str(index), status)
                before = deepcopy(c.entry(item))
                saved = c.full(item, 1)
                targets.append((item, before, saved, semantic_state(c, item)))
        revision = c.cli('processing-status')['config']['revision']
        configured = c.cli('processing-configure', '--expected-revision', revision,
            '--ocr-executable', ENGINE, '--ocr-data-dir', DATA, '--languages', 'eng+chi_sim')
        assert configured['ocr']['ready'] and configured['config']['revision'] == revision + 1
        assert configured['config']['languages'] == 'eng+chi_sim'
        for item, before, saved, semantic in targets:
            assert semantic_state(c, item) == semantic
            for source_id in item['sources']:
                prior_workers = workers(c)
                c.cli('refresh', '--source-id', source_id)
                after = c.entry(item)
                observe('config-change-unchanged-refresh', {'owner': owner, 'status': status,
                    'id': item['id'], 'source_id': source_id, 'before': before, 'after': after,
                    'counts_before': (len(semantic['captures']), len(semantic['attempts'])),
                    'counts_after': counts(c, item), 'config': configured['config']})
                for field in ('published_snapshot', 'latest_attempt', 'version', 'processing_version', 'retry_target'):
                    assert after[field] == before[field], (owner, status, item['id'], field)
                assert counts(c, item) == (1, 1)
                current = semantic_state(c, item)
                for field in ('captures', 'attempts', 'snapshot', 'authorizations'):
                    assert current[field] == semantic[field]
                assert workers(c) == prior_workers
                old = c.full(item, 1, reference=saved['reference'])
                assert old['text']['profile'] == saved['text']['profile']
                assert old['text']['result_sha256'] == saved['text']['result_sha256']
                assert item['path'].read_bytes() == item['versions'][1][0]
        # An explicit retry, in contrast, must consume the edited configuration.
        for item, before, saved, semantic in targets:
            result = c.cli(*retry_args(item, before['retry_target']))
            latest = result['latest_attempt']
            assert latest['capture_id'] == before['latest_attempt']['capture_id']
            assert latest['attempt_id'] != before['latest_attempt']['attempt_id']
            assert latest['config_revision'] == revision + 1 and latest['status'] == status
            c.published(item, latest, 1, 2)
            current = c.full(item, 1)
            assert current['text']['profile']['config_revision'] == revision + 1
            assert counts(c, item) == (1, 2)
            body = {**c.server.context, 'reference': saved['reference']}
            for fields in ({'view': 'text'}, {'view': 'original-info'},
                           *({'view': 'table', 'table_id': t['table_id']} for t in saved['tables'])):
                response = c.server.client.post(c.server.prefix + '/documents/read', json={**body, **fields})
                assert response.status_code == 400, response.text
            response = c.server.client.post(c.server.prefix + '/documents/original', json=body)
            assert response.status_code == 400, response.text
            observe('config-change-explicit-retry', {'owner': owner, 'status': status,
                'id': item['id'], 'latest': latest, 'published': c.entry(item),
                'new_profile': current['text']['profile'], 'counts': counts(c, item)})
        assert len({item['id'] for item, _, _, _ in targets}) == 4
    finally:
        audit = c.server.root / 'cli-audit.jsonl'
        if audit.exists():
            keep('config-refresh/' + owner + '/' + status + '/cli-audit.jsonl', audit.read_bytes())
        preserve_guards(c)
        c.close()
