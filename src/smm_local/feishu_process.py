"""Byte-preserving native calls with an owned process group/atomic Windows Job."""
import os
from pathlib import Path
import signal
import select
import subprocess
import threading
import time


class Cancelled(Exception):
    pass


def run(command, *, env, cancelled, timeout=60):
    if os.name == 'nt':
        return _windows(command,env,cancelled,timeout)
    child = subprocess.Popen(command, stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,env=env,start_new_session=True)
    deadline = time.monotonic()+timeout
    outputs=[b'',b''];threads=[];owned=True;stop_reading=threading.Event()
    def drain(index,stream):
        parts=[]
        while not stop_reading.is_set():
            if not select.select([stream],[],[],.05)[0]:continue
            chunk=os.read(stream.fileno(),65536)
            if not chunk:break
            parts.append(chunk)
        outputs[index]=b''.join(parts)
    for index,stream in enumerate((child.stdout,child.stderr)):
        thread=threading.Thread(target=drain,args=(index,stream),daemon=True);threads.append(thread);thread.start()
    def stop():
        try:os.killpg(child.pid,signal.SIGKILL)
        except ProcessLookupError:pass
        except PermissionError:
            # Darwin refuses signals to a zombie-only group. Live owned groups
            # must still accept the signal; require both kernel exit and pipe EOF.
            exited=os.waitid(os.P_PID,child.pid,os.WEXITED|os.WNOHANG|os.WNOWAIT)
            for thread in threads:thread.join(timeout=.2)
            if exited is None or any(t.is_alive() for t in threads):raise
    try:
        while True:
            if cancelled():
                raise Cancelled()
            if time.monotonic()>=deadline:
                raise subprocess.TimeoutExpired(command,timeout)
            try:
                exited=os.waitid(os.P_PID,child.pid,os.WEXITED|os.WNOHANG|os.WNOWAIT)
            except ChildProcessError:
                owned=False
                raise OSError('CLI exit identity was reaped outside its owner')
            if exited is not None:
                # The zombie leader still reserves the process-group identity.
                # Reap only after all members were stopped, so PID reuse is harmless.
                stop();child.wait()
                for thread in threads:thread.join(timeout=2)
                if any(t.is_alive() for t in threads):raise OSError('Owned CLI output pipes did not close')
                return subprocess.CompletedProcess(command,child.returncode,*outputs)
            time.sleep(.03)
    finally:
        if owned and child.returncode is None:stop()
        child.wait()
        stop_reading.set()
        for thread in threads:thread.join(timeout=1)
        child.stdout.close();child.stderr.close()


def _windows(command,env,cancelled,timeout):
    from .document_supervisor import WindowsJob
    from .document_windows import spawn
    job=WindowsJob();child=None;pipes=[];threads=[];outputs=[b'',b'']
    deadline=time.monotonic()+timeout
    try:
        for _ in range(2):
            read,write=os.pipe();pipes.append((os.fdopen(read,'rb'),os.fdopen(write,'wb',buffering=0)))
        child=spawn(job,command,stdout=pipes[0][1],stderr=pipes[1][1],cwd=Path.cwd(),env=env)
        child.stdin.close()
        for _,write in pipes:write.close()
        def drain(index):outputs[index]=pipes[index][0].read()
        for index in range(2):
            thread=threading.Thread(target=drain,args=(index,),daemon=True);threads.append(thread);thread.start()
        while child.poll() is None:
            if cancelled():raise Cancelled()
            if time.monotonic()>=deadline:raise subprocess.TimeoutExpired(command,timeout)
            time.sleep(.03)
        code=child.poll()
        job.close()  # Reap descendants holding output pipes, too.
        for thread in threads:thread.join(timeout=2)
        if any(t.is_alive() for t in threads):raise OSError('Owned CLI output pipes did not close')
        return subprocess.CompletedProcess(command,code,*outputs)
    finally:
        job.close()
        if child:
            child.wait(timeout=5);child.close()
        for read,write in pipes:
            if not write.closed:write.close()
            if not read.closed:read.close()
        for thread in threads:thread.join(timeout=1)
