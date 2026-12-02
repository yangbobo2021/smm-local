"""Explicit, recoverable maintenance in the existing ordinary-user service."""
import hashlib
import os
from pathlib import Path
import shutil
import sqlite3
import threading
import time
from uuid import uuid4

from .archive_access import (ArchiveBusy,Lease,exclusive,maintenance_root,save_state,state_for,
    recover_switch,reject_unleased_handles,_check_database,complete_state,sync_directory,ACTIVE_PHASES)
from .archive_protocol import control_lock
from .core import Archive,utcnow
from .feishu_cli import FeishuError
from .feishu_storage import Storage,compact,fingerprint,logical_hashes,space


class StorageJobs:
    def __init__(self,db):
        self.db=db;self.storage=Storage(db)
        self.shutdown=threading.Event();self.worker=None;self.lock=threading.Lock()
        self.session_id=uuid4().hex;self.last_check=0

    @property
    def root(self):return maintenance_root(self.db.db_path)

    def _save(self,task):
        with control_lock(self.root/'control.lock'):
            current=self.storage.tasks().get(task['id'],{})
            task['cancel_requested']=bool(current.get('cancel_requested',task.get('cancel_requested',False)))
            if current.get('stop_disposition'):task['stop_disposition']=current['stop_disposition']
            save_state(self.db.db_path,task)

    def _phase(self,task,phase):
        if not task.get('committed') and self._cancelled(task):
            raise FeishuError('stopped','存储任务已停止；未提交候选不会生效')
        task.update(phase=phase,updated_at=utcnow())
        self._save(task)

    def _cancelled(self,task):
        return self.shutdown.is_set() or self.storage.task_record(task['id']).get('cancel_requested',False)

    def _check(self,task):
        now=time.monotonic()
        if now-self.last_check<.05:return
        self.last_check=now
        if not task.get('committed') and self._cancelled(task):
            raise FeishuError('stopped','存储任务已停止；未提交候选不会生效')
        work=self.root/task['id']
        actual=sum(p.stat().st_size for p in work.rglob('*') if p.is_file())
        task['peak_work_bytes']=max(task.get('peak_work_bytes',0),actual)
        limit=task.get('execution_budget',task['before_space'])['required_free_bytes']
        if actual>limit:
            raise FeishuError('space','实际维护文件已超过3×L+256MiB预算，未发布候选')
        if shutil.disk_usage(self.db.db_path.resolve().parent).free<16*1024*1024:
            raise FeishuError('space','维护运行中可用空间不足，未发布候选')

    def _writers(self):
        with self.db.connect() as con:
            for table,field,states in [('feishu_tasks','status',('pending','running','stopping')),
                 ('feishu_knowledge_tasks','status',('pending','running','stopping')),
                 ('document_upload_jobs','state',('pending',))]:
                if con.execute('SELECT 1 FROM sqlite_master WHERE name=?',(table,)).fetchone():
                    if con.execute(f'SELECT 1 FROM {table} WHERE {field} IN ('+','.join('?' for _ in states)+') LIMIT 1',states).fetchone():
                        raise ArchiveBusy('仍有飞书更新或文档上传任务进行中')

    def start(self,token):
        if not isinstance(token,str) or len(token)>20000:
            raise FeishuError('input','请提交预览返回的token')
        token_hash=hashlib.sha256(token.encode()).hexdigest()
        self.root.mkdir(mode=0o700,parents=True,exist_ok=True)
        if self.root.is_symlink():raise FeishuError('input','维护目录不能是符号链接')
        with control_lock(self.root/'control.lock'):
            for task in self.storage.tasks().values():
                if task.get('token_hash')==token_hash:
                    if task['status']=='cleanup_pending':
                        task['cleanup_requested']=True;save_state(self.db.db_path,task)
                    return self.storage.task(task['id'])
            payload=self.storage.validate(token);self._writers()
            if any(t['status'] in {'pending','running','stopping','cleanup_pending'} for t in self.storage.tasks().values()):
                raise ArchiveBusy()
            budget=space(self.db)
            if budget['available_free_bytes']<budget['required_free_bytes']:
                raise FeishuError('space','可用空间低于3×L+256MiB；未开始维护，请先释放空间')
            task={'id':'st_'+uuid4().hex,'token_hash':token_hash,'mode':payload['mode'],
                  'input_fingerprint':payload['fingerprint'],'input_task_state':payload['task_state'],'status':'pending','phase':'pending',
                  'accepted_by':self.session_id,'cancel_requested':False,'created_at':utcnow(),'error':None,'committed':False,
                  'cleanup_pending_bytes':0,'before_space':budget,'after_space':None}
            work=self.root/task['id'];work.mkdir(mode=0o700)
            # Real allocation, not sparse truncation. Free this on error so a
            # physically full volume can still publish a failure checkpoint.
            try:
                with (work/'reserve').open('wb') as stream:
                    stream.write(b'\0'*(1024*1024));stream.flush();os.fsync(stream.fileno())
                save_state(self.db.db_path,task)
            except OSError:
                shutil.rmtree(work,ignore_errors=True)
                raise FeishuError('space','无法创建维护检查点，未变更原档案') from None
        return task

    def stop(self,task_id):
        with control_lock(self.root/'control.lock'):
            task=self.storage.task_record(task_id)
            if task['status'] in {'pending','running','stopping'}:
                task['cancel_requested']=True
                if task['phase']=='pending':
                    work=self.root/task_id
                    try:shutil.rmtree(work)
                    except OSError as exc:
                        task.update(status='cleanup_pending',phase='cleanup_pending',completion_status='stopped',cleanup_error=str(exc),
                                    cleanup_pending_bytes=sum(p.stat().st_size for p in work.rglob('*') if p.is_file()))
                    else:task.update(status='stopped',phase='finished',finished_at=utcnow())
                else:
                    task['status']='stopping'
                    task['stop_disposition']='正在完成短切换及可用性收尾' if task.get('committed') or task['phase']=='switching' else '已请求停止，等待撤销未发布候选'
                save_state(self.db.db_path,task)
        return self.storage.task(task_id)

    def retry_cleanup(self,task_id):
        """Resume cleanup of this archive's already authorized task only.

        No preview/token is recreated and no conversion is queued. Serialize
        with recovery so an in-flight failure cannot erase a new retry flag.
        """
        with exclusive(self.db.db_path):
            with control_lock(self.root/'control.lock'):
                task=self.storage.task_record(task_id)
                if task.get('phase')=='finished' and task.get('status') in {'succeeded','failed','stopped'}:
                    pass  # Idempotent result, never start another maintenance.
                else:
                    current=state_for(self.db.db_path)
                    if (task.get('status')!='cleanup_pending' or task.get('phase')!='cleanup_pending'
                            or not current or current.get('id')!=task_id or not task.get('token_hash')):
                        raise FeishuError('conflict','仅能重试本档案当前已授权任务的待清理部分，请刷新任务状态')
                    task['cleanup_requested']=True
                    save_state(self.db.db_path,task)
        return self.storage.task(task_id)

    def start_worker(self):
        with self.lock:
            if self.worker is None or not self.worker.is_alive():
                self.shutdown.clear()
                self.worker=threading.Thread(target=self.run_pending,name='smm-feishu-storage',daemon=True);self.worker.start()

    def close(self):
        self.shutdown.set()
        if self.worker:self.worker.join(timeout=5)

    def _run(self,task):
        # Keep the exclusive lease through failure recovery and terminal save.
        # No reader can race the worker to publish a contradictory outcome.
        try:
            with exclusive(self.db.db_path):return self._run_locked(task)
        except ArchiveBusy as exc:
            work=self.root/task['id']
            self._release_reserve(task)
            task.update(error={'code':exc.code,'message':str(exc)},committed=False)
            try:shutil.rmtree(work)
            except OSError as cleanup:
                task.update(status='cleanup_pending',phase='cleanup_pending',completion_status='failed',
                            cleanup_error=str(cleanup),cleanup_requested=False,
                            cleanup_pending_bytes=sum(p.stat().st_size for p in work.rglob('*') if p.is_file()))
                self._save(task);return
            complete_state(self.db.db_path,task,'failed')

    def _release_reserve(self,task):
        # Permission failure is not extra space. Keep the bytes accounted for
        # and continue publishing a recoverable failure/cleanup checkpoint.
        try:(self.root/task['id']/'reserve').unlink(missing_ok=True)
        except OSError as exc:task['reserve_release_error']=str(exc)

    def _run_locked(self,task):
        path=self.db.db_path.resolve();work=self.root/task['id']
        candidate,old=work/'candidate.sqlite3',work/'original.sqlite3'
        try:
            self._writers()
            with exclusive(path):
                reject_unleased_handles(path)
                from .archive_protocol import digest
                previous_tasks={key:value for key,value in self.storage.tasks().items() if key!=task['id']}
                if fingerprint(self.db)!=task['input_fingerprint'] or digest(previous_tasks)!=task['input_task_state']:
                    raise FeishuError('conflict','档案在执行前已变化，请重新预览')
                self._writers();budget=space(self.db)
                if budget['available_free_bytes']<budget['required_free_bytes']:
                    raise FeishuError('space','排他复核时可用空间不足，未变更原件')
                task.update(status='running',execution_budget=budget)
                self._phase(task,'preparing');self._check(task)
                self._phase(task,'copying')
                source=sqlite3.connect(path);target=sqlite3.connect(candidate)
                try:source.backup(target,pages=128,progress=lambda *_:self._check(task))
                finally:target.close();source.close()
                staged=Archive(candidate)
                check=lambda:self._check(task)
                with staged.connect() as con:baseline=logical_hashes(con,check=check)
                self._phase(task,'converting');self._check(task)
                def cancelled():
                    self._check(task)
                    return self._cancelled(task)
                if task['mode']=='retention':
                    from .feishu_retention import apply_archive
                    task['retention_effect']=apply_archive(staged,cancelled=cancelled)
                    with staged.connect() as con:baseline=logical_hashes(con,check=check)
                with staged.connect() as con:compact(con,cancelled=cancelled)
                self._check(task);self._phase(task,'validating')
                with staged.connect() as con:
                    if logical_hashes(con,check=check)!=baseline:raise ValueError('紧凑编码改变了逻辑内容/索引，未发布候选')
                    if con.execute('PRAGMA integrity_check').fetchone()[0]!='ok' or con.execute('PRAGMA foreign_key_check').fetchone():
                        raise ValueError('候选数据库完整性校验失败')
                    for row in con.execute("SELECT name FROM sqlite_master WHERE type='table' AND sql LIKE 'CREATE VIRTUAL TABLE%fts5%'").fetchall():
                        name=row[0].replace('"','""');con.execute(f'INSERT INTO "{name}"("{name}") VALUES(\'integrity-check\')')
                    con.commit();con.execute('PRAGMA wal_checkpoint(TRUNCATE)')
                with staged.connect() as con:
                    con.set_progress_handler(lambda:int(self._cancelled(task)),100000)
                    con.execute('VACUUM');con.set_progress_handler(None,0)
                    con.execute('PRAGMA wal_checkpoint(TRUNCATE)');con.execute('PRAGMA journal_mode=DELETE')
                self._check(task);_check_database(candidate,check)
                reject_unleased_handles(path)
                source=sqlite3.connect(path)
                try:
                    if source.execute('PRAGMA wal_checkpoint(TRUNCATE)').fetchone()[0]:raise ArchiveBusy()
                finally:source.close()
                with candidate.open('r+b') as stream:
                    os.fsync(stream.fileno());task['candidate_sha256']=hashlib.file_digest(stream,'sha256').hexdigest()
                self._check(task);self._phase(task,'switching')
                os.replace(path,old);sync_directory(path.parent);sync_directory(work)
                os.replace(candidate,path);sync_directory(path.parent)
                # Only this durable bit makes the candidate authoritative.
                task['committed']=True;self._phase(task,'committed');self._phase(task,'verifying')
                _check_database(path)
                usable=Archive(path)
                with usable.connect() as con:
                    if logical_hashes(con)!=baseline:raise ValueError('切换后内容/索引校验不一致，保留恢复材料')
                    source_ids=[r[0] for r in con.execute('SELECT conversation_id FROM feishu_sources WHERE active=1 AND visible=1')]
                for cid in source_ids:usable.read(cid)
                self._phase(task,'cleanup_pending')
                try:shutil.rmtree(work)
                except OSError as exc:
                    task.update(status='cleanup_pending',phase='cleanup_pending',completion_status='succeeded',cleanup_error=str(exc),
                                cleanup_pending_bytes=sum(p.stat().st_size for p in work.rglob('*') if p.is_file()),cleanup_requested=False)
                    self._save(task);return
                complete_state(path,task,'succeeded')
        except Exception as exc:
            # Free the reserved bytes before writing any terminal checkpoint.
            self._release_reserve(task)
            if task.get('committed'):
                task.update(status='failed',error={'code':'recovery_required','message':str(exc)})
                self._save(task);return
            error=exc.result() if isinstance(exc,FeishuError) else {'code':getattr(exc,'code','storage'),'message':str(exc)}
            if self._cancelled(task):error={'code':'stopped','message':'维护已中止，原档案保持可用'}
            task.update(error=error,completion_status='stopped' if error['code']=='stopped' else 'failed')
            try:
                with exclusive(path):
                    if old.exists():
                        for suffix in ('-wal','-shm'):Path(str(path)+suffix).unlink(missing_ok=True)
                        os.replace(old,path);sync_directory(path.parent)
                    if not path.is_file():raise ValueError('恢复原档案失败，保留阶段记录')
                    try:
                        if work.exists():shutil.rmtree(work)
                    except OSError as cleanup:
                        task.update(status='cleanup_pending',phase='cleanup_pending',cleanup_requested=False,cleanup_error=str(cleanup),
                                    cleanup_pending_bytes=sum(p.stat().st_size for p in work.rglob('*') if p.is_file()))
                        self._save(task);return
                    complete_state(path,task,task['completion_status'])
            except Exception as recovery:
                task.update(status='failed',phase='switching',error={'code':'recovery_required','message':str(recovery)})
                self._save(task)

    def run_pending(self,once=False):
        try:
            with Lease(self.root/'worker.lock',exclusive=True):
                attempted_cleanup=set()
                while not self.shutdown.is_set():
                    current=state_for(self.db.db_path)
                    if current and (current.get('phase') in ACTIVE_PHASES or
                        current.get('phase')=='cleanup_pending' and current['id'] not in attempted_cleanup or
                        current.get('phase')=='pending' and current.get('accepted_by')!=self.session_id):
                        attempted_cleanup.add(current['id'])
                        with exclusive(self.db.db_path):recover_switch(self.db.db_path)
                    tasks=self.storage.tasks()
                    pending=next((t for t in tasks.values() if t['status']=='pending' or
                        t['status']=='cleanup_pending' and (t['id'] not in attempted_cleanup or t.get('cleanup_requested'))),None)
                    if pending:
                        if pending['status']=='cleanup_pending':
                            attempted_cleanup.add(pending['id'])
                            with exclusive(self.db.db_path):recover_switch(self.db.db_path)
                        else:self._run(pending)
                    if once:return
                    self.shutdown.wait(.25)
        except ArchiveBusy:return
