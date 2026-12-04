"""Missing acceptance boundaries: real errors, preview fences and live writes."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import time
from types import SimpleNamespace
from uuid import uuid4

import pytest

from smm_local.feishu import Feishu
from smm_local.feishu_cli import FeishuError
from smm_local.feishu_storage import Storage,fingerprint
from smm_local.feishu_storage_jobs import StorageJobs
from smm_local.archive_access import maintenance_root
from feishu_fixture import message
from feishu_storage_actors import OwnedPython,python_argv
from feishu_storage_process import prepare,environment,export_evidence
from test_feishu_retention import rig_for
from test_feishu_storage_faults import check_original


def save(coord,label,value):
    (coord/(label+'.json')).write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding='utf-8')
    export_evidence(coord,label)


@pytest.mark.parametrize('surface',['list','point'])
def test_card_permission_is_a_gap_not_complete_text(tmp_path,surface):
    card=message('permission-card','group-a','',1000,kind='interactive')
    card['body']['content']=json.dumps({'elements':[{'tag':'future_node','value':'NEVER_INDEX_CARD_SECRET'}]})
    rig,source=rig_for(tmp_path,[card]);original=rig.runner
    if surface=='point':
        assert rig.sync()['status']=='complete'
        rig.state['chat']['group-a']=[]
    denied=[]
    target='/open-apis/im/v1/messages'+('/permission-card' if surface=='point' else '')
    def runner(command,**kwargs):
        if target in command:
            assert json.loads(command[command.index('--params')+1])['card_msg_content_type']=='user_card_content'
            denied.append(list(command))
            raw={'ok':False,'identity':'user','error':{'type':'authorization','subtype':'missing_scope','message':'UPSTREAM_SECRET'}}
            return subprocess.CompletedProcess(command,4,b'',json.dumps(raw).encode())
        return original(command,**kwargs)
    # The point case audits an omitted historical card, outside the new
    # incremental lookback. Keep its old full-inspection precondition explicit.
    rig.runner=runner;task=rig.sync(full=surface=='point')
    assert len(denied)==1 and task['status']==('partial' if surface=='point' else 'failed')
    state=next(s for s in rig.manager.status()['sources'] if s['id']==source['id'])
    assert state['status']==('partial' if surface=='point' else 'failed')
    if surface=='point':rows=rig.db.read(source['conversation_id'])['messages']
    else:
        with rig.db.connect() as con:assert con.execute('SELECT COUNT(*) FROM messages WHERE conversation_id=?',(source['conversation_id'],)).fetchone()[0]==0
        with pytest.raises(ValueError,match='对话不存在'):rig.db.read(source['conversation_id'])
        rows=[]
    if surface=='point':
        assert len(rows)==1 and rows[0]['text']==''
        assert rows[0]['feishu']['source_state']=='unverified'
        assert rows[0]['feishu']['text_coverage'] in {'unsupported','partial'}
        assert Storage(rig.db).status()['coverage_gaps']>=1
    else:
        assert rows==[] and state['last_full'] is None
        assert json.loads(state['error'])['code']=='permission'
    assert 'UPSTREAM_SECRET' not in json.dumps([task,state,rows])
    assert rig.db.search('NEVER_INDEX_CARD_SECRET')['results']==[]
    save(tmp_path,'card-permission-'+surface,{'task':task,'source':state,'messages':rows,'denied_requests':denied})


def test_unaccepted_preview_expires_at_ten_minutes(tmp_path,monkeypatch):
    import smm_local.feishu_storage as module
    db,source,ordinary,coord=prepare(tmp_path)
    clock=[1000.0];monkeypatch.setattr(module,'time',SimpleNamespace(time=lambda:clock[0]))
    storage=Storage(db);preview=storage.preview();token=preview['preview_token']
    assert preview['expires_at']==1600.0
    clock[0]=1599.999;assert storage.validate(token)['mode']=='lossless'
    before=fingerprint(db);clock[0]=1600.0
    with pytest.raises(FeishuError,match='重新预览') as error:StorageJobs(db).start(token)
    assert error.value.code=='conflict' and not storage.tasks() and fingerprint(db)==before
    save(coord,'preview-expiry',{'expires_at':preview['expires_at'],'rejected_at':clock[0],'error':error.value.result(),'tasks':storage.tasks()})


@pytest.mark.parametrize('change',['archive','message','source','configuration'])
def test_preview_rejects_wrong_archive_or_changed_input(tmp_path,change):
    db,source,ordinary,coord=prepare(tmp_path/'first');preview=Storage(db).preview()
    assert Storage(db).validate(preview['preview_token'])['mode']=='lossless'
    target=db
    if change=='archive':target,_,_,_=prepare(tmp_path/'other')
    elif change=='source':Feishu(db).remove(source['id'])
    else:
        with db.connect() as con:
            if change=='message':con.execute("UPDATE messages SET text=text||' changed-input' WHERE source_key='legacy-user'")
            else:con.execute('UPDATE feishu_configuration SET revision=revision+1')
    before=fingerprint(target)
    with pytest.raises(FeishuError,match='重新预览') as error:StorageJobs(target).start(preview['preview_token'])
    assert error.value.code=='conflict' and not Storage(target).tasks() and fingerprint(target)==before
    save(coord,'preview-fence-'+change,{'error':error.value.result(),'target_fingerprint_unchanged':True,'tasks':Storage(target).tasks()})


def test_initial_directory_denial_does_not_accept_or_modify(tmp_path):
    db,source,ordinary,coord=prepare(tmp_path);token=Storage(db).preview()['preview_token'];before=fingerprint(db)
    root=maintenance_root(db.db_path);original_mode=root.stat().st_mode
    account=None
    try:
        if os.name=='nt':
            import psutil
            account=psutil.Process().username()
            result=subprocess.run(['icacls.exe',str(root),'/deny',account+':(WD,AD,DC)'],capture_output=True,timeout=15)
            (coord/'deny.stdout').write_bytes(result.stdout);(coord/'deny.stderr').write_bytes(result.stderr)
            assert result.returncode==0,result.stderr
        else:root.chmod(0o500)
        with pytest.raises(PermissionError):(root/'control-write-probe').write_bytes(b'forbidden')
        with pytest.raises((PermissionError,FeishuError)) as error:StorageJobs(db).start(token)
        assert not Storage(db).tasks() and fingerprint(db)==before
        check_original(db,source)
        assert any(p['id']==ordinary['id'] for p in db.projects())
        save(coord,'initial-directory-denied',{'error_type':type(error.value).__name__,'message':str(error.value),'tasks':Storage(db).tasks(),'original_unchanged':True})
    finally:
        if account:
            result=subprocess.run(['icacls.exe',str(root),'/remove:d',account],capture_output=True,timeout=15)
            assert result.returncode==0,result.stderr
        else:root.chmod(original_mode)


def test_live_writer_commits_after_maintenance_rejection(tmp_path):
    db,source,ordinary,coord=prepare(tmp_path);preview=Storage(db).preview()
    code='''import json,sys,os
from pathlib import Path
from smm_local.core import Archive
from smm_local.archive_protocol import atomic_json
d=Archive(sys.argv[1],initialize=False);c=d.connect();c.execute('BEGIN IMMEDIATE')
c.execute('UPDATE projects SET name=? WHERE id=?',('writer committed value',int(sys.argv[2])))
atomic_json(Path(sys.argv[3]),{'pid':os.getpid(),'transaction':c.in_transaction})
assert sys.stdin.readline().strip()=='commit';c.commit();c.close();print('COMMITTED',flush=True)
'''
    ready_path=coord/'writer-ready.json'
    child=OwnedPython(subprocess.Popen(python_argv('-c',code,str(db.db_path),str(ordinary['id']),str(ready_path)),cwd=coord,env=environment(),stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE),coord)
    try:
        deadline=time.monotonic()+10
        while not ready_path.exists():
            assert child.poll() is None and time.monotonic()<deadline,'writer did not enter its transaction'
            time.sleep(.02)
        actor=json.loads(ready_path.read_text(encoding='utf-8'));assert actor['transaction'] is True
        child.enroll(actor['pid'])
        jobs=StorageJobs(db);task=jobs.start(preview['preview_token']);jobs.run_pending(once=True)
        failed=jobs.storage.task(task['id'])
        assert failed['status']=='failed' and failed['committed'] is False and failed['error']['code']=='archive_busy'
        with db.connect() as con:assert con.execute('SELECT name FROM projects WHERE id=?',(ordinary['id'],)).fetchone()[0]=='普通项目'
        out,err=child.communicate(b'commit\n',timeout=10)
        (coord/'writer.stdout').write_bytes(out);(coord/'writer.stderr').write_bytes(err)
        assert child.returncode==0 and out.strip()==b'COMMITTED',err
        assert next(p for p in db.projects() if p['id']==ordinary['id'])['name']=='writer committed value'
        check_original(db,source)
        assert not (maintenance_root(db.db_path)/task['id']).exists()
        save(coord,'live-writer',{'actor':actor,'task':failed,'project_after_commit':'writer committed value'})
    finally:
        if child.poll() is None:child.kill();child.communicate(timeout=10)


def test_actual_preflight_low_space_rejects_before_task(tmp_path):
    location=os.environ.get('SMM011_BOUNDED_VOLUME')
    if not location:pytest.skip('requires an owned bounded test volume')
    volume=Path(location).resolve();assert json.loads((volume/'.smm011-volume.json').read_text())['purpose']=='011 isolated bounded-volume acceptance'
    assert 384*1024**2<=shutil.disk_usage(volume).total<=2*1024**3
    owned=volume/('smm011-preflight-'+uuid4().hex);owned.mkdir()
    try:
        db,source,ordinary,coord=prepare(owned/'business');preview=Storage(db).preview();before=fingerprint(db)
        # Independent SPEC oracle; preview/start agreeing on a wrong budget
        # must not turn this into a false success.
        files={suffix:(Path(str(db.db_path)+suffix).stat().st_size if Path(str(db.db_path)+suffix).is_file() else 0) for suffix in ('','-wal','-shm')}
        with db.connect() as con:
            pages=con.execute('PRAGMA page_count').fetchone()[0]
            page_size=con.execute('PRAGMA page_size').fetchone()[0]
        length=max(pages*page_size,sum(files.values()));required=3*length+256*1024**2
        assert preview['space']['required_free_bytes']==required
        filler=owned/'allocation.bin'
        with filler.open('wb',buffering=0) as stream:
            # Keep a small reserve below the rejection threshold: NTFS may
            # reclaim deferred allocation or WAL metadata after the handle
            # closes. The independent budget and final free-space assertion
            # remain unchanged.
            while shutil.disk_usage(volume).free>=required-8*1024**2:
                assert stream.write(b'L'*(1024*1024))==1024*1024
            os.fsync(stream.fileno())
        free=shutil.disk_usage(volume).free;assert 16*1024**2<free<required
        with pytest.raises(FeishuError) as error:StorageJobs(db).start(preview['preview_token'])
        assert error.value.code=='space' and not Storage(db).tasks() and fingerprint(db)==before
        check_original(db,source)
        save(coord,'actual-preflight-low-space',{'independent_page_count':pages,'independent_page_size':page_size,'independent_files':files,'independent_L':length,'required_free_bytes':required,'actual_free_bytes':free,'allocation_bytes':filler.stat().st_size,'error':error.value.result(),'tasks':Storage(db).tasks()})
    finally:shutil.rmtree(owned)
