"""Target-handle checks must not require access to unrelated protected processes."""
from feishu_storage_actors import python_argv
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

from smm_local.feishu_storage import Storage,fingerprint
from smm_local.feishu_storage_jobs import StorageJobs
from feishu_storage_process import prepare,environment,export_evidence
from test_feishu_storage_faults import check_original


@pytest.mark.skipif(sys.platform!='linux',reason='Linux native non-dumpable process boundary')
def test_unrelated_nondumpable_process_does_not_block_owned_archive(tmp_path):
    db,source,ordinary,coord=prepare(tmp_path)
    # This process has never received/opened the archive path. The kernel hides
    # its fd inventory even from another same-uid process; that is not evidence
    # of an incompatible archive client.
    code='import ctypes,sys,os,json;lib=ctypes.CDLL(None,use_errno=True);assert lib.prctl(4,0,0,0,0)==0;print(json.dumps({"ready":True,"pid":os.getpid(),"uid":os.getuid()}),flush=True);sys.stdin.readline()'
    child=subprocess.Popen(python_argv('-c',code),env=environment(),stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,cwd=coord)
    try:
        actor=json.loads(child.stdout.readline());assert actor['uid']==os.getuid() and actor['pid']==child.pid
        # Independent positive control: it really is noninspectable, rather
        # than a silently ignored fixture setup failure.
        with pytest.raises(PermissionError):os.listdir('/proc/'+str(child.pid)+'/fd')
        before=fingerprint(db);jobs=StorageJobs(db)
        task=jobs.start(Storage(db).preview()['preview_token']);jobs.run_pending(once=True)
        result=jobs.storage.task(task['id'])
        (coord/'unrelated-process.json').write_text(json.dumps({'actor':actor,'task':result}),encoding='utf-8')
        assert result['status']=='succeeded',result
        assert fingerprint(db)==before;check_original(db,source)
        assert any(p['id']==ordinary['id'] and p['name']=='普通项目' for p in db.projects())
    finally:
        child.communicate(b'close\n',timeout=10)
        export_evidence(coord,'unrelated-nondumpable-process')


def test_shared_readers_coexist_and_exclude_maintenance(tmp_path):
    db,source,ordinary,coord=prepare(tmp_path)
    code='import json,sys;from smm_local.core import Archive;d=Archive(sys.argv[1],initialize=False);c=d.connect();assert c.execute("SELECT COUNT(*) FROM messages").fetchone()[0]==2;print(json.dumps({"ready":True}),flush=True);sys.stdin.readline();c.close()'
    first=db.connect();first.execute('SELECT COUNT(*) FROM messages').fetchone()
    child=subprocess.Popen(python_argv('-c',code,str(db.db_path)),env=environment(),stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,cwd=coord)
    try:
        assert json.loads(child.stdout.readline())=={'ready':True}
        with db.connect() as third:assert third.execute('SELECT COUNT(*) FROM messages').fetchone()[0]==2
        jobs=StorageJobs(db);task=jobs.start(Storage(db).preview()['preview_token']);jobs.run_pending(once=True)
        blocked=jobs.storage.task(task['id'])
        assert blocked['status']=='failed' and blocked['committed'] is False and blocked['error']['code']=='archive_busy'
        check_original(db,source)
    finally:
        first.close();out,err=child.communicate(b'close\n',timeout=10)
        assert child.returncode==0,err
    jobs=StorageJobs(db);task=jobs.start(Storage(db).preview()['preview_token']);jobs.run_pending(once=True)
    result=jobs.storage.task(task['id']);assert result['status']=='succeeded',result
    check_original(db,source)
    (coord/'shared-readers.json').write_text(json.dumps({'blocked':blocked,'after_close':result}),encoding='utf-8')
    export_evidence(coord,'shared-readers')
