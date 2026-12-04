"""Old, empty and unknown threads retain independent coverage and original text."""
from smm_local.core import Archive
from feishu_fixture import message
from feishu_sync_fixture import IncrementalRig


def coverage(rig, source):
    with rig.db.connect() as con:
        return {r['thread_id']: dict(r) for r in con.execute('SELECT * FROM feishu_thread_coverage WHERE source=?', (source,))}


def test_old_thread_tail_ignores_pinned_root_and_keeps_tied_replies(tmp_path, monkeypatch):
    clock = [1700000000]
    monkeypatch.setattr('smm_local.feishu.time.time', lambda: clock[0])
    rig = IncrementalRig(Archive(tmp_path / 'archive.sqlite3'), tmp_path / 'profile')
    rig.state['chat']['group-a'].append(message('root-empty', 'group-a', '无旧回复根', 10000, thread='thread-empty'))
    rig.state['thread']['thread-empty'] = []
    rig.configure()
    source = rig.choose('group-a')[0]
    assert rig.sync()['status'] == 'complete'
    first_upper = clock[0] * 1000 + 999
    initial = coverage(rig, source['id'])
    assert {key: row['upper_ms'] for key, row in initial.items()} == {'thread-a': first_upper, 'thread-empty': first_upper}
    assert all(row['checked_at'] is not None for row in initial.values())
    # Conservative earlier coverage is a valid stored state, different from thread-a.
    with rig.db.connect() as con:
        changed = con.execute('UPDATE feishu_thread_coverage SET upper_ms=? WHERE source=? AND thread_id=?', (first_upper - 2000000, source['id'], 'thread-empty'))
        assert changed.rowcount == 1
    assert {key: row['upper_ms'] for key, row in coverage(rig, source['id']).items()} == {'thread-a': first_upper, 'thread-empty': first_upper - 2000000}
    rig.calls.clear()
    rig.state['pin_root'] = True
    created = clock[0] * 1000 + 20
    rig.state['thread']['thread-a'] += [message(f'tail-{i}', 'group-a', f'旧话题新回复 {i}', created, thread='thread-a', root='root-a', parent='root-a') for i in range(7)]
    rig.state['thread']['thread-a'].append(message('future-reply', 'group-a', '尚未覆盖', (clock[0] + 3600) * 1000, thread='thread-a', root='root-a'))
    rig.state['thread']['thread-empty'].append(message('empty-first', 'group-a', '无旧回复后的第一条', first_upper - 1000000, thread='thread-empty', root='root-empty'))
    rig.state['chat']['group-a'].append(message('root-new', 'group-a', '新发现根', created, thread='thread-new'))
    rig.state['thread']['thread-new'] = [message('new-first', 'group-a', '未知线程首次正文', created + 1, thread='thread-new', root='root-new')]
    clock[0] += 60
    assert rig.sync()['status'] == 'complete'
    pages = rig.pages('thread', 'thread-a')
    assert pages and all(p['sort_type'] == 'ByCreateTimeDesc' for p in pages)
    assert all('start_time' not in p and 'end_time' not in p for p in rig.pages('thread'))
    actual = rig.originals(source['id'])
    expected = {'root-a': '群聊橡树 原始约定 oakrootunique', 'a-1': '重复锚点 杏树甲 mapleoldunique', 'a-2': '重复锚点 杏树乙', 'reply-a1': '回复雪松 独立回复一', 'reply-a2': '回复雪松 独立回复二', 'reply-a3': '回复雪松 独立回复三', 'root-empty': '无旧回复根', 'empty-first': '无旧回复后的第一条', 'root-new': '新发现根', 'new-first': '未知线程首次正文'} | {f'tail-{i}': f'旧话题新回复 {i}' for i in range(7)}
    assert {mid: text for mid, (text, _) in actual.items()} == expected
    assert {key: row['upper_ms'] for key, row in coverage(rig, source['id']).items()} == {key: clock[0] * 1000 + 999 for key in ['thread-a', 'thread-empty', 'thread-new']}
    rig.state['thread']['thread-a'][:0] = [message(f'old-{i}', 'group-a', '古老回复', 20000 + i, thread='thread-a', root='root-a') for i in range(80)]
    rig.calls.clear()
    clock[0] += 900
    assert rig.sync()['status'] == 'complete'
    assert len(rig.pages('thread', 'thread-a')) <= 5
    assert rig.originals(source['id']) == actual
    before = coverage(rig, source['id'])
    with rig.db.connect() as con:
        states = {r[0]: r[1] for r in con.execute('SELECT message_id,source_state FROM feishu_message_metadata WHERE source=?', (source['id'],))}
    rig.state['deny_thread'] = True
    clock[0] += 60
    rig.state['chat']['group-a'].append(message('root-denied', 'group-a', '未知失权线程根', clock[0] * 1000, thread='thread-denied'))
    rig.state['thread']['thread-denied'] = []
    assert rig.sync()['status'] in {'failed', 'partial'}
    after = coverage(rig, source['id'])
    assert {key: row for key, row in after.items() if key != 'thread-denied'} == before
    assert after['thread-denied']['upper_ms'] is None and after['thread-denied']['checked_at'] is None
    with rig.db.connect() as con:
        assert {r[0]: r[1] for r in con.execute('SELECT message_id,source_state FROM feishu_message_metadata WHERE source=? AND message_id<>?', (source['id'], 'root-denied'))} == states
    assert {mid: row for mid, row in rig.originals(source['id']).items() if mid != 'root-denied'} == actual
    rig.state['deny_thread'] = False
    clock[0] += 3600
    assert rig.sync()['status'] == 'complete'
    assert rig.originals(source['id'])['future-reply'][0] == '尚未覆盖'
