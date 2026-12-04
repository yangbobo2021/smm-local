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

from .archive_protocol import atomic_json,control_lock,read_control_json

_owner = ContextVar('smm_archive_maintenance_owner', default=None)
ACTIVE_PHASES = {'preparing', 'copying', 'converting', 'validating', 'switching', 'committed', 'verifying'}


class ArchiveBusy(ValueError):
    code = 'archive_busy'

    def __init__(self,reason=None):
        super().__init__((reason+'；' if reason else '')+'档案正在存储维护 (archive_busy)，请稍后重试；可查看飞书存储任务状态')



def _windows_byte_lock(stream,exclusive):
    # CRT _LK_NBRLCK is exclusive too. Use the actual Win32 shared lock.
    import ctypes
    from ctypes import wintypes
    import msvcrt
    class Overlapped(ctypes.Structure):
        _fields_=[('Internal',ctypes.c_size_t),('InternalHigh',ctypes.c_size_t),
                  ('Offset',wintypes.DWORD),('OffsetHigh',wintypes.DWORD),('hEvent',wintypes.HANDLE)]
    kernel=ctypes.WinDLL('kernel32',use_last_error=True)
    overlap=Overlapped();handle=msvcrt.get_osfhandle(stream.fileno())
    if exclusive is None:
        call=kernel.UnlockFileEx
        call.argtypes=[wintypes.HANDLE,wintypes.DWORD,wintypes.DWORD,wintypes.DWORD,ctypes.POINTER(Overlapped)]
        call.restype=wintypes.BOOL
        okay=call(handle,0,1,0,ctypes.byref(overlap))
    else:
        call=kernel.LockFileEx
        call.argtypes=[wintypes.HANDLE,wintypes.DWORD,wintypes.DWORD,wintypes.DWORD,wintypes.DWORD,ctypes.POINTER(Overlapped)]
        call.restype=wintypes.BOOL
        okay=call(handle,1|(2 if exclusive else 0),0,1,0,ctypes.byref(overlap))
    if not okay:
        error=ctypes.get_last_error();raise OSError(error,ctypes.FormatError(error))


class Lease:
    def __init__(self, path, *, exclusive=False):
        self.path = Path(path)
        self.stream = None
        self.path.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(self.path, os.O_CREAT | os.O_RDWR, 0o600)
        stream = os.fdopen(fd, 'r+b', buffering=0)
        try:
            if os.name == 'nt':
                _windows_byte_lock(stream,exclusive)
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
                    _windows_byte_lock(stream,None)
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
    return read_control_json(state) if state.exists() else None


def task_states(path):
    root=maintenance_root(path)
    legacy=root/'tasks.json'
    tasks=read_control_json(legacy).get('tasks',{}) if legacy.exists() else {}
    directory=root/'tasks'
    if directory.exists():
        for record in sorted(directory.glob('st_*.json')):
            value=read_control_json(record)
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
        atomic_json(root/'tasks'/(previous['id']+'.json'),previous,retry_sharing=True)
    atomic_json(root/'state.json',state,retry_sharing=True)
    atomic_json(root/'tasks'/(state['id']+'.json'),state,retry_sharing=True)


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
                raise ArchiveBusy('其他档案访问尚未结束，未取得维护排他权') from None
            time.sleep(.02)
    with lease:
        token = _owner.set(str(path))
        try:
            yield
        finally:
            _owner.reset(token)


_LINUX_HANDLE_PROBE = r'''
import errno,fcntl,json,os,signal,sys
fds=[];broken=False

def requested(*_):
    global broken
    broken=True

signal.signal(signal.SIGIO,requested)
result={'status':'clear'}
try:
    for path in sys.argv[1:]:
        try:fd=os.open(path,os.O_RDWR|os.O_NOFOLLOW)
        except FileNotFoundError:continue
        fds.append(fd)
        try:fcntl.fcntl(fd,fcntl.F_SETLEASE,fcntl.F_WRLCK)
        except OSError as error:
            result={'status':'busy' if error.errno ==errno.EAGAIN else 'unavailable','errno':error.errno,'target':os.path.basename(path)}
            break
    if broken:result={'status':'busy'}
except (OSError,AttributeError) as error:
    result={'status':'unavailable','errno':getattr(error,'errno',None)}
finally:
    for fd in fds:
        try:fcntl.fcntl(fd,fcntl.F_SETLEASE,fcntl.F_UNLCK)
        except OSError:pass
        os.close(fd)
if broken:result={'status':'busy'}
print(json.dumps(result))
'''


def reject_unleased_handles(path):
    """Probe only the target files, without inspecting unrelated processes."""
    path=Path(path).resolve()
    paths=[str(path),str(path)+'-wal',str(path)+'-shm']
    deadline=time.monotonic()+1
    details=''
    while True:
        if sys.platform=='linux':
            import subprocess
            try:
                result=subprocess.run([sys.executable,'-I','-c',_LINUX_HANDLE_PROBE,*paths],
                    capture_output=True,timeout=5)
                if result.returncode:raise ValueError('目标档案内核文件租约核验失败')
                observed=json.loads(result.stdout)
            except (OSError,subprocess.TimeoutExpired,json.JSONDecodeError) as exc:
                raise ValueError('目标档案内核文件租约核验不可用，未开始切换') from exc
            if observed.get('status')=='clear':return
            details=observed.get('target','')
            if observed.get('status')!='busy':
                raise ValueError('目标文件系统不支持安全核验档案句柄，或当前身份无权限；未开始切换')
        elif os.name=='nt':
            import ctypes
            from ctypes import wintypes
            kernel=ctypes.WinDLL('kernel32',use_last_error=True)
            kernel.CreateFileW.argtypes=[wintypes.LPCWSTR,wintypes.DWORD,wintypes.DWORD,ctypes.c_void_p,wintypes.DWORD,wintypes.DWORD,wintypes.HANDLE]
            kernel.CreateFileW.restype=wintypes.HANDLE
            kernel.CloseHandle.argtypes=[wintypes.HANDLE]
            handles=[];busy=False
            try:
                for target in paths:
                    handle=kernel.CreateFileW(target,0x80000000|0x40000000,0,None,3,0,None)
                    if handle in (None,ctypes.c_void_p(-1).value):
                        error=ctypes.get_last_error()
                        if error in (2,3):continue
                        if error in (32,33):busy=True;details=Path(target).name;break
                        raise ValueError('无法独占核验目标档案文件（Windows错误'+str(error)+'），未开始切换')
                    handles.append(handle)
            finally:
                for handle in handles:kernel.CloseHandle(handle)
            if not busy:return
        elif sys.platform=='darwin':
            import ctypes
            lib=ctypes.CDLL('/usr/lib/libproc.dylib',use_errno=True)
            find=lib.proc_listpidspath
            find.argtypes=[ctypes.c_uint32,ctypes.c_uint32,ctypes.c_char_p,ctypes.c_uint32,ctypes.c_void_p,ctypes.c_int]
            find.restype=ctypes.c_int
            busy=False
            for target in paths:
                if not Path(target).exists():continue
                size=find(1,0,os.fsencode(target),0,None,0)
                if size<0:raise ValueError('无法核验档案的旧进程文件引用，未开始切换')
                buffer=(ctypes.c_int*(size//ctypes.sizeof(ctypes.c_int)+128))()
                count=find(1,0,os.fsencode(target),0,buffer,ctypes.sizeof(buffer))
                if count<0 or count>=ctypes.sizeof(buffer):raise ValueError('档案文件引用核验失败或结果超限')
                busy |= bool(count)
                if count:details=Path(target).name+'，进程'+','.join(str(pid) for pid in buffer if pid>0)
            if not busy:return
        else:raise ValueError('当前平台不支持档案原生句柄核验，未开始切换')
        if time.monotonic()>=deadline:raise ArchiveBusy('目标档案仍被未释放的文件句柄占用（'+details+'）')
        time.sleep(.02)


def background(target, stop):
    """Resume idle pollers after maintenance; an empty busy archive is never inferred."""
    while not stop.is_set():
        try:
            return target()
        except ArchiveBusy:
            stop.wait(.2)
