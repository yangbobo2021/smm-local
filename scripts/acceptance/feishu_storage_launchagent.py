"""Ordinary-user macOS launchd maintenance on an isolated archive copy."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
from uuid import uuid4

SERVICE=r'''
import json,os,sys,time
from pathlib import Path
from smm_local import api
from smm_local.core import Archive
from smm_local.feishu_storage_jobs import StorageJobs
from smm_local.service import serve
from smm_local.archive_protocol import atomic_json
root=Path(sys.argv[2]);assert 'smm011_offline_guard' in sys.modules;db=Archive(sys.argv[1])
atomic_json(root/'actor.json',{'pid':os.getpid(),'uid':os.getuid(),'module':__import__('smm_local').__file__,'started':time.time()})
class Observed(StorageJobs):
 def _phase(self,task,phase):
  super()._phase(task,phase)
  control=json.loads((root/'control.json').read_text()) if (root/'control.json').exists() else {}
  if phase==control.get('phase'):
   atomic_json(root/'barrier.json',{'pid':os.getpid(),'uid':os.getuid(),'phase':phase,'task_id':task['id'],'nonce':control['nonce']})
   deadline=time.monotonic()+45
   while not (root/(control['nonce']+'.release')).exists():
    if time.monotonic()>=deadline:raise RuntimeError('acceptance phase barrier expired')
    time.sleep(.02)
api.StorageJobs=Observed
serve(db,'127.0.0.1',0,on_demand=True,sync_on_start=False)
'''

OLD_REFS=r'''
import json,sys
from pathlib import Path
from smm_local.core import Archive
from smm_local import references
p=Path(sys.argv[1]);d=Archive(p);d.set_settings(sync_paused=True);samples=[]
with d.connect() as c:
 sources=[dict(r) for r in c.execute('SELECT id,conversation_id,name FROM feishu_sources WHERE active=1 AND visible=1')]
 for source in sources:
  rows=c.execute('SELECT m.id,m.text,f.sender FROM messages m JOIN feishu_message_metadata f ON f.id=m.id WHERE f.source=? ORDER BY length(m.text) DESC',(source['id'],)).fetchall()
  user=next(r for r in rows if json.loads(r['sender']).get('sender_type')=='user' and len(r['text'])>300)
  body=d.read(source['conversation_id'],message_id=user['id'],include_message_ids=True)['messages']
  assert len(body)==1 and body[0]['text']==user['text']
  samples.append({'source_id':source['id'],'author':'user','reference':references.issue(d,source['conversation_id'],body),'text':user['text'],'mid':body[0]['feishu']['message_id']})
  bot=next((r for r in rows if json.loads(r['sender']).get('sender_type')=='app' and len(r['text'])>300),None)
  if bot:
   body=d.read(source['conversation_id'],message_id=bot['id'],include_message_ids=True)['messages']
   samples.append({'source_id':source['id'],'author':'app','reference':references.issue(d,source['conversation_id'],body),'text':bot['text'],'mid':body[0]['feishu']['message_id']})
assert len(sources)>=2 and any(s['author']=='app' for s in samples)
print(json.dumps(samples,ensure_ascii=False))
'''


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--python',type=Path,required=True);p.add_argument('--baseline-python',type=Path,required=True)
    p.add_argument('--archive',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    assert sys.platform=='darwin' and os.getuid()!=0
    out=a.output.resolve();out.mkdir(mode=0o700,parents=True,exist_ok=False);business=out/'business';business.mkdir()
    source=a.archive.resolve();source_sha=hashlib.sha256(source.read_bytes()).hexdigest()
    assert all(not Path(str(source)+suffix).exists() or Path(str(source)+suffix).stat().st_size==0 for suffix in ('-wal','-shm'))
    path=business/'archive.sqlite3';shutil.copyfile(source,path);path.chmod(0o600)
    commands=[]
    def command(name,argv,timeout=45,allowed=(0,)):
        result=subprocess.run([str(v) for v in argv],cwd=out,capture_output=True,timeout=timeout)
        (out/(name+'.stdout')).write_bytes(result.stdout);(out/(name+'.stderr')).write_bytes(result.stderr)
        commands.append({'name':name,'argv':[str(v) for v in argv],'exit_code':result.returncode})
        (out/'commands.json').write_text(json.dumps(commands,indent=2),encoding='utf-8')
        assert result.returncode in allowed,(name,result.stderr.decode('utf-8','replace'))
        return result
    samples=json.loads(command('official-06-citations',[a.baseline_python.absolute(),'-I','-X','utf8','-c',OLD_REFS,path]).stdout)
    (out/'expected-old-citations.json').write_text(json.dumps(samples,ensure_ascii=False,indent=2),encoding='utf-8')
    from smm_local.core import Archive
    from smm_local.service import running_service,_request
    from smm_local.archive_access import maintenance_root
    db=Archive(path,initialize=False);uid=os.getuid();label='ai.smm.acceptance.011.'+uuid4().hex;target='gui/'+str(uid)+'/'+label
    program=out/'launch-program.py';program.write_text(SERVICE,encoding='utf-8')
    import plistlib
    plist=out/'agent.plist'
    plist.write_bytes(plistlib.dumps({'Label':label,'ProgramArguments':[str(a.python.absolute()),'-I',str(program),str(path),str(out)],
        'RunAtLoad':True,'KeepAlive':True,'EnvironmentVariables':{'PYTHONUTF8':'1','PYTHONIOENCODING':'utf-8','SMM011_OFFLINE':'1','SMM011_AUDIT_FILE':str(out/'offline-audit.jsonl')},
        'StandardOutPath':str(out/'agent.stdout'),'StandardErrorPath':str(out/'agent.stderr')}))
    loaded=False;tasks=[];actors=[]
    def endpoint(previous=None):
        deadline=time.monotonic()+35
        while time.monotonic()<deadline:
            info=running_service(db)
            actor=json.loads((out/'actor.json').read_text()) if (out/'actor.json').exists() else None
            if info and actor and actor['uid']==uid and actor['pid']!=previous:
                actors.append(actor);return info
            time.sleep(.05)
        raise AssertionError('actual ordinary launchd service did not become ready')
    def check_reads(info,after_retention=False):
        for sample in samples:
            try:body=_request(info,'/api/read',method='POST',data={'reference':sample['reference']})
            except Exception as error:
                from urllib.error import HTTPError
                assert after_retention and sample['author']=='app' and isinstance(error,HTTPError) and error.code==400
                assert '保留规则' in error.read().decode('utf-8');continue
            assert not after_retention or sample['author']=='user'
            assert [(m['feishu']['message_id'],m['text']) for m in body['messages']]==[(sample['mid'],sample['text'])]
    def start(info,phase,retention=False):
        nonce=uuid4().hex;(out/'control.json').write_text(json.dumps({'phase':phase,'nonce':nonce}))
        preview=_request(info,'/api/feishu/storage/preview',method='POST',data={'apply_retention':retention},timeout=120)
        task=_request(info,'/api/feishu/storage/optimize',method='POST',data={'preview_token':preview['preview_token']},timeout=120)
        if phase:
            deadline=time.monotonic()+180
            while time.monotonic()<deadline:
                barrier=json.loads((out/'barrier.json').read_text()) if (out/'barrier.json').exists() else {}
                if barrier.get('nonce')==nonce:
                    assert barrier['task_id']==task['id'] and barrier['uid']==uid;return task,preview,nonce,barrier
                time.sleep(.03)
            current=_request(info,'/api/feishu/storage/task/'+task['id'])
            (out/('phase-timeout-'+nonce+'.json')).write_text(json.dumps(current,indent=2))
            raise AssertionError(('accepted task never reached requested real launchd phase',phase,current))
        return task,preview,nonce,None
    def terminal(info,task,seconds=180):
        deadline=time.monotonic()+seconds
        while time.monotonic()<deadline:
            current=_request(info,'/api/feishu/storage/task/'+task['id'])
            if current['status'] not in {'pending','running','stopping'}:tasks.append(current);return current
            time.sleep(.05)
        raise AssertionError('real launchd task did not reach a terminal result')
    try:
        command('bootstrap',['launchctl','bootstrap','gui/'+str(uid),plist]);loaded=True;info=endpoint();check_reads(info)
        command('registered-before',['launchctl','print',target])
        first,_,nonce,barrier=start(info,'converting');old_pid=barrier['pid']
        command('kill-and-restart',['launchctl','kickstart','-k',target]);info=endpoint(old_pid)
        interrupted=terminal(info,first);assert interrupted['status']=='failed' and interrupted['committed'] is False
        check_reads(info)
        second,_,nonce,barrier=start(info,'converting');started=time.monotonic()
        stopped=_request(info,'/api/feishu/stop',method='POST',data={'task_id':second['id']});assert stopped['cancel_requested']
        (out/(nonce+'.release')).touch();result=terminal(info,second,60)
        assert result['status']=='stopped' and time.monotonic()-started<=60;check_reads(info)
        third,preview,nonce,barrier=start(info,'cleanup_pending');work=maintenance_root(path)/third['id'];work.chmod(0o500)
        try:
            (out/(nonce+'.release')).touch();pending=terminal(info,third)
            assert pending['status']=='cleanup_pending' and pending['cleanup_pending_bytes']==sum(f.stat().st_size for f in work.rglob('*') if f.is_file())>0
            check_reads(info)
        finally:work.chmod(0o700)
        repeated=_request(info,'/api/feishu/storage/optimize',method='POST',data={'preview_token':preview['preview_token']},timeout=120);assert repeated['id']==third['id']
        deadline=time.monotonic()+35
        while time.monotonic()<deadline:
            result=_request(info,'/api/feishu/storage/task/'+third['id'])
            if result['status']=='succeeded':break
            time.sleep(.05)
        assert result['status']=='succeeded' and result['cleanup_pending_bytes']==0 and not work.exists();tasks.append(result);check_reads(info)
        fourth,_,_,_=start(info,None,True);result=terminal(info,fourth)
        assert result['status']=='succeeded';check_reads(info,True)
        audit=out/'offline-audit.jsonl'
        events=[json.loads(line) for line in audit.read_text().splitlines()] if audit.exists() else []
        assert all(e['accepted'] for e in events)
        (out/'business-complete.json').write_text(json.dumps({'tasks':[t['id'] for t in tasks],'audit_events':len(events),'completed':True}))
    finally:
        if loaded:command('bootout',['launchctl','bootout',target])
        deadline=time.monotonic()+20
        while True:
            absent=command('registered-after',['launchctl','print',target],allowed=(0,1,3,113))
            if absent.returncode!=0:break
            assert time.monotonic()<deadline,'owned launchd registration remains after bootout'
            time.sleep(.05)
        deadline=time.monotonic()+20
        while running_service(db) and time.monotonic()<deadline:time.sleep(.05)
        assert running_service(db) is None,'owned endpoint remains after launchd bootout'
        for work in maintenance_root(path).glob('st_*'):
            if work.is_dir():work.chmod(0o700)
        assert hashlib.sha256(source.read_bytes()).hexdigest()==source_sha
        (out/'tasks.json').write_text(json.dumps(tasks,indent=2),encoding='utf-8')
        (out/'actors.json').write_text(json.dumps(actors,indent=2),encoding='utf-8')
    result={'status':'passed','scope':'actual ordinary gui launchd restart/stop/cleanup retry/lossy maintenance; official 0.6 signed real group/DM long-user and bot citations','uid':uid,'samples':[{'author':s['author'],'characters':len(s['text']),'body_sha256':hashlib.sha256(s['text'].encode()).hexdigest()} for s in samples],'tasks':[{'id':t['id'],'status':t['status']} for t in tasks],'original_sha256':source_sha,'agent_removed':True}
    (out/'result.json').write_text(json.dumps(result,indent=2),encoding='utf-8');print(json.dumps(result))


if __name__=='__main__':main()
