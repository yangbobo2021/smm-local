"""Shared acceptance logs retain every writer's complete UTF-8 record."""
import json
import os
from pathlib import Path
import subprocess
import sys
import threading
import time
from types import SimpleNamespace

import pytest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts/acceptance'))
from document_formats_protocol_guards import HOOK,events


def emitter_source():
    # This is the actual installed hook's writer, before identity/audit startup.
    prefix,separator,_=HOOK.partition('actor=')
    assert separator and 'def emit(' in prefix
    return prefix


def emitter(tmp_path):
    phase=tmp_path/'phase.txt';phase.write_text('read-only',encoding='utf-8')
    path=tmp_path/'audit.jsonl';path.touch()
    namespace={'C':{'phase':str(phase),'log':str(path),'owner':'local'}}
    exec(emitter_source(),namespace)
    return path,namespace['emit']


def test_shared_writer_serializes_nonatomic_append_backend(tmp_path,monkeypatch):
    path,emit=emitter(tmp_path);original=Path.open
    barrier=threading.Barrier(2);writes=threading.Lock();offsets=[];errors=[]
    class NonatomicAppend:
        """Deterministic EOF-seek/write schedule, not a native CRT trace."""
        def __init__(self,mode):self.mode=mode;self.stream=original(path,'r+b',buffering=0)
        def __enter__(self):return self
        def __exit__(self,*args):self.stream.close()
        def write(self,value):
            offset=self.stream.seek(0,os.SEEK_END);offsets.append(offset)
            try:barrier.wait(.25)
            except threading.BrokenBarrierError:pass
            raw=value.encode('utf-8').replace(b'\n',b'\r\n') if isinstance(value,str) else bytes(value)
            with writes:
                self.stream.seek(offset);assert self.stream.write(raw)==len(raw)
            return len(value)
        def flush(self):self.stream.flush()
    def opened(self,mode='r',*args,**kwargs):
        if self==path and 'a' in mode:return NonatomicAppend(mode)
        return original(self,mode,*args,**kwargs)
    monkeypatch.setattr(Path,'open',opened)
    start=threading.Barrier(3)
    def writer(key):
        try:start.wait(3);emit('controlled-append',key=key,payload='中文資料'*400)
        except BaseException as exc:errors.append(exc)
    threads=[threading.Thread(target=writer,args=(key,))for key in ['a','b']]
    for thread in threads:thread.start()
    start.wait(3)
    for thread in threads:thread.join(5)
    assert all(not thread.is_alive()for thread in threads) and not errors,errors
    assert len(offsets)==2
    actual=events(SimpleNamespace(protocol_guard_paths=[path]),require_complete=True)
    assert sorted(row['key']for row in actual)==['a','b'],(offsets,actual)
    assert all(row['payload']=='中文資料'*400 for row in actual)


def test_real_processes_and_threads_preserve_every_record(tmp_path):
    path,_=emitter(tmp_path);prefix=emitter_source();phase=tmp_path/'phase.txt'
    script='''
import json,os,sys,threading
C=json.loads(sys.argv[1])
exec(sys.argv[2])
key=sys.argv[3]
completed=[];errors=[];completion_lock=threading.Lock()
def write_batch(thread):
 try:
  for sequence in range(20):
   emit('concurrent-record',key=key,thread=thread,sequence=sequence,payload='中文\\n資料'*2000)
 except BaseException as error:
  with completion_lock:errors.append(repr(error))
 else:
  with completion_lock:completed.append(thread)
threads=[threading.Thread(target=write_batch,args=(n,))for n in range(3)]
for t in threads:t.start()
for t in threads:t.join()
if errors:raise RuntimeError(errors)
assert sorted(completed)==[0,1,2],completed
print(json.dumps({'key':key,'pid':os.getpid(),'completed_threads':sorted(completed),'records':20*len(completed)}),flush=True)
'''
    config=json.dumps({'phase':str(phase),'log':str(path),'owner':'local'})
    children=[]
    try:
        for key in range(6):children.append(subprocess.Popen([sys.executable,'-X','utf8','-c',script,config,prefix,str(key)],stdout=subprocess.PIPE,stderr=subprocess.PIPE))
        writer_pids={}
        for key,child in enumerate(children):
            out,err=child.communicate(timeout=25)
            assert child.returncode==0 and not err,(child.returncode,out,err)
            identity=json.loads(out)
            assert identity['key']==str(key) and identity['completed_threads']==[0,1,2] and identity['records']==60,identity
            assert type(identity['pid']) is int and identity['pid']>0
            writer_pids[str(key)]=identity['pid']
        # Windows venv launchers can create a distinct interpreter process.
        # These expected identities come from each interpreter's stdout,
        # independently of the audit log under test.
        assert len(set(writer_pids.values()))==6
        raw=path.read_bytes();assert raw.endswith(b'\n') and b'\r\n' not in raw
        actual=events(SimpleNamespace(protocol_guard_paths=[path]),require_complete=True)
        expected={(str(k),t,n)for k in range(6)for t in range(3)for n in range(20)}
        identities=[(row['key'],row['thread'],row['sequence'])for row in actual]
        assert len(identities)==len(expected) and set(identities)==expected
        assert all(row['pid']==writer_pids[row['key']]for row in actual)
        assert all(row['payload']=='中文\n資料'*2000 and row['phase']=='read-only'for row in actual)
    finally:
        for child in children:
            if child.poll() is None:child.kill();child.communicate(timeout=5)


def test_writer_error_is_visible_and_next_record_can_continue(tmp_path,monkeypatch):
    path,emit=emitter(tmp_path);original=Path.open
    def failed(self,mode='r',*args,**kwargs):
        if self==path and 'a' in mode:raise OSError('controlled log write failure')
        return original(self,mode,*args,**kwargs)
    with monkeypatch.context() as patch:
        patch.setattr(Path,'open',failed)
        with pytest.raises(OSError,match='controlled log write failure'):emit('must-fail')
    emit('after-failure',key='retained')
    actual=events(SimpleNamespace(protocol_guard_paths=[path]),require_complete=True)
    assert len(actual)==1 and actual[0]['kind']=='after-failure' and actual[0]['key']=='retained'


def test_positive_short_writes_preserve_complete_record(tmp_path,monkeypatch):
    path,emit=emitter(tmp_path);original=Path.open;writes=[]
    class ShortWriter:
        def __init__(self):self.stream=original(path,'ab',buffering=0)
        def __enter__(self):return self
        def __exit__(self,*args):self.stream.close()
        def write(self,value):
            raw=bytes(value);count=self.stream.write(raw[:5]);writes.append(count);return count
        def flush(self):self.stream.flush()
    def opened(self,mode='r',*args,**kwargs):
        if self==path and mode=='ab':return ShortWriter()
        return original(self,mode,*args,**kwargs)
    monkeypatch.setattr(Path,'open',opened)
    emit('short-write',payload='中文\n資料'*40)
    assert len(writes)>1 and all(0<n<=5 for n in writes)
    raw=path.read_bytes();assert sum(writes)==len(raw) and raw.endswith(b'\n')
    actual=events(SimpleNamespace(protocol_guard_paths=[path]),require_complete=True)
    assert len(actual)==1 and actual[0]['kind']=='short-write' and actual[0]['payload']=='中文\n資料'*40


@pytest.mark.parametrize('failure',[0,None,'raise'])
def test_incomplete_write_fails_and_unlocks_for_independent_process(tmp_path,monkeypatch,failure):
    path,emit=emitter(tmp_path);original=Path.open;calls=[]
    class FailingWriter:
        def __init__(self):self.stream=original(path,'ab',buffering=0)
        def __enter__(self):return self
        def __exit__(self,*args):self.stream.close()
        def write(self,value):
            calls.append(len(value))
            if len(calls)==1:return self.stream.write(bytes(value)[:5])
            if failure=='raise':raise OSError('controlled interrupted write')
            return failure
        def flush(self):self.stream.flush()
    def opened(self,mode='r',*args,**kwargs):
        if self==path and mode=='ab':return FailingWriter()
        return original(self,mode,*args,**kwargs)
    with monkeypatch.context() as patch:
        patch.setattr(Path,'open',opened)
        with pytest.raises(OSError):emit('incomplete-record',payload='原始残片必须保留')
    assert len(calls)==2
    damaged=path.read_bytes();assert len(damaged)==5
    with pytest.raises(AssertionError,match='incomplete observer record'):
        events(SimpleNamespace(protocol_guard_paths=[path]),require_complete=True)
    config=json.dumps({'phase':str(tmp_path/'phase.txt'),'log':str(path),'owner':'local'})
    child=subprocess.run([sys.executable,'-X','utf8','-c','import json,sys;C=json.loads(sys.argv[1]);exec(sys.argv[2]);emit("after-incomplete",key="other-process")',config,emitter_source()],capture_output=True,timeout=8)
    assert child.returncode==0 and not child.stdout and not child.stderr,child.stderr
    complete=path.read_bytes();assert complete[:5]==damaged
    # Check the separately known new frame, without repairing or skipping the
    # failed prefix for the actual strict reader. The combined log stays bad.
    appended=json.loads(complete[5:]);assert appended['kind']=='after-incomplete' and appended['pid']!=os.getpid()
    with pytest.raises(json.JSONDecodeError):
        events(SimpleNamespace(protocol_guard_paths=[path]),require_complete=True)


def test_killed_writer_releases_shared_lock(tmp_path):
    path,_=emitter(tmp_path);prefix=emitter_source();phase=tmp_path/'phase.txt';entered=tmp_path/'entered'
    config=json.dumps({'phase':str(phase),'log':str(path),'owner':'local'})
    script='''
import json,sys,time
from pathlib import Path
C=json.loads(sys.argv[1]);exec(sys.argv[2])
original=Path.open
def pause(self,mode='r',*args,**kwargs):
 if str(self)==C['log'] and 'a' in mode:
  with original(Path(sys.argv[3]),'wb') as f:f.write(b'entered')
  time.sleep(60)
 return original(self,mode,*args,**kwargs)
Path.open=pause
emit('paused-holder')
'''
    holder=subprocess.Popen([sys.executable,'-X','utf8','-c',script,config,prefix,str(entered)],stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    follower=None
    try:
        deadline=time.monotonic()+8
        while not entered.exists() and holder.poll() is None and time.monotonic()<deadline:time.sleep(.01)
        assert entered.read_bytes()==b'entered'
        follower=subprocess.Popen([sys.executable,'-X','utf8','-c','import json,sys;C=json.loads(sys.argv[1]);exec(sys.argv[2]);emit("after-kill",key="follower")',config,prefix],stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        # Actual contender cannot pass a live holder's transaction.
        time.sleep(.2);assert follower.poll() is None
        holder.kill();holder.communicate(timeout=5)
        out,err=follower.communicate(timeout=8)
        assert follower.returncode==0 and not out and not err,(out,err)
        actual=events(SimpleNamespace(protocol_guard_paths=[path]),require_complete=True)
        assert len(actual)==1 and actual[0]['kind']=='after-kill' and actual[0]['key']=='follower'
    finally:
        for child in [holder,follower]:
            if child is not None and child.poll() is None:child.kill();child.communicate(timeout=5)
