"""Independent main windows, complete boundary content and progressing overlaps."""
from smm_local.core import Archive
from feishu_fixture import message
from feishu_sync_fixture import IncrementalRig


def test_main_window_empty_overlap_ties_and_no_duplicate_versions(tmp_path, monkeypatch):
    clock = [1700000000]
    monkeypatch.setattr('smm_local.feishu.time.time', lambda: clock[0])
    rig = IncrementalRig(Archive(tmp_path / 'archive.sqlite3'), tmp_path / 'profile')
    rig.configure()
    source, other = rig.choose('human-dm', 'group-b')
    assert rig.sync()['status'] == 'complete'
    assert rig.originals(source['id'])['dm-1'][0] == '单聊桦树 私人依据'
    baseline = rig.originals(source['id'])
    first_upper = clock[0] * 1000 + 999
    rig.calls.clear()
    # Advance only the first source: the other source must retain an earlier W.
    clock[0] += 1200
    assert rig.sync(source['id'])['status'] == 'complete'
    assert rig.pages('chat', 'human-dm')
    assert all(int(p['start_time']) == 1699999400 for p in rig.pages('chat', 'human-dm'))
    assert rig.originals(source['id']) == baseline
    with rig.db.connect() as con:
        assert con.execute('SELECT main_upper_ms FROM feishu_sync_coverage WHERE source=?', (source['id'],)).fetchone()[0] == clock[0] * 1000 + 999
    created = clock[0] * 1000 + 5
    lower = clock[0] * 1000 + 999 - 600000
    clock[0] += 60
    fixed_upper = clock[0] * 1000 + 999
    expected_texts = {'dm-1': '单聊桦树 私人依据', 'at-lower': '窗口边界', 'at-upper': '末毫秒原文'} | {f'new-{i}': f'新正文 {i}' for i in range(7)}
    rig.state['chat']['human-dm'] += [message(f'new-{i}', 'human-dm', f'新正文 {i}', created) for i in range(7)]
    rig.state['chat']['human-dm'] += [message('at-lower', 'human-dm', '窗口边界', lower), message('before-lower', 'human-dm', '窗口之外未曾可见', lower - 1), message('at-upper', 'human-dm', '末毫秒原文', fixed_upper)]
    rig.state['chat']['group-b'].append(message('other-new', 'group-b', '第二来源独立旧水位', first_upper + 1))
    rig.state['overlap_pages'] = True
    def during_task(command):
        if '/open-apis/im/v1/messages' in command:
            rig.after = None
            rig.state['chat']['human-dm'].append(message('during-task', 'human-dm', '长任务期间新消息', fixed_upper + 1))
            clock[0] += 1200
    rig.after = during_task
    rig.calls.clear()
    assert rig.sync()['status'] == 'complete'
    actual = rig.originals(source['id'])
    assert {mid: text for mid, (text, _) in actual.items()} == expected_texts
    assert all(int(p['end_time']) == fixed_upper // 1000 + 1 for p in rig.pages('chat'))
    assert all(int(p['start_time']) == first_upper // 1000 - 600 for p in rig.pages('chat', 'group-b'))
    assert rig.originals(other['id'])['other-new'][0] == '第二来源独立旧水位'
    with rig.db.connect() as con:
        assert con.execute('SELECT main_upper_ms FROM feishu_sync_coverage WHERE source=?', (source['id'],)).fetchone()[0] == fixed_upper
    clock[0] += 60
    rig.calls.clear()
    assert rig.sync()['status'] == 'complete'
    assert all(int(p['start_time']) == fixed_upper // 1000 - 600 for p in rig.pages('chat'))
    assert {mid: text for mid, (text, _) in rig.originals(source['id']).items()} == expected_texts | {'during-task': '长任务期间新消息'}
    assert {mid: row for mid, row in rig.originals(source['id']).items() if mid != 'during-task'} == actual
    clock[0] += 60
    final = rig.originals(source['id'])
    assert rig.sync()['status'] == 'complete'
    assert rig.originals(source['id']) == final
