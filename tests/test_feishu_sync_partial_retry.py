"""A new retry owner must revisit an old full audit's unreadable messages."""
import copy
import pytest
from smm_local.core import Archive
from feishu_sync_fixture import IncrementalRig


@pytest.mark.parametrize('retry_failed',[False,True])
def test_new_task_rechecks_unverified_old_message_from_partial_full(tmp_path,monkeypatch,retry_failed):
    clock={'now':1700000000};monkeypatch.setattr('smm_local.feishu.time.time',lambda:clock['now'])
    rig=IncrementalRig(Archive(tmp_path/'archive.sqlite3'),tmp_path/'profile');rig.configure();s=rig.choose('human-dm')[0]
    assert rig.sync()['status']=='complete'
    original=copy.deepcopy(rig.state['chat']['human-dm'][0]);rig.state['chat']['human-dm']=[]
    clock['now']+=5;partial=rig.sync(s['id'],full=True);assert partial['status']=='partial'
    with rig.db.connect() as c:
        assert c.execute('SELECT source_state FROM feishu_message_metadata WHERE message_id=?',('dm-1',)).fetchone()[0]=='unverified'
    # The list still omits this historical message. A restored direct read is
    # the only valid way to resolve its uncertainty, outside the 600s window.
    rig.state['point']={'dm-1':original};rig.calls.clear();clock['now']+=5
    task=rig.manager.start(s['id'],retry_failed=retry_failed);assert task['id']!=partial['id'];rig.manager.run_pending(once=True)
    assert any('/open-apis/im/v1/messages/dm-1' in args for args in rig.calls),'new owner skipped unfinished full-audit point reads'
    assert rig.manager.task(task['id'])['status']=='complete'
    with rig.db.connect() as c:
        row=c.execute('SELECT source_state FROM feishu_message_metadata WHERE message_id=?',('dm-1',)).fetchone();assert row[0]=='current_at_capture'
    assert rig.originals(s['id'])['dm-1'][0]=='单聊桦树 私人依据'
