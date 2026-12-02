"""Own real Python workers through Windows venv redirectors as well as POSIX."""
import json
import os
import subprocess
from pathlib import Path
import sys
import time

import psutil

from document_formats_platform import process_tree,matching_process,spawn_identity,path_key
from document_formats_exit_observer import waiting_for_owned_exit


def python_argv(*arguments,isolated=True):
    # -I ignores PYTHONUTF8/PYTHONIOENCODING. UTF-8 is an explicit runtime flag.
    # PYTHONPATH/sitecustomize probe callers deliberately keep isolated=False.
    return [sys.executable,*(['-I'] if isolated else []),'-X','utf8',*arguments]


class OwnedPython:
    def __init__(self,process,coord):
        self.process=process;self.coord=Path(coord);self.members=[];self.actor=None
        self.launcher=spawn_identity(psutil.Process(process.pid))

    def __getattr__(self,name):return getattr(self.process,name)

    @property
    def pid(self):return self.actor['pid'] if self.actor else self.process.pid

    def snapshot(self):
        current=process_tree(self.launcher)
        known={(m['pid'],m['created']):m for m in self.members}
        known.update({(m['pid'],m['created']):m for m in current});self.members=list(known.values())
        return current

    def enroll(self,actor_pid=None):
        current=self.snapshot();expected=self.process.args[1:]
        allowed={path_key(sys.executable),path_key(sys._base_executable),
                 *(m['exe'] for m in current if m['pid']==self.launcher['pid'])}
        candidates=[m for m in current if m['argv'][1:]==expected and m['exe'] in allowed]
        if actor_pid is not None:candidates=[m for m in candidates if m['pid']==actor_pid]
        assert candidates,'reported worker is not in the spawned tree with the expected program'
        self.actor=candidates[-1]  # Windows redirector precedes its real child.
        assert psutil.Process(self.actor['pid']).username()==psutil.Process().username()
        (self.coord/'enrollment.json').write_text(json.dumps({'launcher':self.launcher,'actor':self.actor,'members':self.members,'expected_arguments':expected},indent=2),encoding='utf-8')
        return self

    def kill(self):
        self.snapshot()
        for stamp in reversed(self.members):
            process=matching_process(stamp)
            if process is not None:
                try:process.kill()
                except psutil.NoSuchProcess:pass

    def exited(self,timeout=10):
        deadline=time.monotonic()+timeout
        while any(waiting_for_owned_exit(m) for m in self.members):
            assert time.monotonic()<deadline,'enrolled test process remains after launcher exit'
            time.sleep(.02)

    def communicate(self,*args,**kwargs):
        result=self.process.communicate(*args,**kwargs);self.exited();return result

    def wait(self,*args,**kwargs):
        result=self.process.wait(*args,**kwargs);self.exited();return result


def audit_environment(tmp_path):
    directory=tmp_path/'audit-hook';directory.mkdir(exist_ok=True)
    (directory/'sitecustomize.py').write_text('''import sys,os,json
from pathlib import Path
def observe(event,args):
    if event == 'subprocess.Popen':
        with open(os.environ['SMM_011_AUDIT'],'a',encoding='utf-8') as stream:
            stream.write(json.dumps({'executable':str(args[0]),'argv':args[1]},ensure_ascii=False)+'\\n')
        raise RuntimeError('011 readonly subprocess probe blocked invocation')
sys.addaudithook(observe)
''',encoding='utf-8')
    return {**os.environ,'PYTHONPATH':str(directory)+os.pathsep+os.environ.get('PYTHONPATH',''),
            'PYTHONDONTWRITEBYTECODE':'1','PYTHONUTF8':'1'}

def calibrate_audit(tmp_path):
    env=audit_environment(tmp_path);positive=tmp_path/'positive.jsonl';env['SMM_011_AUDIT']=str(positive)
    result=subprocess.run([sys.executable,'-X','utf8','-c','import subprocess,sys; subprocess.run([sys.executable,"--version"])'],env=env,capture_output=True,timeout=10)
    (tmp_path/'positive.stdout').write_bytes(result.stdout);(tmp_path/'positive.stderr').write_bytes(result.stderr)
    assert result.returncode!=0
    events=[json.loads(line) for line in positive.read_text().splitlines()]
    assert len(events)==1
    expected=[sys.executable,'--version']
    assert events[0]['argv']==(subprocess.list2cmdline(expected) if isinstance(events[0]['argv'],str) else expected)
    assert events[0]['executable'] in ('None',sys.executable)
    negative=tmp_path/'negative.jsonl';env['SMM_011_AUDIT']=str(negative)
    result=subprocess.run([sys.executable,'-X','utf8','-c','print("no-subprocess")'],env=env,capture_output=True,timeout=10)
    (tmp_path/'negative.stdout').write_bytes(result.stdout);(tmp_path/'negative.stderr').write_bytes(result.stderr)
    assert result.returncode==0 and result.stdout.strip()==b'no-subprocess'
    assert not negative.exists()
    return {'status':'passed','event':events[0],'negative_no_subprocess':True}
