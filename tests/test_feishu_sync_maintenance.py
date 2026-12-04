"""Expected maintenance exclusion must pause the existing background poller."""
import time

from smm_local.archive_access import exclusive
from smm_local.core import Archive
from feishu_fixture import message
from feishu_sync_fixture import IncrementalRig


def test_worker_resumes_after_exclusive_maintenance_without_internal_error(tmp_path, monkeypatch):
    clock={'now':1700000000}
    monkeypatch.setattr('smm_local.feishu.time.time',lambda:clock['now'])
    rig=IncrementalRig(Archive(tmp_path/'archive.sqlite3'),tmp_path/'profile')
    rig.configure();source=rig.choose('human-dm')[0]
    assert rig.sync()['status']=='complete'
    rig.manager.auto_start(rig.manager.auto_status()['revision_token'],interval_seconds=60)
    rig.manager.run_pending(once=True)
    clock['now']+=61
    rig.state['chat']['human-dm'].append(message('after-maintenance','human-dm','exact maintenance resume body',clock['now']*1000))
    calls=[];tick=rig.manager.auto_tick
    def observed_tick():
        calls.append(1)
        return tick()
    monkeypatch.setattr(rig.manager,'auto_tick',observed_tick)
    try:
        with exclusive(rig.db.db_path):
            rig.manager.start_worker()
            deadline=time.monotonic()+3
            while len(calls)<2 and rig.manager.worker.is_alive() and time.monotonic()<deadline:time.sleep(.01)
            assert rig.manager.worker.is_alive(), 'normal maintenance stopped the message poller'
            assert len(calls)>=2 and getattr(rig.manager,'_worker_error',None) is None
        deadline=time.monotonic()+5
        while 'after-maintenance' not in rig.originals(source['id']) and time.monotonic()<deadline:time.sleep(.01)
        assert rig.originals(source['id'])['after-maintenance'][0]=='exact maintenance resume body'
        assert rig.manager.auto_status()['enabled'] is True
        assert rig.manager.auto_status()['worker_error'] is None
        assert rig.manager.auto_status()['blocked'] is None
        with rig.db.connect() as con:
            assert con.execute('SELECT COUNT(*) FROM feishu_sync_errors').fetchone()[0]==0
    finally:rig.manager.close()
