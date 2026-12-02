"""Bounded real-process phase barriers; no production fault switches."""
import json
import os
from pathlib import Path
import subprocess
import shutil
import hashlib
import sys
import time

from smm_local import references
from smm_local.feishu import Feishu
from smm_local.feishu_storage import Storage
from test_feishu_storage import legacy_archive
from feishu_storage_actors import OwnedPython,python_argv

WORKER=r'''
import json,sys,time,os,getpass
from pathlib import Path
from smm_local.core import Archive
from smm_local.feishu_storage_jobs import StorageJobs
from smm_local.archive_protocol import atomic_json
path,phase,coord=Path(sys.argv[1]),sys.argv[2],Path(sys.argv[3])
inputs=json.loads((coord/'inputs.json').read_text(encoding='utf-8'))
jobs=StorageJobs(Archive(path));task=jobs.start(inputs['preview_token'])
def pause(stage):
 atomic_json(coord/'barrier.json',{'phase':stage,'pid':os.getpid(),'task_id':task['id'],'user':getpass.getuser()})
 deadline=time.monotonic()+35
 while not (coord/'release').exists():
  if time.monotonic()>=deadline:raise RuntimeError('test phase barrier expired')
  time.sleep(.02)
original_phase=jobs._phase
 def_unused=None
'''.replace('\n def_unused=None','')+r'''
def at_phase(current,stage):
 original_phase(current,stage)
 if stage==phase:pause(stage)
jobs._phase=at_phase
original_replace=os.replace
def replace(source,target):
 result=original_replace(source,target)
 if phase=='rename-old' and Path(source)==path and Path(target).name=='original.sqlite3':pause(phase)
 if phase=='rename-new' and Path(source).name=='candidate.sqlite3' and Path(target)==path:pause(phase)
 return result
os.replace=replace
if phase=='pending':pause(phase)
jobs.run_pending(once=True)
print(json.dumps(jobs.storage.task(task['id'])))
'''

RECOVER=r'''
import sys,json
from pathlib import Path
from smm_local.core import Archive
from smm_local.feishu_storage_jobs import StorageJobs
from smm_local import references
p=Path(sys.argv[1]);inputs=json.loads(Path(sys.argv[3]).read_text(encoding='utf-8'))
db=Archive(p);jobs=StorageJobs(db);jobs.run_pending(once=True)
print(json.dumps({'task':jobs.storage.task(sys.argv[2]),'messages':db.read(inputs['conversation_id'])['messages'],
 'quote':references.read(db,inputs['reference'])['messages'],'projects':db.projects()},ensure_ascii=False))
'''


def prepare(root,mode='lossless'):
    root.mkdir(parents=True,exist_ok=True)
    db,source,ordinary=legacy_archive(root);Feishu(db)
    before=db.read(source['conversation_id'],include_message_ids=True)
    reference=references.issue(db,source['conversation_id'],before['messages'])
    preview=Storage(db).preview(apply_retention=mode=='retention')
    coord=root/'coordinates';coord.mkdir()
    inputs={'preview_token':preview['preview_token'],'reference':reference,'conversation_id':source['conversation_id']}
    (coord/'inputs.json').write_text(json.dumps(inputs),encoding='utf-8')
    return db,source,ordinary,coord


def environment():
    env={key:value for key,value in os.environ.items() if key!='PYTHONPATH'}
    env.update(PYTHONUTF8='1',PYTHONIOENCODING='utf-8')
    return env


def launch(db,phase,coord):
    child=OwnedPython(subprocess.Popen(python_argv('-c',WORKER,str(db.db_path),phase,str(coord)),
        cwd=coord,env=environment(),stdout=subprocess.PIPE,stderr=subprocess.PIPE),coord)
    try:
        deadline=time.monotonic()+25
        while True:
            barrier=coord/'barrier.json'
            if barrier.exists():
                value=json.loads(barrier.read_text(encoding='utf-8'))
                assert value['phase']==phase
                child.enroll(value['pid'])
                assert value['pid']==child.pid
                (coord/'command.json').write_text(json.dumps({'argv':child.args,'cwd':str(coord),'pid':child.pid}),encoding='utf-8')
                return child,value
            if child.poll() is not None:
                out,err=child.communicate();raise AssertionError('worker exited before phase: '+repr((out,err)))
            if time.monotonic()>=deadline:
                child.kill();out,err=child.communicate(timeout=5)
                raise AssertionError('phase deadline exceeded: '+repr((out,err)))
            time.sleep(.02)
    except BaseException:
        if child.poll() is None:child.kill()
        child.communicate(timeout=10)
        raise


def recover(db,task_id,coord):
    result=subprocess.run(python_argv('-c',RECOVER,str(db.db_path),task_id,str(coord/'inputs.json')),
        cwd=coord,env=environment(),capture_output=True,timeout=30)
    (coord/'recovery.stdout').write_bytes(result.stdout);(coord/'recovery.stderr').write_bytes(result.stderr)
    assert result.returncode==0,result.stderr.decode('utf-8','replace')
    return json.loads(result.stdout)


def check_content(result,ordinary,mode='lossless'):
    expected={'legacy-user':'长用户 oldhumananchor '*1500,
              'legacy-app':('旧机器人 oldbotanchor '*1500) if mode=='lossless' else ('旧机器人 oldbotanchor '*1500)[:300]}
    assert {m['feishu']['message_id']:m['text'] for m in result['messages']}==expected
    assert {m['feishu']['message_id']:m['text'] for m in result['quote']}==expected
    assert any(p['id']==ordinary['id'] and p['name']=='普通项目' for p in result['projects'])


def export_evidence(coord,label):
    target=os.environ.get('ACCEPTANCE_EVIDENCE_DIR')
    if not target:return
    output=Path(target)/label;output.mkdir(parents=True,exist_ok=True)
    for source in coord.iterdir():
        if source.is_file():shutil.copy2(source,output/source.name)
    files={p.name:{'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for p in output.iterdir() if p.is_file() and p.name!='manifest.json'}
    (output/'manifest.json').write_text(json.dumps(files,indent=2),encoding='utf-8')
