"""A partial historical audit remains recoverable while new messages advance."""
import copy
import pytest
from smm_local.core import Archive
from feishu_fixture import message
from feishu_sync_fixture import IncrementalRig


@pytest.mark.parametrize('retry_failed',[False,True])
def test_unverified_full_debt_survives_another_unavailable_retry(tmp_path,monkeypatch,retry_failed):
    clock={'now':1700000000};monkeypatch.setattr('smm_local.feishu.time.time',lambda:clock['now'])
    rig=IncrementalRig(Archive(tmp_path/'archive.sqlite3'),tmp_path/'profile');rig.configure();s=rig.choose('human-dm')[0]
    assert rig.sync()['status']=='complete';old=copy.deepcopy(rig.state['chat']['human-dm'][0]);rig.state['chat']['human-dm']=[]
    clock['now']+=5;first=rig.sync(s['id'],full=True);assert first['status']=='partial'
    clock['now']+=5;rig.state['chat']['human-dm'].append(message('new-one','human-dm','new tail while old unavailable',clock['now']*1000))
    second=rig.manager.start(s['id'],retry_failed=retry_failed);rig.manager.run_pending(once=True)
    assert rig.manager.task(second['id'])['status']=='partial'
    assert rig.originals(s['id'])['new-one'][0]=='new tail while old unavailable'
    with rig.db.connect() as c:
        assert c.execute('SELECT main_upper_ms FROM feishu_sync_coverage WHERE source=?',(s['id'],)).fetchone()[0]==second['upper_ms']
    # Repeated unavailability cannot erase the outstanding historical audit.
    rig.state['point']={'dm-1':old};rig.calls.clear();clock['now']+=5
    rig.state['chat']['human-dm'].append(message('new-two','human-dm','new tail after old restored',clock['now']*1000))
    third=rig.manager.start(s['id'],retry_failed=retry_failed);rig.manager.run_pending(once=True)
    assert any('/open-apis/im/v1/messages/dm-1' in a for a in rig.calls),'advancing an incomplete full audit lost its verification debt'
    assert rig.manager.task(third['id'])['status']=='complete'
    with rig.db.connect() as c:
        assert c.execute('SELECT source_state FROM feishu_message_metadata WHERE message_id=?',('dm-1',)).fetchone()[0]=='current_at_capture'
        assert c.execute('SELECT main_upper_ms FROM feishu_sync_coverage WHERE source=?',(s['id'],)).fetchone()[0]==third['upper_ms']
    assert {mid:value[0] for mid,value in rig.originals(s['id']).items()}=={'dm-1':'单聊桦树 私人依据','new-one':'new tail while old unavailable','new-two':'new tail after old restored'}
