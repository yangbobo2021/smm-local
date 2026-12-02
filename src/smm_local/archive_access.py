"""Archive-wide cross-process leases and durable file-switch recovery.

No application/provider dependency: shared by Local and the independent Hub.
"""
from contextlib import contextmanager
from contextvars import ContextVar
import hashlib
import json
import os
from pathlib import Path
import shutil
import sqlite3
import sys
import time

from .archive_protocol import atomic_json,control_lock

_owner = ContextVar('smm_archive_maintenance_owner', default=None)
ACTIVE_PHASES = {'preparing', 'copying', 'converting', 'validating', 'switching', 'committed', 'verifying'}


class ArchiveBusy(ValueError):
    code = 'archive_busy'

    def __init__(self):
        super().__init__('档案正在存储维护 (archive_busy)，请稍后重试；可查看飞书存储任务状态')


class Lease:
    def __init__(self, path, *, exclusive=False):
        self.path = Path(path)
        self.stream = None
        self.path.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(self.path, os.O_CREAT | os.O_RDWR, 0o600)
        stream = os.fdopen(fd, 'r+b', buffering=0)
        try:
            if os.name == 'nt':
                import msvcrt
                if os.fstat(stream.fileno()).st_size == 0:
                    stream.write(b'0')
                stream.seek(0)
                msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK if exclusive else msvcrt.LK_NBRLCK, 1)
            else:
                import fcntl
                fcntl.flock(stream.fileno(), (fcntl.LOCK_EX if exclusive else fcntl.LOCK_SH) | fcntl.LOCK_NB)
            self.stream = stream
        except (OSError, BlockingIOError):
            stream.close()
            raise ArchiveBusy() from None

    def close(self):
        if self.stream is not None:
            stream, self.stream = self.stream, None
            try:
                if os.name == 'nt':
                    import msvcrt
                    stream.seek(0)
                    msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)
            finally:
                stream.close()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()


def maintenance_root(path):
    path = Path(path).resolve()
    return path.with_name(path.name+'.maintenance')


def state_for(path):
    state = maintenance_root(path)/'state.json'
    return json.loads(state.read_text(encoding='utf-8')) if state.exists() else None


def task_states(path):
    root=maintenance_root(path)
    legacy=root/'tasks.json'
    tasks=json.loads(legacy.read_text(encoding='utf-8')).get('tasks',{}) if legacy.exists() else {}
    directory=root/'tasks'
    if directory.exists():
        for record in sorted(directory.glob('st_*.json')):
            value=json.loads(record.read_text(encoding='utf-8'))
            if record.stem!=value.get('id'):
                raise ValueError('存储任务历史身份不一致')
            tasks[value['id']]=value
    current=state_for(path)
    if current:
        tasks[current['id']]=current
    return tasks


def save_state(path,state):
    """The phase decision is authoritative even if its history write tears.

    Preserve the previous task before replacing the current checkpoint. Each
    task owns a bounded record; a crash cannot lose an accepted token identity
    merely because an optional history/index write did not complete.
    """
    root=maintenance_root(path)
    previous=state_for(path)
    if previous and previous['id']!=state['id']:
        atomic_json(root/'tasks'/(previous['id']+'.json'),previous)
    atomic_json(root/'state.json',state)
    atomic_json(root/'tasks'/(state['id']+'.json'),state)


def sync_directory(path):
    if os.name!='nt':
        fd=os.open(path,os.O_RDONLY)
        try:os.fsync(fd)
        finally:os.close(fd)


def file_bytes(path):
    return path.stat().st_size if path.is_file() else 0


def space_for(db):
    path = db.db_path.resolve()
    files = {kind: file_bytes(Path(str(path)+suffix)) for kind, suffix in [('db',''),('wal','-wal'),('shm','-shm')]}
    root = maintenance_root(path)
    pending = sum(p.stat().st_size for p in root.rglob('*') if p.is_file()) if root.exists() else 0
    with db.connect() as con:
        logical = con.execute('PRAGMA page_count').fetchone()[0]*con.execute('PRAGMA page_size').fetchone()[0]
        free_pages = con.execute('PRAGMA freelist_count').fetchone()[0]*con.execute('PRAGMA page_size').fetchone()[0]
    length = max(logical, sum(files.values()))
    return {'files': files, 'archive_bytes': sum(files.values()), 'maintenance_bytes': pending,
            'managed_total_bytes': sum(files.values())+pending, 'committed_page_bytes': logical,
            'free_page_bytes': free_pages, 'budget_basis_bytes': length,
            'required_free_bytes': 3*length+256*1024*1024,
            'available_free_bytes': shutil.disk_usage(path.parent).free}



def complete_state(path,state,status):
    with control_lock(maintenance_root(path)/"control.lock"):
        current=state_for(path) or {}
        state["cancel_requested"]=bool(current.get("cancel_requested",state.get("cancel_requested",False)))
        if current.get('stop_disposition'):state['stop_disposition']=current['stop_disposition']
        return _complete_state(path,state,status)


def _complete_state(path,state,status):
    state.update(status=status,phase='finished',cleanup_pending_bytes=0,cleanup_requested=False)
    state['finished_at']=time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime())
    save_state(path,state)
    # Measure after the result record exists; iterate to a stable byte length.
    if state.get('committed'):
        from .core import Archive
        for _ in range(5):
            measurement=space_for(Archive(path,initialize=False))
            if (state.get('after_space') or {}).get('managed_total_bytes')==measurement['managed_total_bytes']:
                break
            state['after_space']=measurement
            state['net_saved_bytes']=state.get('before_space',{}).get('managed_total_bytes',measurement['managed_total_bytes'])-measurement['managed_total_bytes']
            save_state(path,state)


def _work(path, state):
    task_id = state.get('id', '')
    if not task_id.startswith('st_') or len(task_id) != 35 or any(c not in '0123456789abcdef' for c in task_id[3:]):
        raise ValueError('存储恢复任务身份无效')
    root = maintenance_root(path)
    work = root/task_id
    if root.is_symlink() or work.is_symlink():
        raise ValueError('存储恢复目录不能是符号链接')
    return work


def _check_database(path,check=lambda:None):
    from .archive_codec import Reader
    # Immutable prevents this check creating a new WAL or changing file bytes.
    con = sqlite3.connect(path.as_uri()+'?mode=ro&immutable=1', uri=True)
    try:
        con.row_factory = Reader(con).row
        if con.execute('PRAGMA integrity_check').fetchone()[0] != 'ok':
            raise ValueError('切换档案完整性校验失败')
        if con.execute('PRAGMA foreign_key_check').fetchone() is not None:
            raise ValueError('切换档案关联校验失败')
        for table, field in [('messages', 'text'), ('conversations', 'search_text')]:
            for row in con.execute(f'SELECT {field} FROM {table}'):
                check()
                if not isinstance(row[0], str):
                    raise ValueError('切换档案正文不可读')
    finally:
        con.close()


def recover_switch(path):
    """Only the durable commit bit decides, never cleanup/mtime observations."""
    path=Path(path).resolve();state=state_for(path)
    if not state or state.get('phase') not in ACTIVE_PHASES|{'cleanup_pending','pending'}:
        return
    work=_work(path,state);old=work/'original.sqlite3'
    committed=state.get('committed') is True
    if committed:
        if not path.is_file():
            raise ValueError('已提交档案缺失，已保留恢复材料')
        _check_database(path)
        status='succeeded'
    else:
        if old.exists():
            for suffix in ('-wal','-shm'):
                Path(str(path)+suffix).unlink(missing_ok=True)
            os.replace(old,path);sync_directory(path.parent)
        if not path.is_file():
            raise ValueError('原档案缺失，不能猜测采用未提交候选')
        status=state.get('completion_status','failed')
        state.setdefault('error',{'code':'interrupted','message':'维护在提交前中断，已恢复原档案；需重新预览后再执行'})
        if state['error'] is None:
            state['error']={'code':'interrupted','message':'维护在提交前中断，已恢复原档案；需重新预览后再执行'}
    try:
        if work.exists():shutil.rmtree(work)
    except OSError as exc:
        state.update(status='cleanup_pending',phase='cleanup_pending',completion_status=status,cleanup_requested=False,
                     cleanup_error=str(exc),cleanup_pending_bytes=sum(p.stat().st_size for p in work.rglob('*') if p.is_file()))
        save_state(path,state)
        return
    state.pop('cleanup_error',None)
    complete_state(path,state,status)


def acquire(path):
    path = Path(path).resolve()
    if _owner.get() == str(path):
        return None
    lease = Lease(str(path)+'.access.lock')
    state = state_for(path)
    if state and state.get('phase') in ACTIVE_PHASES:
        lease.close()
        with exclusive(path):
            recover_switch(path)
        lease = Lease(str(path)+'.access.lock')
    return lease


@contextmanager
def exclusive(path):
    path = Path(path).resolve()
    if _owner.get()==str(path):
        yield
        return
    deadline = time.monotonic()+2
    while True:
        try:
            lease = Lease(str(path)+'.access.lock', exclusive=True)
            break
        except ArchiveBusy:
            if time.monotonic()>=deadline:
                raise
            time.sleep(.02)
    with lease:
        token = _owner.set(str(path))
        try:
            yield
        finally:
            _owner.reset(token)


def reject_unleased_handles(path):
    """Refuse old clients which do not participate in the new lease protocol."""
    import psutil
    path = str(Path(path).resolve())
    paths = {path, path+'-wal', path+'-shm'}
    if sys.platform == 'darwin':
        # Inspect references to THIS path instead of enumerating unrelated
        # protected user agents (which correctly deny per-process inspection).
        import ctypes
        lib = ctypes.CDLL('/usr/lib/libproc.dylib',use_errno=True)
        find = lib.proc_listpidspath
        find.argtypes = [ctypes.c_uint32,ctypes.c_uint32,ctypes.c_char_p,ctypes.c_uint32,ctypes.c_void_p,ctypes.c_int]
        find.restype = ctypes.c_int
        for target in paths:
            if not Path(target).exists():
                continue
            size = find(1,0,os.fsencode(target),0,None,0)
            if size<0:
                raise ValueError('无法核验档案的旧进程文件引用，未开始切换')
            buffer = (ctypes.c_int*(size//ctypes.sizeof(ctypes.c_int)+128))()
            count = find(1,0,os.fsencode(target),0,buffer,ctypes.sizeof(buffer))
            if count<0 or count>=ctypes.sizeof(buffer):
                raise ValueError('档案文件引用核验失败或结果超限')
            if count:
                raise ArchiveBusy()
        return
    me = psutil.Process()
    username = me.username()
    for process in psutil.process_iter(['pid', 'username']):
        try:
            if process.info['username'] != username:
                continue
            if any(str(Path(f.path).resolve()) in paths for f in process.open_files()):
                raise ArchiveBusy()
        except (psutil.NoSuchProcess, psutil.ZombieProcess):
            continue
        except psutil.AccessDenied:
            raise ValueError('无法确认同账户旧进程是否仍占用档案，请关闭其他SMM进程后重试') from None


def background(target, stop):
    """Resume idle pollers after maintenance; an empty busy archive is never inferred."""
    while not stop.is_set():
        try:
            return target()
        except ArchiveBusy:
            stop.wait(.2)
