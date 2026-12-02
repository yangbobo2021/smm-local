"""Native failure boundaries: originals survive and cleanup is measurable."""
from feishu_storage_actors import python_argv
import ctypes
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

import pytest

from smm_local.archive_access import maintenance_root
from smm_local.core import Archive
from smm_local.feishu_cli import FeishuError
from smm_local.feishu_storage import Storage,fingerprint
from smm_local.feishu_storage_jobs import StorageJobs
from feishu_storage_process import prepare,launch,environment,export_evidence


def finish(child,coord):
    (coord/'release').write_text('release',encoding='utf-8')
    out,err=child.communicate(timeout=30)
    (coord/'worker.stdout').write_bytes(out);(coord/'worker.stderr').write_bytes(err)
    assert child.returncode==0,err.decode('utf-8','replace')
    return json.loads(out)


def check_original(db,source):
    assert {m['feishu']['message_id']:m['text'] for m in db.read(source['conversation_id'])['messages']}=={
        'legacy-user':'长用户 oldhumananchor '*1500,'legacy-app':'旧机器人 oldbotanchor '*1500}


def test_real_cleanup_retry_invalidates_other_preview(tmp_path):
    db,source,ordinary,coord=prepare(tmp_path)
    projects_before=db.projects()
    assert any(p['id']==ordinary['id'] and p['name']=='普通项目' for p in projects_before)
    child,barrier=launch(db,'cleanup_pending',coord);work=maintenance_root(db.db_path)/barrier['task_id']
    handle=None
    try:
        if os.name=='nt':
            from ctypes import wintypes
            kernel=ctypes.WinDLL('kernel32',use_last_error=True)
            kernel.CreateFileW.argtypes=[wintypes.LPCWSTR,wintypes.DWORD,wintypes.DWORD,ctypes.c_void_p,wintypes.DWORD,wintypes.DWORD,wintypes.HANDLE]
            kernel.CreateFileW.restype=wintypes.HANDLE
            handle=kernel.CreateFileW(str(work/'original.sqlite3'),0x80000000,3,None,3,0,None)
            assert handle not in (None,ctypes.c_void_p(-1).value),ctypes.get_last_error()
            kernel.CloseHandle.argtypes=[wintypes.HANDLE]
        else:work.chmod(0o500)
        pending=finish(child,coord)
        assert pending['status']=='cleanup_pending' and pending['committed'] is True
        actual=sum(p.stat().st_size for p in work.rglob('*') if p.is_file())
        assert actual>0 and pending['cleanup_pending_bytes']==actual and work.exists()
        check_original(db,source)
        # Preview is legal while cleanup is pending, but its task-state binding
        # must expire when another entry completes that cleanup.
        stale=Storage(db).preview()
    finally:
        if os.name=='nt' and handle not in (None,ctypes.c_void_p(-1).value):kernel.CloseHandle(handle)
        elif work.exists():work.chmod(0o700)
        if child.poll() is None:child.kill();child.communicate(timeout=5)
    jobs=StorageJobs(db)
    original=json.loads((coord/'inputs.json').read_text(encoding='utf-8'))['preview_token']
    repeated=jobs.start(original);assert repeated['id']==barrier['task_id']
    jobs.run_pending(once=True)
    task=Storage(db).task(repeated['id'])
    assert task['status']=='succeeded' and task['cleanup_pending_bytes']==0 and not work.exists()
    assert task['net_saved_bytes']==task['before_space']['managed_total_bytes']-task['after_space']['managed_total_bytes']
    check_original(db,source)
    task_ids_before=set(jobs.storage.tasks())
    try:
        with pytest.raises(FeishuError,match='重新预览'):jobs.start(stale['preview_token'])
        assert set(jobs.storage.tasks())==task_ids_before
        assert db.projects()==projects_before
    finally:
        for t in jobs.storage.tasks().values():
            if t['status']=='pending':jobs.stop(t['id'])
        (coord/'cleanup-result.json').write_text(json.dumps({'pending':pending,'actual_pending_bytes':actual,'completed':task}),encoding='utf-8')
        export_evidence(coord,'native-cleanup-retry')


def test_external_legacy_sqlite_handle_prevents_switch(tmp_path):
    db,source,ordinary,coord=prepare(tmp_path);before=fingerprint(db)
    code='import sqlite3,sys; c=sqlite3.connect(sys.argv[1]);c.execute("SELECT COUNT(*) FROM messages").fetchone();print("READY",flush=True);sys.stdin.readline();c.close()'
    child=subprocess.Popen(python_argv('-c',code,str(db.db_path)),env=environment(),stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    try:
        ready=child.stdout.readline();(coord/'legacy-handle-ready.bin').write_bytes(ready)
        assert ready.strip()==b'READY'
        jobs=StorageJobs(db);task=jobs.start(Storage(db).preview()['preview_token']);jobs.run_pending(once=True)
        result=jobs.storage.task(task['id'])
        assert result['status']=='failed' and result['committed'] is False and result['error']['code']=='archive_busy',result
        assert not (maintenance_root(db.db_path)/task['id']).exists()
        assert fingerprint(db)==before;check_original(db,source)
        (coord/'legacy-handle.json').write_text(json.dumps({'holder_pid':child.pid,'task':result}),encoding='utf-8')
    finally:
        child.communicate(b'close\n',timeout=10)
        export_evidence(coord,'native-legacy-handle')


def test_corrupt_candidate_never_replaces_original(tmp_path):
    db,source,ordinary,coord=prepare(tmp_path);before=fingerprint(db)
    class BrokenCandidate(StorageJobs):
        def _phase(self,task,phase):
            super()._phase(task,phase)
            if phase=='validating':
                with (self.root/task['id']/'candidate.sqlite3').open('r+b') as stream:
                    stream.seek(0);stream.write(b'BAD SQLite HEADER');stream.flush();os.fsync(stream.fileno())
    jobs=BrokenCandidate(db);task=jobs.start(Storage(db).preview()['preview_token']);jobs.run_pending(once=True)
    result=jobs.storage.task(task['id'])
    assert result['status']=='failed' and result['committed'] is False and result['error']['code']=='storage',result
    assert fingerprint(db)==before;check_original(db,source)
    assert not (maintenance_root(db.db_path)/task['id']).exists()
    (coord/'corrupt-candidate.json').write_text(json.dumps(result),encoding='utf-8');export_evidence(coord,'corrupt-candidate')


def test_two_archives_in_same_directory_are_independent(tmp_path):
    left=tmp_path/'left';db,source,ordinary,coord=prepare(left)
    other=Archive(db.db_path.with_name('independent.sqlite3'));other.create_project('B MUST STAY')
    from smm_local.feishu import Feishu
    Feishu(other)
    before=fingerprint(other)
    first=StorageJobs(db);second=StorageJobs(other)
    a=first.start(Storage(db).preview()['preview_token']);b=second.start(Storage(other).preview()['preview_token'])
    assert maintenance_root(db.db_path)!=maintenance_root(other.db_path)
    second.stop(b['id']);first.run_pending(once=True)
    assert first.storage.task(a['id'])['status']=='succeeded'
    assert second.storage.task(b['id'])['status']=='stopped' and fingerprint(other)==before
    assert [p['name'] for p in other.projects()]==['B MUST STAY']
    check_original(db,source)


def test_actual_bounded_volume_full_preserves_original(tmp_path):
    location=os.environ.get('SMM011_BOUNDED_VOLUME')
    if not location:pytest.skip('requires a separately provisioned bounded volume; never fill the host disk')
    volume=Path(location).resolve();marker=json.loads((volume/'.smm011-volume.json').read_text(encoding='utf-8'))
    assert marker['purpose']=='011 isolated bounded-volume acceptance'
    capacity=shutil.disk_usage(volume)
    assert 384*1024**2<=capacity.total<=2*1024**3 and capacity.free>300*1024**2
    host=tmp_path.resolve()
    if os.name=='nt':assert volume.drive.lower()!=host.drive.lower()
    else:assert volume.stat().st_dev!=host.stat().st_dev
    assert shutil.disk_usage(host).free>2*1024**3
    from uuid import uuid4
    owned=volume/('smm011-'+uuid4().hex);owned.mkdir()
    child=None;filler=owned/'owned-volume-filler.bin'
    try:
        db,source,ordinary,coord=prepare(owned/'business')
        before=fingerprint(db);child,barrier=launch(db,'converting',coord)
        wrote=0;error=None;chunk=b'F'*(1024*1024)
        with filler.open('wb',buffering=0) as stream:
            try:
                while wrote<=capacity.total:
                    wrote+=stream.write(chunk)
                raise AssertionError('filesystem did not enforce the recorded bounded capacity')
            except OSError as exc:
                assert exc.errno==28 or getattr(exc,'winerror',None)==112,repr(exc)
                error={'errno':exc.errno,'winerror':getattr(exc,'winerror',None),'message':str(exc)}
        free_at_full=shutil.disk_usage(volume).free
        # Do not persist new evidence on the full target volume. The child can
        # release its real checkpoint reserve and publish an explicit failure.
        (coord/'release').touch()
        out,err=child.communicate(timeout=30)
        assert child.returncode==0,err.decode('utf-8','replace')
        result=json.loads(out)
        assert result['status']=='failed' and result['committed'] is False and result['error']['code']=='space',result
        assert not (maintenance_root(db.db_path)/result['id']).exists()
        assert fingerprint(db)==before;check_original(db,source)
        report={'volume':str(volume),'device':volume.stat().st_dev,'capacity':capacity.total,'filled_bytes':wrote,
                'free_at_full':free_at_full,'native_error':error,'task':result}
        (tmp_path/'bounded-volume.json').write_text(json.dumps(report),encoding='utf-8')
        export_evidence(tmp_path,'bounded-volume-full')
    finally:
        if child is not None and child.poll() is None:child.kill();child.communicate(timeout=5)
        filler.unlink(missing_ok=True)
        shutil.rmtree(owned)
