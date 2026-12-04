"""Durable task controls across actual Python processes with controlled upstream."""
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from feishu_fixture import Rig
from smm_local.core import Archive
from smm_local.feishu import Feishu


def wait_for(condition, seconds=10):
    deadline=time.monotonic()+seconds
    while time.monotonic()<deadline:
        if condition():return
        time.sleep(.03)
    raise AssertionError('bounded process observation timed out')


def test_actual_process_restart_and_running_stop(tmp_path,monkeypatch):
    monkeypatch.setattr("smm_local.feishu.time.time",lambda:1700000000)
    db=Archive(tmp_path/'archive.sqlite3');rig=Rig(db,tmp_path/'config');rig.configure();source=rig.choose('group-a')[0]
    first=rig.manager.start(full=True);barrier=tmp_path/'barrier';release=tmp_path/'release'
    script=tmp_path/'worker.py'
    script.write_text('''import json,sys,time
from pathlib import Path
from smm_local.core import Archive
from feishu_fixture import Rig
root=Path(sys.argv[1]);rig=Rig(Archive(root/'archive.sqlite3'),root/'config')
if sys.argv[2]=='barrier':
 def hold(command):
  if '--params' in command and json.loads(command[command.index('--params')+1]).get('page_token'):
   (root/'barrier').write_text('second page entered')
   until=time.monotonic()+10
   while not (root/'release').exists() and time.monotonic()<until:time.sleep(.02)
 rig.before=hold
rig.manager.run_pending(once=True)
''',encoding='utf-8')
    env={**os.environ,'PYTHONPATH':os.pathsep.join([str(Path('src').resolve()),str(Path('tests').resolve())]),'PYTHONUTF8':'1'}
    def worker(mode):return subprocess.Popen([sys.executable,str(script),str(tmp_path),mode],env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    child=worker('barrier')
    try:
        wait_for(barrier.exists)
        with db.connect() as con:
            assert con.execute('SELECT cursor FROM feishu_sources').fetchone()[0]=='2'
            assert con.execute('SELECT COUNT(*) FROM messages').fetchone()[0]==2
        # The process exits after the first page has committed; a new process resumes.
        child.terminate();child.communicate(timeout=5)
        other=worker('resume');out,err=other.communicate(timeout=10);assert other.returncode==0,err
        assert Feishu(db).task(first['id'])['status']=='complete'
        with db.connect() as con:
            saved={r[0] for r in con.execute('SELECT message_id FROM feishu_message_metadata')}
        assert saved==rig.expected('group-a')
        reference=__import__('smm_local.federation',fromlist=['search_archive']).search_archive(db,'oakrootunique',local=True)['results'][0]['matched_messages'][0]['reference']
        barrier.unlink();second=rig.manager.start(full=True);child=worker('barrier');wait_for(barrier.exists)
        assert Feishu(db).task(second['id'])['status']=='running'
        assert Feishu(db).start(full=True)['id']==second['id']
        start=time.monotonic();Feishu(db).stop(second['id']);release.write_text('finish held response')
        out,err=child.communicate(timeout=5);assert child.returncode==0,err
        assert time.monotonic()-start<5
        assert Feishu(db).task(second['id'])['status']=='stopped'
        other=worker('resume');out,err=other.communicate(timeout=10);assert other.returncode==0,err
        assert Feishu(db).task(second['id'])['status']=='stopped'
        with db.connect() as con:assert con.execute('SELECT COUNT(*) FROM feishu_tasks').fetchone()[0]==2
        from smm_local.federation import read_archive
        assert read_archive(db,reference=reference)['messages'][0]['text']=='群聊橡树 原始约定 oakrootunique'
    finally:
        if child.poll() is None:child.kill();child.communicate(timeout=5)



def test_cli_sync_preserves_service_error_reason(tmp_path):
    from smm_local.service import stop_on_demand
    db=Archive(tmp_path/'unconfigured.sqlite3');empty=tmp_path/'empty';empty.mkdir()
    db.set_settings(codex_root=str(empty),claude_root=str(empty),sync_paused=True)
    try:
        result=subprocess.run([sys.executable,'-m','smm_local.cli','--db',str(db.db_path),'feishu','sync'],env={**os.environ,'PYTHONPATH':str(Path('src').resolve()),'PYTHONUTF8':'1'},capture_output=True,timeout=30)
        assert result.returncode==1
        error=json.loads(result.stderr.decode('utf-8'))['error']
        assert error['code']=='unconfigured' and '请先接入飞书' in error['message']
        assert 'HTTP Error' not in error['message']
        assert result.stdout==b''
    finally:
        stop_on_demand(db)
