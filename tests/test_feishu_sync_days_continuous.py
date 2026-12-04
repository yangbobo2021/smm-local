"""A12: bounded continuous input, stale builds and interrupted local work."""
import copy
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import time

from smm_local.core import Archive
from smm_local.feishu_knowledge import Knowledge
from smm_local.feishu_knowledge_jobs import KnowledgeJobs
from smm_local.federation import read_archive, search_archive
from feishu_fixture import message
from feishu_sync_fixture import IncrementalRig


def test_daily_snapshots_converge_after_batches_edits_and_interruption(tmp_path, monkeypatch):
    now = int(time.time() * 1000)
    beijing = timezone(timedelta(hours=8))
    today = datetime.fromtimestamp(now / 1000, beijing).replace(hour=0, minute=0, second=0, microsecond=0)
    # Both dates are independent input facts, not candidate date_key output.
    old_date = (today - timedelta(days=1)).date().isoformat()
    current_date = today.date().isoformat()
    old_ms = int(today.timestamp() * 1000) - 1
    recent_ms = max(int(today.timestamp() * 1000), now - 2000)
    rig = IncrementalRig(Archive(tmp_path / 'archive.sqlite3'), tmp_path / 'profile')
    rig.configure()
    source = rig.choose('human-dm')[0]
    inputs = [message('unchanged', 'human-dm', 'unchangeddayanchor protected value', old_ms),
              message('edited', 'human-dm', 'continuousanchor original value', recent_ms)]
    rig.state['chat']['human-dm'] = copy.deepcopy(inputs)
    expected = {m['message_id']: json.loads(m['body']['content'])['text'] for m in inputs}
    assert rig.sync(source['id'])['status'] == 'complete'
    knowledge = Knowledge(rig.db, rig.manager)
    jobs = KnowledgeJobs(rig.db, rig.manager)

    def start():
        with rig.db.connect() as con:
            controls = knowledge.controls(con, knowledge.source(con, source['id']))
        return knowledge.start('organize', source['id'], **controls)

    start()
    jobs.run_pending(once=True)

    def days():
        with rig.db.connect() as con:
            return {r['date']: dict(r) for r in con.execute('SELECT * FROM feishu_days ORDER BY date')}

    baseline = days()
    assert set(baseline) == {old_date, current_date}
    task = start()
    events = []
    last_input = None

    def basic_read(mid, text):
        matches = [m for hit in search_archive(rig.db, text, local=True)['results']
                   for m in hit['matched_messages'] if m.get('feishu', {}).get('message_id') == mid]
        assert len(matches) == 1
        body = read_archive(rig.db, reference=matches[0]['reference'])
        assert len(body['messages']) == 1 and body['messages'][0]['text'] == text

    from smm_local import feishu_segments
    original_build = feishu_segments._build

    def controlled_build(*args):
        nonlocal last_input
        result = original_build(*args)
        stage = len(events)
        # Real builds execute; input changes arrive after their snapshot read.
        if stage < 2:
            batch = stage + 1
            for i in range(3):
                mid = f'batch-{batch}-{i}'
                text = f'continuousanchor batch{batch}item{i} exact body'
                rig.state['chat']['human-dm'].append(message(mid, 'human-dm', text, recent_ms + batch * 10 + i))
                expected[mid] = text
            changed = rig.state['chat']['human-dm'][1]
            expected['edited'] = f'continuousanchor edited value {batch}'
            changed['body']['content'] = json.dumps({'text': expected['edited']})
            changed['update_time'] = str(now + batch)
            changed['updated'] = True
            assert rig.sync(source['id'])['status'] == 'complete'
            last_input = time.monotonic()
            # The new messages and exact edited body are available before
            # this stale day build may publish anything.
            for mid, text in expected.items():
                basic_read(mid, text)
            assert days() == baseline, 'stale build or message ingestion partially published a day'
            events.append({'stage': 'input-committed-and-base-readable', 'batch': batch,
                           'monotonic': last_input, 'expected': dict(expected)})
        elif stage == 2:
            jobs.shutdown.set()  # Actual worker interruption, not a task-state rewrite.
            events.append({'stage': 'worker-interrupted-before-publish', 'monotonic': time.monotonic()})
        return result

    monkeypatch.setattr(feishu_segments, '_build', controlled_build)
    for _ in range(2):
        jobs.run_pending(once=True)
        with rig.db.connect() as con:
            current = dict(con.execute('SELECT * FROM feishu_knowledge_tasks WHERE id=?', (task['id'],)).fetchone())
            assert current['status'] == 'pending' and current['error'] is None
            assert con.execute("SELECT COUNT(*) FROM feishu_knowledge_tasks WHERE status='failed'").fetchone()[0] == 0
    jobs.run_pending(once=True)
    assert days() == baseline
    with rig.db.connect() as con:
        assert con.execute('SELECT status FROM feishu_knowledge_tasks WHERE id=?', (task['id'],)).fetchone()[0] == 'running'
    # New worker instance reads the persisted task; the original shutdown
    # event is never cleared and no replacement task is manually inserted.
    replacement = KnowledgeJobs(rig.db, rig.manager)
    monkeypatch.setattr(feishu_segments, '_build', original_build)
    deadline = last_input + 30
    while time.monotonic() < deadline:
        replacement.run_pending(once=True)
        with rig.db.connect() as con:
            state = con.execute('SELECT status FROM feishu_knowledge_tasks WHERE id=?', (task['id'],)).fetchone()[0]
        if state == 'complete':
            break
    assert state == 'complete' and time.monotonic() < deadline
    final = days()
    assert set(final) == {old_date, current_date}
    assert final[old_date] == baseline[old_date]
    assert {d: r['id'] for d, r in final.items()} == {d: r['id'] for d, r in baseline.items()}
    actual = {}
    for query, date in [('unchangeddayanchor', old_date), ('continuousanchor', current_date)]:
        hits = knowledge.search(query, local=True)['results']
        assert len(hits) == 1 and hits[0]['date'] == date
        page = knowledge.read(hits[0]['reference'], limit=50)
        assert page['start'] == 0 and page['end'] == page['total_messages']
        assert page['previous_page_token'] is None and page['next_page_token'] is None
        actual.update({m['feishu']['message_id']: m['text'] for m in page['messages']})
    assert actual == expected and len(expected) == 8
    with rig.db.connect() as con:
        assert not con.execute('SELECT 1 FROM feishu_knowledge_dirty').fetchone()
        assert not con.execute('SELECT 1 FROM feishu_knowledge_dirty_date').fetchone()
        assert con.execute('SELECT COUNT(*) FROM feishu_knowledge_tasks').fetchone()[0] == 2
        assert not con.execute("SELECT 1 FROM feishu_knowledge_tasks WHERE status!='complete' OR error IS NOT NULL").fetchone()
    events.append({'stage': 'same-task-complete', 'monotonic': time.monotonic(), 'actual': actual})
    evidence = os.environ.get('ACCEPTANCE_EVIDENCE_DIR')
    if evidence:
        Path(evidence).mkdir(parents=True, exist_ok=True)
        (Path(evidence) / 'daily-continuous.json').write_text(json.dumps({
            'status': 'passed', 'scope': 'component worker interruption, not OS process restart or Web',
            'inputs': inputs, 'events': events, 'last_input_to_convergence_seconds': time.monotonic() - last_input,
            'dates': [old_date, current_date], 'unchanged_day': baseline[old_date], 'task_id': task['id'],
        }, ensure_ascii=False, indent=2), encoding='utf-8')
