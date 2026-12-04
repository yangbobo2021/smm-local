"""A recovered historic audit never claims the later incremental window as full."""
import copy
from smm_local.core import Archive
from feishu_sync_fixture import IncrementalRig


def test_pending_audit_bound_is_visible_and_does_not_promote_full_watermark(tmp_path,monkeypatch):
    start=1700000000;clock={'now':start};monkeypatch.setattr('smm_local.feishu.time.time',lambda:clock['now'])
    rig=IncrementalRig(Archive(tmp_path/'archive.sqlite3'),tmp_path/'profile');rig.configure();s=rig.choose('human-dm')[0]
    assert rig.sync()['status']=='complete';original=copy.deepcopy(rig.state['chat']['human-dm'][0]);rig.state['chat']['human-dm']=[]
    clock['now']+=5;first=rig.sync(s['id'],full=True);assert first['status']=='partial'
    original_bound=(start+5)*1000+999;assert first['upper_ms']==original_bound
    assert next(t for t in rig.manager.status()['tasks'] if t['id']==first['id'])['work'][0]['historical_verification_upper_ms']==original_bound
    clock['now']+=5;second=rig.manager.start(s['id']);rig.manager.run_pending(once=True)
    assert rig.manager.task(second['id'])['status']=='partial'
    status=next(t for t in rig.manager.status()['tasks'] if t['id']==second['id'])['work'][0]
    assert status['upper_ms']==(start+10)*1000+999 and status['historical_verification_upper_ms']==original_bound
    assert rig.manager.policy_list()[0]['last_full_upper_ms']==start*1000+999
    rig.state['point']={'dm-1':original};clock['now']+=5;third=rig.manager.start(s['id']);rig.manager.run_pending(once=True)
    assert rig.manager.task(third['id'])['status']=='complete'
    assert rig.manager.policy_list()[0]['last_full_upper_ms']==original_bound
    assert next(t for t in rig.manager.status()['tasks'] if t['id']==third['id'])['work'][0]['historical_verification_upper_ms'] is None
