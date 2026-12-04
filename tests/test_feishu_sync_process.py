"""Native process facility: preserve bytes, cancellation and descendants on every OS."""
import os
from pathlib import Path
import subprocess
import sys
import time
import psutil
import pytest
from smm_local.feishu_process import run,Cancelled


def test_native_transport_and_owned_tree_exit(tmp_path):
    env={**os.environ,'SMM012_NATIVE_VALUE':'中文 路径'}
    raw='中文\r\nLF\n'.encode('utf-8')
    result=run([sys.executable,'-c','import os,sys;assert os.environ["SMM012_NATIVE_VALUE"]=="中文 路径";sys.stdout.buffer.write(bytes.fromhex(sys.argv[1]));sys.stderr.buffer.write(b"err")',raw.hex()],env=env,cancelled=lambda:False)
    assert result.returncode==0 and result.stdout==raw and result.stderr==b'err'
    pidfile=tmp_path/'descendant.pid'
    code='import subprocess,sys;from pathlib import Path;p=subprocess.Popen([sys.executable,"-c","import time;time.sleep(90)"]);Path(sys.argv[1]).write_text(str(p.pid));print("parent done",flush=True)'
    result=run([sys.executable,'-c',code,str(pidfile)],env=env,cancelled=lambda:False,timeout=8)
    expected=b'parent done\r\n' if os.name=='nt' else b'parent done\n'
    assert result.returncode==0 and result.stdout==expected
    pid=int(pidfile.read_text());deadline=time.monotonic()+5
    while time.monotonic()<deadline:
        try:
            process=psutil.Process(pid)
            if process.status()==psutil.STATUS_ZOMBIE:break
        except psutil.NoSuchProcess:break
        time.sleep(.02)
    else:raise AssertionError('owned descendant still alive')


def test_native_cancellation_and_timeout_are_bounded(tmp_path):
    start=time.monotonic()
    with pytest.raises(Cancelled):run([sys.executable,'-c','import time;time.sleep(90)'],env=os.environ,cancelled=lambda:time.monotonic()-start>.2,timeout=5)
    assert time.monotonic()-start<4
    with pytest.raises(subprocess.TimeoutExpired):run([sys.executable,'-c','import time;time.sleep(90)'],env=os.environ,cancelled=lambda:False,timeout=.2)
