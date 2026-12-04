"""An older candidate round table gains a nullable audit marker without polling."""
import copy
from smm_local.core import Archive
from smm_local.feishu import Feishu
from feishu_sync_fixture import IncrementalRig


def test_older_round_schema_upgrade_preserves_partial_full_and_choice(tmp_path,monkeypatch):
    clock={'now':1700000000};monkeypatch.setattr('smm_local.feishu.time.time',lambda:clock['now'])
    rig=IncrementalRig(Archive(tmp_path/'archive.sqlite3'),tmp_path/'profile');rig.configure();s=rig.choose('human-dm')[0];assert rig.sync()['status']=='complete'
    original=copy.deepcopy(rig.state['chat']['human-dm'][0]);rig.state['chat']['human-dm']=[];clock['now']+=5
    partial=rig.sync(s['id'],full=True);assert partial['status']=='partial';choice=rig.manager.policy_list()[0]['revision_token'];rig.manager.close()
    # Exact predecessor schema: the partial full row and all existing data
    # remain present, but this candidate's new nullable marker does not exist.
    with rig.db.connect() as c:
        c.execute('ALTER TABLE feishu_sync_round DROP COLUMN audit_upper_ms')
        prior=dict(c.execute('SELECT * FROM feishu_sync_round WHERE task=?',(partial['id'],)).fetchone())
    before=len(rig.calls);rig.manager=Feishu(rig.db,client_factory=rig.factory)
    assert len(rig.calls)==before and rig.manager.auto_status()['enabled'] is False
    assert rig.manager.policy_list()[0]['revision_token']==choice
    with rig.db.connect() as c:
        after=dict(c.execute('SELECT * FROM feishu_sync_round WHERE task=?',(partial['id'],)).fetchone())
        assert after.pop('audit_upper_ms') is None and after==prior
    rig.state['point']={'dm-1':original};clock['now']+=5;retry=rig.manager.start(s['id'],retry_failed=True);rig.manager.run_pending(once=True)
    assert rig.manager.task(retry['id'])['status']=='complete'
    assert rig.originals(s['id'])['dm-1'][0]=='单聊桦树 私人依据'
    assert rig.manager.policy_list()[0]['last_full_upper_ms']==partial['upper_ms']
    rig.manager.close()
