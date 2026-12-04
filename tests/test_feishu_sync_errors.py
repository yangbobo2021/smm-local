"""Raw failures remain diagnosable without persisting secret CLI output."""
import json
import subprocess
import sys

import pytest

from smm_local.core import Archive
from smm_local.feishu import Feishu
from smm_local.feishu_cli import FeishuCLI,FeishuError
from smm_local.feishu_sync_errors import record,listing,export,private_file


@pytest.mark.parametrize('raw,code,expected',[
    (b'{"error":{"code":90210,"message":"SECRET-SENTINEL","type":"api","subtype":"rate_limit","http_status":429,"retry_after":2}}',17,{'exit_code':17,'platform_code':'90210','http_status':429,'remote_type':'api','remote_subtype':'rate_limit'}),
    (b'SECRET-SENTINEL non-json',23,{'exit_code':23}),
    (b'\xffSECRET-SENTINEL',4,{'exit_code':4}),
    (b'',-15,{'exit_code':-15,'signal':15}),
])
def test_cli_failure_metadata_and_public_export_are_allowlisted(tmp_path,raw,code,expected):
    def runner(command,**kwargs):return subprocess.CompletedProcess(command,code,b'',raw)
    cli=FeishuCLI({'cli':sys.executable,'config_dir':str(tmp_path)},runner=runner)
    with pytest.raises(FeishuError) as captured:cli._run(['api','GET','/synthetic'])
    error=captured.value
    assert all(error.result()[k]==v for k,v in expected.items())
    assert error.result()['stderr_bytes']==len(raw)
    assert 'SECRET-SENTINEL' not in json.dumps(error.result())
    manager=Feishu(Archive(tmp_path/'archive.sqlite3'))
    eid=record(manager,error,phase='chat',source='PRIVATE-SOURCE-SENTINEL')
    rows=listing(manager)
    assert rows[0]['error_id']==eid and all(rows[0][k]==v for k,v in expected.items())
    one=export(manager);two=export(manager)
    assert one['errors'][0]['source_alias']!=two['errors'][0]['source_alias']
    data=json.dumps(one)
    assert 'SECRET-SENTINEL' not in data and 'PRIVATE-SOURCE-SENTINEL' not in data and str(tmp_path) not in data
    out=tmp_path/'diagnostic.json';private_file(out,data.encode())
    with pytest.raises(FileExistsError):private_file(out,b'overwrite')
    assert out.read_bytes()==data.encode()


def test_successful_process_with_malformed_payload_keeps_original_execution(tmp_path):
    from feishu_fixture import Rig
    rig=Rig(Archive(tmp_path/'archive.sqlite3'),tmp_path/'profile');rig.configure()
    original=rig.runner
    raw=b'SYNTHETIC-NON-JSON-PRIVATE'
    def runner(command,**kwargs):
        if '/synthetic-malformed' in command:return subprocess.CompletedProcess(command,0,raw,b'')
        return original(command,**kwargs)
    cli=FeishuCLI(rig.manager.config(),runner=runner)
    with pytest.raises(FeishuError) as captured:cli.call(['api','GET','/synthetic-malformed'])
    result=captured.value.result()
    assert result['code']=='protocol' and result['exit_code']==0
    assert result['stdout_bytes']==len(raw) and result['stdout_sha256']==__import__('hashlib').sha256(raw).hexdigest()
    assert raw.decode() not in json.dumps(result)


def test_diagnostic_archive_files_are_owner_private(tmp_path):
    import os
    from pathlib import Path
    manager=Feishu(Archive(tmp_path/'archive.sqlite3'))
    record(manager,FeishuError('protocol','synthetic safe message'),phase='chat')
    paths=[manager.db.db_path,*[Path(str(manager.db.db_path)+suffix) for suffix in ('-wal','-shm')]]
    for path in paths:
        if not path.exists():continue
        if os.name!='nt':assert path.stat().st_mode&0o777==0o600
        else:
            # Read the actual protected DACL independently of the writer API.
            import ctypes as c
            from ctypes import wintypes as w
            from smm_local.document_processing import execution_identity
            a=c.WinDLL('advapi32',use_last_error=True);k=c.WinDLL('kernel32',use_last_error=True)
            class ACL(c.Structure):_fields_=[('revision',c.c_ubyte),('reserved',c.c_ubyte),('size',w.WORD),('count',w.WORD),('reserved2',w.WORD)]
            a.GetNamedSecurityInfoW.argtypes=[w.LPCWSTR,w.DWORD,w.DWORD,c.c_void_p,c.c_void_p,c.POINTER(c.c_void_p),c.c_void_p,c.POINTER(c.c_void_p)];a.GetNamedSecurityInfoW.restype=w.DWORD
            a.GetAce.argtypes=[c.c_void_p,w.DWORD,c.POINTER(c.c_void_p)];a.GetAce.restype=w.BOOL
            a.ConvertSidToStringSidW.argtypes=[c.c_void_p,c.POINTER(w.LPWSTR)];a.ConvertSidToStringSidW.restype=w.BOOL
            a.GetSecurityDescriptorControl.argtypes=[c.c_void_p,c.POINTER(w.WORD),c.POINTER(w.DWORD)];a.GetSecurityDescriptorControl.restype=w.BOOL
            k.LocalFree.argtypes=[c.c_void_p];sd=c.c_void_p();dacl=c.c_void_p()
            assert a.GetNamedSecurityInfoW(str(path),1,4,None,None,c.byref(dacl),None,c.byref(sd))==0
            try:
                control=w.WORD();revision=w.DWORD();assert a.GetSecurityDescriptorControl(sd,c.byref(control),c.byref(revision))
                assert control.value&0x1000 and c.cast(dacl,c.POINTER(ACL)).contents.count==1
                ace=c.c_void_p();assert a.GetAce(dacl,0,c.byref(ace));assert c.string_at(ace,1)==b'\0'
                sid=w.LPWSTR();assert a.ConvertSidToStringSidW(ace.value+8,c.byref(sid))
                try:assert sid.value==execution_identity()['sid']
                finally:k.LocalFree(c.cast(sid,c.c_void_p))
            finally:k.LocalFree(sd)
