"""Web cleanup resumes an already authorized task without retaining its token."""
from contextlib import contextmanager
import ctypes
import json
import os
import subprocess
import time

import pytest
from fastapi.testclient import TestClient

from smm_local.api import create_app
from smm_local import references
from smm_local.archive_access import maintenance_root
from smm_local.feishu_storage import Storage
from smm_local.feishu_storage_jobs import StorageJobs
from feishu_storage_process import prepare,launch,export_evidence
from test_feishu_storage_faults import finish


class CleanupBlock:
    def __init__(self,work,committed=True,leaf='candidate.sqlite3'):self.work=work;self.handle=None;self.blocked=False;self.committed=committed;self.denied=[];self.leaf=leaf
    def hold(self):
        if os.name=='nt':
            from ctypes import wintypes
            self.kernel=ctypes.WinDLL('kernel32',use_last_error=True)
            self.kernel.CreateFileW.argtypes=[wintypes.LPCWSTR,wintypes.DWORD,wintypes.DWORD,ctypes.c_void_p,wintypes.DWORD,wintypes.DWORD,wintypes.HANDLE]
            self.kernel.CreateFileW.restype=wintypes.HANDLE
            self.kernel.CloseHandle.argtypes=[wintypes.HANDLE]
            leaf=self.work/('original.sqlite3' if self.committed else self.leaf)
            self.handle=self.kernel.CreateFileW(str(leaf),0x80000000,3,None,3,0,None)
            assert self.handle not in (None,ctypes.c_void_p(-1).value)
            self.blocked=True
            # Prove the exact leaf cannot disappear; a deny-ACL alone can
            # leave only an empty directory under Windows deletion rules.
            assert leaf.stat().st_size>0
            with pytest.raises(PermissionError):leaf.unlink()
            if not self.committed:
                import psutil
                self.account=psutil.Process().username();self.denied.append(self.work)
                result=subprocess.run(['icacls.exe',str(self.work),'/deny',self.account+':(WD,AD)'],capture_output=True,timeout=15)
                assert result.returncode==0,(result.stdout,result.stderr)
                with pytest.raises(PermissionError):(self.work/'write-probe').write_bytes(b'forbidden')
            assert leaf in list(self.work.rglob('*'))
        else:self.work.chmod(0o500)
        self.blocked=True
    def release(self):
        if not self.blocked:return
        try:
            if os.name=='nt' and not self.committed:
                for path in reversed(self.denied):
                    result=subprocess.run(['icacls.exe',str(path),'/remove:d',self.account],capture_output=True,timeout=15)
                    assert result.returncode==0,(result.stdout,result.stderr)
            elif os.name!='nt':self.work.chmod(0o700)
        finally:
            if os.name=='nt':assert self.kernel.CloseHandle(self.handle)
            self.blocked=False


@contextmanager
def actual_pending_cleanup(root,mode='lossless',committed=True):
    db,source,ordinary,coord=prepare(root,mode)
    before=db.read(source['conversation_id'],include_message_ids=True)['messages']
    user=next(m for m in before if m['feishu']['message_id']=='legacy-user')
    user_ref=references.issue(db,source['conversation_id'],[user])
    child,barrier=launch(db,'cleanup_pending' if committed else 'converting',coord)
    work=maintenance_root(db.db_path)/barrier['task_id'];block=CleanupBlock(work,committed)
    try:
        block.hold();pending=finish(child,coord)
        assert pending['status']=='cleanup_pending' and pending['committed'] is committed
        assert pending['cleanup_pending_bytes']>0 and work.exists()
        yield db,source,ordinary,coord,pending,block,user_ref
    finally:
        block.release()
        if child.poll() is None:child.kill();child.communicate(timeout=10)
        # A failing red test must still clean its own already authorized task.
        token=json.loads((coord/'inputs.json').read_text(encoding='utf-8'))['preview_token']
        jobs=StorageJobs(db)
        if jobs.storage.task(barrier['task_id'])['status']=='cleanup_pending':
            jobs.start(token);jobs.run_pending(once=True)
        export_evidence(coord,'web-cleanup-'+mode+'-'+root.parent.name)


@pytest.mark.parametrize('mode',['lossless','retention'])
@pytest.mark.parametrize('committed',[True,False])
def test_http_retry_cleanup_keeps_task_identity_and_never_reapplies(tmp_path,monkeypatch,mode,committed):
    with actual_pending_cleanup(tmp_path/'pending',mode,committed) as (db,source,ordinary,coord,pending,block,user_ref):
        other,other_source,_,_=prepare(tmp_path/'other')
        previous=Storage(db).tasks();previous_body=db.read(source['conversation_id'])
        other_body=other.read(other_source['conversation_id'])
        with TestClient(create_app(other,auto_sync=False,sync_on_start=False)) as other_api:
            foreign=other_api.post('/api/feishu/storage/task/'+pending['id']+'/cleanup',json={})
            assert foreign.status_code==400,foreign.text
            assert Storage(other).tasks()=={} and Storage(db).tasks()==previous
            assert other.read(other_source['conversation_id'])==other_body and db.read(source['conversation_id'])==previous_body
        ids=set(Storage(db).tasks());runs=[];original=StorageJobs._run
        def observe(self,task):runs.append(task['id']);return original(self,task)
        monkeypatch.setattr(StorageJobs,'_run',observe)
        path='/api/feishu/storage/task/'+pending['id']+'/cleanup'
        with TestClient(create_app(db,auto_sync=False,sync_on_start=False)) as api:
            wrong=api.post('/api/feishu/storage/task/st_'+'f'*32+'/cleanup',json={})
            assert wrong.status_code==400,wrong.text
            response=api.post(path,json={});assert response.status_code==200,response.text
            assert response.json()['id']==pending['id'] and response.json()['mode']==mode
            deadline=time.monotonic()+10
            while Storage(db).task(pending['id']).get('cleanup_requested'):
                assert time.monotonic()<deadline
                time.sleep(.02)
            block.release()
            response=api.post(path,json={});assert response.status_code==200,response.text
            while True:
                current=api.get('/api/feishu/storage/task/'+pending['id']).json()
                if current['status']==('succeeded' if committed else 'failed'):break
                assert time.monotonic()<deadline,current
                time.sleep(.03)
            before_repeat=Storage(db).tasks()
            assert api.post(path,json={}).json()['id']==pending['id']
            assert Storage(db).tasks()==before_repeat
            assert set(before_repeat)==ids and runs==[]
            assert current['mode']==mode and current['cleanup_pending_bytes']==0 and not block.work.exists()
            expected={'legacy-user':'长用户 oldhumananchor '*1500,'legacy-app':('旧机器人 oldbotanchor '*1500) if mode=='lossless' or not committed else ('旧机器人 oldbotanchor '*1500)[:300]}
            assert {m['feishu']['message_id']:m['text'] for m in db.read(source['conversation_id'])['messages']}==expected
            assert references.read(db,user_ref)['messages'][0]['text']==expected['legacy-user']
            assert any(p['id']==ordinary['id'] and p['name']=='普通项目' for p in db.projects())
            raw=''.join(p.read_text(encoding='utf-8') for p in maintenance_root(db.db_path).rglob('*.json'))
            assert json.loads((coord/'inputs.json').read_text())['preview_token'] not in raw
            (coord/'web-cleanup-result.json').write_text(json.dumps({'pending':pending,'completed':current,'same_task_ids':sorted(ids),'maintenance_runs_on_retry':runs},ensure_ascii=False),encoding='utf-8')


def test_cleanup_retry_rejects_pending_and_other_archive(tmp_path):
    db,_,_,coord=prepare(tmp_path/'one');other,_,_,_=prepare(tmp_path/'two')
    jobs=StorageJobs(db);task=jobs.start(Storage(db).preview()['preview_token'])
    try:
        from smm_local.feishu_cli import FeishuError
        before=Storage(db).tasks()
        with pytest.raises(FeishuError):jobs.retry_cleanup(task['id'])
        assert Storage(db).tasks()==before
        with pytest.raises(FeishuError):StorageJobs(other).retry_cleanup(task['id'])
        assert Storage(other).tasks()=={}
    finally:jobs.stop(task['id'])


def test_busy_task_keeps_unremovable_reserve_as_pending_cleanup(tmp_path):
    db,source,_,coord=prepare(tmp_path);jobs=StorageJobs(db)
    task=jobs.start(Storage(db).preview()['preview_token'])
    work=maintenance_root(db.db_path)/task['id'];block=CleanupBlock(work,False,leaf='reserve')
    reader=db.connect()
    try:
        reader.execute('SELECT COUNT(*) FROM messages').fetchone();block.hold()
        jobs.run_pending(once=True);pending=Storage(db).task(task['id'])
        actual=sum(p.stat().st_size for p in work.rglob('*') if p.is_file())
        assert pending['status']=='cleanup_pending' and pending['committed'] is False
        assert actual>0 and pending['cleanup_pending_bytes']==actual
        assert pending['error']['code']=='archive_busy'
    finally:block.release();reader.close()
    jobs.retry_cleanup(task['id']);jobs.run_pending(once=True)
    result=Storage(db).task(task['id'])
    assert result['status']=='failed' and result['cleanup_pending_bytes']==0 and not work.exists()
    assert {m['feishu']['message_id']:m['text'] for m in db.read(source['conversation_id'])['messages']}=={'legacy-user':'长用户 oldhumananchor '*1500,'legacy-app':'旧机器人 oldbotanchor '*1500}
    (coord/'busy-reserve-result.json').write_text(json.dumps({'pending':pending,'actual_pending_bytes':actual,'completed':result}),encoding='utf-8')
    export_evidence(coord,'busy-reserve-cleanup')
