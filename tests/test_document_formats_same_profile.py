"""Unchanged refresh reuses capture; explicit same-profile retry keeps valid refs."""
from copy import deepcopy
import json
import sqlite3

import pytest

from document_helpers import observe
from test_document_formats_late_result import retry_args
from test_document_formats_late_source_revocation import guarded_creator, start_guard, preserve_guards
from test_document_formats_retry import ENGINE, DATA, FONT

pytestmark = pytest.mark.skipif(not all((ENGINE, DATA, FONT)), reason='requires actual prepared OCR assets')


def counts(c, item):
    with sqlite3.connect(c.server.db.as_uri() + '?mode=ro', uri=True) as db:
        pk = db.execute('SELECT pk FROM documents WHERE id=?', (item['id'],)).fetchone()[0]
        return (db.execute('SELECT count(*) FROM document_captures WHERE document_pk=?', (pk,)).fetchone()[0],
                db.execute('SELECT count(*) FROM document_processing_attempts a JOIN document_captures x '
                           'ON x.id=a.capture_id WHERE x.document_pk=?', (pk,)).fetchone()[0])


def semantic_state(c, item):
    with sqlite3.connect(c.server.db.as_uri() + '?mode=ro', uri=True) as db:
        db.row_factory = sqlite3.Row
        doc = dict(db.execute('SELECT * FROM documents WHERE id=?', (item['id'],)).fetchone())
        captures = [dict(r) for r in db.execute('SELECT * FROM document_captures WHERE document_pk=? ORDER BY id', (doc['pk'],))]
        attempts = [dict(r) for r in db.execute('SELECT a.* FROM document_processing_attempts a JOIN document_captures x ON x.id=a.capture_id WHERE x.document_pk=? ORDER BY a.id', (doc['pk'],))]
        authorizations = [dict(r) for r in db.execute('SELECT a.* FROM document_capture_authorizations a JOIN document_captures x ON x.id=a.capture_id WHERE x.document_pk=? ORDER BY a.capture_id,a.source_id', (doc['pk'],))]
        state = dict(db.execute('SELECT * FROM document_snapshot_state WHERE document_pk=?', (doc['pk'],)).fetchone())
        return {'document': doc, 'captures': captures, 'attempts': attempts, 'authorizations': authorizations, 'snapshot': state}


def workers(c):
    records = []
    for path in (c.server.root / 'cli-audit.jsonl', c.server.log):
        if path.exists():
            records.extend(json.loads(line) for line in path.read_bytes().splitlines()
                           if json.loads(line)['event'] == 'subprocess.Popen')
    return records


@pytest.mark.parametrize('owner', ['local', 'hub'])
def test_same_profile_refresh_and_explicit_saved_retry_preserve_versions_and_refs(tmp_path, owner, monkeypatch):
    c = guarded_creator(tmp_path, owner, monkeypatch)
    try:
        c.start();items = []
        for group, project in enumerate(c.projects):
            for status in ('ready', 'partial'):
                for index in (1, 2):
                    item = c.prepare(project, owner[0] + 'i' + str(group) + status[0] + str(index), status)
                    saved = c.full(item, 1);entry = deepcopy(c.entry(item));before = counts(c, item)
                    assert before == (1, 1)
                    for sid in item['sources']:
                        started = workers(c)
                        c.cli('refresh', '--source-id', sid)
                        current = c.entry(item)
                        for field in ('published_snapshot', 'latest_attempt', 'version', 'processing_version', 'retry_target'):
                            assert current[field] == entry[field]
                        assert counts(c, item) == before
                        assert workers(c) == started
                        c.full(item, 1, reference=saved['reference'])
                    items.append((item, saved, entry, before))
        guards_unchanged = start_guard(c, [item for item, _, _, _ in items])
        for item, saved, entry, before in items:
            target = entry['retry_target']
            started = workers(c)
            result = c.cli(*retry_args(item, target));latest = result['latest_attempt']
            assert latest['capture_id'] == target['capture_id']
            assert latest['attempt_id'] != target['expected_attempt_id'] and latest['status'] == item['status']
            current = c.published(item, latest, 1, 1)
            assert current['published_snapshot'] == entry['published_snapshot']
            assert counts(c, item) == (before[0], before[1] + 1)
            old_tokens = {r['task_token'] for r in started}
            launched = [r for r in workers(c) if r['task_token'] not in old_tokens]
            assert len(launched) == 1 and launched[0]['task_token'] == latest['attempt_id']
            after = c.full(item, 1, reference=saved['reference'])
            for view in ('text', 'tables', 'info'):
                # Timestamp and collector can change through legitimate refresh.
                # Complete independent source/profile/location/raw checks above
                # remain mandatory; the stable result identity is unchanged.
                old = saved[view] if view != 'tables' else saved['tables']
                new = after[view] if view != 'tables' else after['tables']
                if view == 'tables':
                    assert [(v['table_id'], v['cells']) for v in new] == [(v['table_id'], v['cells']) for v in old]
                else:
                    for field in ('id', 'origin', 'version', 'processing_version', 'sha256', 'result_sha256'):
                        assert new[field] == old[field]
            semantic = semantic_state(c, item);visible = deepcopy(c.entry(item))
            rejected = c.cli(*retry_args(item, target), success=False)
            assert '变化' in rejected['stderr'] or '过期' in rejected['stderr']
            assert semantic_state(c, item) == semantic and c.entry(item) == visible
            assert counts(c, item) == (before[0], before[1] + 1)
            c.full(item, 1, reference=saved['reference'])
            assert guards_unchanged()
            observe('same-profile-idempotence', {'owner': owner, 'id': item['id'], 'status': item['status'],
                'before': entry, 'after': current, 'counts_before': before, 'counts_after': counts(c, item)})
        assert len({r['id'] for r in c.library()}) == 8
    finally:
        preserve_guards(c);c.close()
