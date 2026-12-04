"""A full diagnostic store must not forget the user's required continue decision."""
import sqlite3
from smm_local.core import Archive
from smm_local.feishu import Feishu
from feishu_fixture import Rig


def test_disk_full_and_unwritable_diagnostics_remain_blocked_after_restart(tmp_path,monkeypatch):
    rig=Rig(Archive(tmp_path/'archive.sqlite3'),tmp_path/'profile');rig.configure();source=rig.choose('human-dm')[0]
    assert rig.sync()['status']=='complete'
    watermark=rig.manager.policy_list()[0]['main_upper_ms']
    task=rig.manager.start(source['id'],full=True)
    failures=[]
    def full(*args,**kwargs):
        failures.append(True)
        error=sqlite3.OperationalError('database or disk is full');error.sqlite_errorcode=sqlite3.SQLITE_FULL;error.sqlite_errorname='SQLITE_FULL';raise error
    with monkeypatch.context() as patch:
        patch.setattr(rig.manager,'_upsert',full)
        patch.setattr('smm_local.feishu_sync_worker.record',full)
        rig.manager.run_pending(once=True)
    assert len(failures)>=2, 'both page write and diagnostic persistence must actually fail'
    assert rig.manager.policy_list()[0]['main_upper_ms']==watermark
    # Space has been freed, and a new process has no memory of the exception.
    restarted=Feishu(rig.db,client_factory=rig.factory)
    assert restarted.auto_status()['blocked']=='space'
    before=len(rig.calls);restarted.run_pending(once=True)
    assert len(rig.calls)==before
    assert restarted.auto_status()['blocked']=='space'
    restarted.start(source['id'],expected_revision=restarted.auto_status()['revision_token'])
    restarted.run_pending(once=True)
    assert restarted.auto_status()['blocked'] is None
