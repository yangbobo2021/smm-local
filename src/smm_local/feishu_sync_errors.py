"""Bounded private diagnostics and a separate, allowlisted public export."""
import json
import os
import time
from uuid import uuid4

from .feishu_cli import FeishuError, VERSION

SCHEMA = """
CREATE TABLE IF NOT EXISTS feishu_sync_errors(
 id TEXT PRIMARY KEY, account TEXT, source TEXT, task TEXT, phase TEXT NOT NULL,
 happened REAL NOT NULL, resolved INTEGER NOT NULL DEFAULT 0, payload TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS feishu_sync_errors_source ON feishu_sync_errors(account,source,happened);
CREATE TABLE IF NOT EXISTS feishu_sync_retry(
 source TEXT PRIMARY KEY, attempts INTEGER NOT NULL DEFAULT 0,
 due REAL, waiting INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS feishu_sync_retry_observed(source TEXT PRIMARY KEY,last_retry_at REAL NOT NULL);
CREATE TABLE IF NOT EXISTS feishu_sync_request(
 source TEXT NOT NULL, request_key TEXT NOT NULL, failures INTEGER NOT NULL,
 due REAL NOT NULL, PRIMARY KEY(source,request_key));
"""


def initialize(con):
    con.executescript(SCHEMA)


def private_file(path, data):
    descriptor = _windows_private_file(path) if os.name=='nt' else os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(descriptor, 'wb') as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
    except BaseException:
        try:
            os.unlink(path)
        except OSError:
            pass
        raise


def _windows_private_file(path):
    """Owner-only DACL at creation, before any private bytes are written."""
    import ctypes as c
    from ctypes import wintypes as w
    import msvcrt
    from .document_processing import execution_identity
    class Security(c.Structure):_fields_=[('length',w.DWORD),('descriptor',c.c_void_p),('inherit',w.BOOL)]
    kernel=c.WinDLL('kernel32',use_last_error=True);advapi=c.WinDLL('advapi32',use_last_error=True)
    advapi.ConvertStringSecurityDescriptorToSecurityDescriptorW.argtypes=[w.LPCWSTR,w.DWORD,c.POINTER(c.c_void_p),c.c_void_p]
    advapi.ConvertStringSecurityDescriptorToSecurityDescriptorW.restype=w.BOOL
    kernel.CreateFileW.argtypes=[w.LPCWSTR,w.DWORD,w.DWORD,c.POINTER(Security),w.DWORD,w.DWORD,w.HANDLE];kernel.CreateFileW.restype=w.HANDLE
    kernel.CloseHandle.argtypes=[w.HANDLE];kernel.LocalFree.argtypes=[c.c_void_p]
    sd=c.c_void_p()
    if not advapi.ConvertStringSecurityDescriptorToSecurityDescriptorW('D:P(A;;FA;;;'+execution_identity()['sid']+')',1,c.byref(sd),None):raise c.WinError(c.get_last_error())
    try:
        attributes=Security(c.sizeof(Security),sd,False)
        handle=kernel.CreateFileW(os.path.abspath(path),0x40000000,0,c.byref(attributes),1,0x80,None)
        if handle==c.c_void_p(-1).value:
            code=c.get_last_error()
            if code in {80,183}:raise FileExistsError('拒绝覆盖已有输出文件')
            raise c.WinError(code)
        try:return msvcrt.open_osfhandle(handle,os.O_WRONLY|os.O_BINARY)
        except BaseException:kernel.CloseHandle(handle);raise
    finally:kernel.LocalFree(sd)


def record(manager, error, *, task=None, source=None, phase='unknown', con=None):
    protect_archive(manager)
    result = error.result()
    # Source/task identities are private local joins, never copied into the export.
    fields = ('code','exit_code','signal','http_status','platform_code','remote_type','remote_subtype','retry_after','stdout_bytes','stderr_bytes','stdout_sha256','stderr_sha256','retryable','request_attempts','last_retry_at')
    safe = {k:result[k] for k in fields if k in result}
    safe.update(cli_version=VERSION, committed_position_preserved=True, suggestion=suggestion(error.code))
    cfg = manager.config(con)
    now, eid = time.time(), uuid4().hex
    from contextlib import nullcontext
    with (nullcontext(con) if con is not None else manager.db.connect()) as con:
        con.execute('INSERT INTO feishu_sync_errors VALUES(?,?,?,?,?,?,0,?)', (eid, (cfg or {}).get('account_key'), source, task, phase, now, json.dumps(safe,ensure_ascii=False,separators=(',',':'))))
        con.execute('DELETE FROM feishu_sync_errors WHERE happened<?', (now-7*86400,))
        con.execute('DELETE FROM feishu_sync_errors WHERE id IN (SELECT id FROM feishu_sync_errors ORDER BY happened DESC LIMIT -1 OFFSET 1000)')
        size = con.execute('SELECT COALESCE(SUM(length(CAST(payload AS BLOB))),0) FROM feishu_sync_errors').fetchone()[0]
        while size > 50*1024*1024:
            old = con.execute('SELECT id,length(CAST(payload AS BLOB)) FROM feishu_sync_errors ORDER BY happened LIMIT 1').fetchone()
            con.execute('DELETE FROM feishu_sync_errors WHERE id=?', (old[0],));size-=old[1]
    return eid


def suggestion(code):
    return {'authorization':'在原profile补充/修复授权，再明确继续','permission':'检查所选会话或应用读取权限','identity':'核对原绑定账号，不自动改绑','dependency':'核对官方CLI版本、路径和配置','space':'释放档案卷空间后明确继续','network':'检查网络后重试失败项','rate_limit':'按退避计划等待，或检查应用限额','pagination':'查看分页缺口，不能冒称已完整更新','protocol':'检查官方CLI协议与版本，保留已提交内容'}.get(code,'查看错误阶段与退出情况后明确重试')


def listing(manager, source_id=None, task_id=None, unresolved=False, limit=20):
    if type(limit) is not int or not 1 <= limit <= 100:
        raise FeishuError('input', 'limit必须是1至100整数')
    cfg = manager.config()
    clauses, values = ['account IS ?'], [(cfg or {}).get('account_key')]
    for key,value in [('source',source_id),('task',task_id)]:
        if value is not None:clauses.append(key+'=?');values.append(value)
    if unresolved:clauses.append('resolved=0')
    with manager.db.connect() as con:
        rows = con.execute('SELECT * FROM feishu_sync_errors WHERE '+' AND '.join(clauses)+' ORDER BY happened DESC LIMIT ?', [*values,limit]).fetchall()
    return [{**{k:r[k] for k in ('id','account','source','task','phase','happened','resolved')}, 'error_id':r['id'], **json.loads(r['payload'])} for r in rows]


def show(manager, error_id):
    cfg = manager.config()
    with manager.db.connect() as con:
        row = con.execute('SELECT * FROM feishu_sync_errors WHERE id=? AND account IS ?', (error_id,(cfg or {}).get('account_key'))).fetchone()
    if not row:
        raise FeishuError('input','未知当前账号错误ID，请查看errors list')
    return {**dict(row), 'error_id':row['id'], **json.loads(row['payload'])}


def export(manager):
    # A new alias mapping on each export cannot identify a private source across exports.
    aliases, exported = {}, []
    cfg = manager.config()
    with manager.db.connect() as con:
        rows = con.execute('SELECT source,phase,payload FROM feishu_sync_errors WHERE account IS ? ORDER BY happened DESC LIMIT 1000', ((cfg or {}).get('account_key'),)).fetchall()
    fields = ('code','exit_code','signal','http_status','platform_code','remote_type','remote_subtype','cli_version')
    for row in rows:
        aliases.setdefault(row['source'],uuid4().hex[:12])
        p = json.loads(row['payload'])
        exported.append(dict({k:p[k] for k in fields if k in p}, source_alias=aliases[row['source']], phase=row['phase']))
    import platform
    return {'format':'smm-feishu-diagnostics-v1','platform':platform.system(),'fields':[*fields,'source_alias','phase'],'errors':exported}


def protect_archive(manager):
    """Diagnostics share the archive; tighten its files before adding private joins."""
    paths=[manager.db.db_path.resolve()]
    paths.extend(type(paths[0])(str(paths[0])+suffix) for suffix in ('-wal','-shm'))
    for path in paths:
        if not path.exists():continue
        if os.name!='nt':os.chmod(path,0o600)
        else:_windows_protect(path)


def _windows_protect(path):
    import ctypes as c
    from ctypes import wintypes as w
    from .document_processing import execution_identity
    a=c.WinDLL('advapi32',use_last_error=True);k=c.WinDLL('kernel32',use_last_error=True)
    a.ConvertStringSecurityDescriptorToSecurityDescriptorW.argtypes=[w.LPCWSTR,w.DWORD,c.POINTER(c.c_void_p),c.c_void_p];a.ConvertStringSecurityDescriptorToSecurityDescriptorW.restype=w.BOOL
    a.GetSecurityDescriptorDacl.argtypes=[c.c_void_p,c.POINTER(w.BOOL),c.POINTER(c.c_void_p),c.POINTER(w.BOOL)];a.GetSecurityDescriptorDacl.restype=w.BOOL
    a.SetNamedSecurityInfoW.argtypes=[w.LPWSTR,w.DWORD,w.DWORD,c.c_void_p,c.c_void_p,c.c_void_p,c.c_void_p];a.SetNamedSecurityInfoW.restype=w.DWORD
    k.LocalFree.argtypes=[c.c_void_p];sd=c.c_void_p()
    if not a.ConvertStringSecurityDescriptorToSecurityDescriptorW('D:P(A;;FA;;;'+execution_identity()['sid']+')',1,c.byref(sd),None):raise c.WinError(c.get_last_error())
    try:
        present=w.BOOL();default=w.BOOL();dacl=c.c_void_p()
        if not a.GetSecurityDescriptorDacl(sd,c.byref(present),c.byref(dacl),c.byref(default)) or not present or not dacl:raise OSError('Cannot establish private diagnostic permissions')
        error=a.SetNamedSecurityInfoW(str(path),1,0x80000004,None,None,dacl,None)
        if error:raise c.WinError(error)
    finally:k.LocalFree(sd)
