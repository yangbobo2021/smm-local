"""Actual isolated-volume exhaustion during an admitted message transaction."""
import argparse,json,os,sqlite3,shutil,time,hashlib,sys
from pathlib import Path
from smm_local.core import Archive
from smm_local.feishu import Feishu
from feishu_fixture import Rig,message
parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--mount',type=Path,required=True);parser.add_argument('--output',type=Path,required=True);args=parser.parse_args();root=args.output.resolve();root.mkdir(parents=True,exist_ok=False);mount=args.mount.resolve()
# Refuse unmarked, oversized or host volumes before creating any test data.
assert mount.is_mount()
assert os.stat(mount).st_dev!=os.stat(root).st_dev, 'host volume is not a test quota'
assert 3072*1024**2<shutil.disk_usage(mount).total<=5*1024**3
marker=json.loads((mount/'.smm012-volume.json').read_text(encoding='utf-8'))
assert marker.get('purpose')=='012 isolated bounded-volume acceptance'
assert not (mount/'archive.sqlite3').exists(), 'test volume already contains an archive'
assert shutil.disk_usage(root).free>8*1024**3
def no_network(event,args):
 if event in {'socket.connect','socket.getaddrinfo'}:raise AssertionError('bounded fixture must not use network')
sys.addaudithook(no_network)
rig=Rig(Archive(mount/'archive.sqlite3'),mount/'profile');rig.configure();s=rig.choose('human-dm')[0];assert rig.sync()['status']=='complete';old=rig.manager.policy_list()[0]['main_upper_ms'];old_ids=rig.db.status()['messages'];actual_errors=[];filler=mount/'quota-fill.bin';original=rig.manager._upsert;injected=[]
# Deterministic high-entropy synthetic text remains human content, never trimmed.
text='quotanativeunique '+''.join(hashlib.sha256(str(i).encode()).hexdigest() for i in range(32768));rig.state['chat']['human-dm'].append(message('new-quota','human-dm',text,10000))
def trigger(con,*args,**kwargs):
 if not injected:
  injected.append(True);before=shutil.disk_usage(mount).free
  assert before>3072*1024**2
  # Race precondition: volume was adequate at request/transaction admission,
  # then another writer exhausts only this bounded test volume.
  with filler.open('wb') as f:
   try:
    chunk=bytes(4*1024**2)
    while True:f.write(chunk)
   except OSError as e:
    assert e.errno==28;actual_errors.append({'operation':'volume_write','errno':e.errno})
   try:f.flush();os.fsync(f.fileno())
   except OSError as e:assert e.errno==28
 try:return original(con,*args,**kwargs)
 except sqlite3.Error as e:
  actual_errors.append({'operation':'actual_product_upsert','sqlite_code':getattr(e,'sqlite_errorcode',None)});raise
rig.manager._upsert=trigger
try:
 task=rig.manager.start(s['id'],full=True);rig.manager.run_pending(once=True)
 assert any(e.get('sqlite_code')==sqlite3.SQLITE_FULL for e in actual_errors),actual_errors
 assert rig.manager.policy_list()[0]['main_upper_ms']==old
 assert rig.db.status()['messages']==old_ids
 finally_state=rig.manager.auto_status();assert finally_state['blocked']=='space'
finally:
 rig.manager._upsert=original;rig.manager.close();filler.unlink(missing_ok=True)
assert shutil.disk_usage(mount).free>3072*1024**2
fresh=Feishu(rig.db,client_factory=rig.factory);assert fresh.auto_status()['blocked']=='space';before=len(rig.calls);fresh.run_pending(once=True);assert len(rig.calls)==before
fresh.start(s['id'],expected_revision=fresh.auto_status()['revision_token']);fresh.run_pending(once=True);assert fresh.auto_status()['blocked'] is None
with rig.db.connect() as c:assert c.execute('SELECT COUNT(*) FROM feishu_message_metadata WHERE message_id=?',('new-quota',)).fetchone()[0]==1
fresh.close();(root/'result.json').write_text(json.dumps({'status':'passed','actual_errors':actual_errors,'rollback_unchanged':True,'restart_requires_continue':True,'continued_new_message':True,'host_volume_not_filled':True},indent=2));print('actual quota and SQLITE_FULL recovery passed')
