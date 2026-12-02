"""Instrument an actual service's existing job instance, never its decisions."""
import json
from pathlib import Path
import subprocess
import sys
import time

from smm_local.service import running_service,_request,stop_on_demand
from feishu_storage_process import environment
from feishu_storage_actors import OwnedPython,python_argv

SERVICE=r'''
import os,json,sys,time,getpass
from pathlib import Path
from smm_local.core import Archive
from smm_local import api
from smm_local.feishu_storage_jobs import StorageJobs
from smm_local.service import serve
from smm_local.archive_protocol import atomic_json
coord=Path(sys.argv[2])
class Observed(StorageJobs):
 def _phase(self,task,stage):
  super()._phase(task,stage)
  if stage=='converting':
   atomic_json(coord/'barrier.json',{'phase':stage,'pid':os.getpid(),'task_id':task['id'],'user':getpass.getuser()})
   deadline=time.monotonic()+40
   while not (coord/'release').exists():
    if time.monotonic()>=deadline:raise RuntimeError('test service barrier expired')
    time.sleep(.02)
api.StorageJobs=Observed
serve(Archive(sys.argv[1]),'127.0.0.1',0,on_demand=True,sync_on_start=False)
'''


def launch_service(db,coord):
    db.set_settings(sync_paused=True)
    out=(coord/'server.stdout').open('wb');err=(coord/'server.stderr').open('wb')
    child=OwnedPython(subprocess.Popen(python_argv('-c',SERVICE,str(db.db_path),str(coord)),
        cwd=coord,env=environment(),stdout=out,stderr=err),coord)
    out.close();err.close()
    try:
        deadline=time.monotonic()+15
        while child.poll() is None and time.monotonic()<deadline:
            endpoint=running_service(db)
            if endpoint:
                child.enroll()
                return child,endpoint
            time.sleep(.03)
        raise AssertionError((coord/'server.stderr').read_text(encoding='utf-8'))
    except BaseException:
        child.kill()
        child.wait(timeout=10)
        raise


def wait_barrier(child,coord,task_id):
    deadline=time.monotonic()+15
    while child.poll() is None and time.monotonic()<deadline:
        path=coord/'barrier.json'
        if path.exists():
            value=json.loads(path.read_text(encoding='utf-8'))
            assert value['pid']==child.pid and value['task_id']==task_id and value['phase']=='converting'
            return value
        time.sleep(.02)
    raise AssertionError('actual service never reached converting barrier')


def close_service(db,child,coord,task_id=None):
    try:
        endpoint=running_service(db)
        if endpoint and task_id:
            _request(endpoint,'/api/feishu/stop',method='POST',data={'task_id':task_id})
        (coord/'release').write_text('release',encoding='utf-8')
        stop_on_demand(db)
        child.wait(timeout=20)
    finally:
        if child.poll() is None:child.kill();child.wait(timeout=5)
