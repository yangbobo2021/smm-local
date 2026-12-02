"""A completed checkpoint is not yet a usable public success while EX is held."""
import threading

import pytest

from smm_local import archive_access
from smm_local.feishu_storage import Storage
from smm_local.feishu_storage_jobs import StorageJobs
from feishu_storage_process import prepare
from test_feishu_storage_faults import check_original


def test_success_is_visible_only_after_the_archive_lease_is_available(tmp_path,monkeypatch):
    db,source,ordinary,coord=prepare(tmp_path);jobs=StorageJobs(db)
    task=jobs.start(Storage(db).preview()['preview_token'])
    saved=threading.Event();release=threading.Event();original=archive_access.save_state
    def observed(path,state):
        original(path,state)
        if state['id']==task['id'] and state.get('status')=='succeeded' and not saved.is_set():
            saved.set();assert release.wait(10),'terminal checkpoint observation timed out'
    monkeypatch.setattr(archive_access,'save_state',observed)
    worker=threading.Thread(target=lambda:jobs.run_pending(once=True));worker.start()
    try:
        assert saved.wait(20),'maintenance never reached its terminal checkpoint'
        with pytest.raises(archive_access.ArchiveBusy):
            with db.connect():pass
        # Both the dedicated task and status/MCP facade must withhold success;
        # the raw checkpoint remains intact for crash recovery.
        assert Storage(db).task(task['id'])['status']=='running'
        assert next(t for t in Storage(db).status()['tasks'] if t['id']==task['id'])['status']=='running'
        assert archive_access.state_for(db.db_path)['status']=='succeeded'
    finally:release.set();worker.join(20)
    assert not worker.is_alive()
    assert jobs.storage.task(task['id'])['status']=='succeeded'
    check_original(db,source)
    assert any(p['id']==ordinary['id'] for p in db.projects())


def test_handoff_preserves_history_and_accepted_token_without_reexecution(tmp_path):
    db,source,ordinary,coord=prepare(tmp_path);jobs=StorageJobs(db)
    first=jobs.start(Storage(db).preview()['preview_token']);jobs.run_pending(once=True)
    preview=Storage(db).preview();current=jobs.start(preview['preview_token']);jobs.run_pending(once=True)
    records=jobs.storage.tasks()
    assert all(t['status']=='succeeded' for t in records.values())
    # Model the same durable finished/EX overlap independently of its worker.
    # Readiness must depend on the real lease, not an in-memory worker flag.
    with archive_access.exclusive(db.db_path):
        assert jobs.storage.task(first['id'])['status']=='succeeded'
        assert jobs.storage.task(current['id'])['status']=='running'
        repeated=jobs.start(preview['preview_token'])
        assert (repeated['id'],repeated['status'])==(current['id'],'running')
        stopped=jobs.stop(current['id'])
        assert (stopped['id'],stopped['status'])==(current['id'],'running')
        assert jobs.storage.tasks()==records, 'public handoff state leaked into durable scheduling or cancellation'
    assert jobs.storage.task(current['id'])['status']=='succeeded'
    assert jobs.storage.tasks()==records
    check_original(db,source)
