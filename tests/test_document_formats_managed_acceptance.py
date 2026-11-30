"""Validated raw uploads acquire durable document authority separately."""
import json
import time
from uuid import uuid4

import pytest

from document_helpers import observe
from document_formats_fixtures import docx_fixture
from smm_local.document_snapshots import Snapshots
from smm_local.document_transfers import BlobTransfers
from smm_local.document_results import sha
from test_hub_documents_contracts import w
from test_document_formats_management import Creator
from test_document_formats_retry import keep


@pytest.mark.parametrize('owner',['local','hub'])
@pytest.mark.parametrize('phase',['before-domain','after-domain','after-accept'])
def test_managed_raw_actual_hard_exit_retains_only_domain_owned_bytes(tmp_path,monkeypatch,owner,phase):
    import threading
    from smm_local.core import Archive
    from document_formats_platform import matching_process
    from test_document_formats_upload_restart import Server
    from test_document_formats_upload_obsolete_ui import send,await_row
    from test_document_formats_web_uploads import verify_original
    from test_document_formats_management import native_input
    server=Server(tmp_path/owner,owner);gate=server.root/'crash';gate.mkdir()
    monkeypatch.setenv('SMM_008_MANAGED_CRASH_GATE',str(gate))
    hook=server.hooks/'sitecustomize.py';hook.write_text(hook.read_text()+'from document_formats_managed_crash_hook import install\ninstall()\n')
    request=None
    try:
        server.start()
        projects=([server.call('POST','/projects',{'name':'crash control'}).json(),server.call('POST','/projects/global').json()] if owner=='local' else
            [server.call('POST','/projects',{**server.context,'name':'crash '+kind,'kind':kind}).json() for kind in ('ordinary','global')])
        controls=[]
        for index,project in enumerate(projects):
            raw,truth=native_input('docx','CRASHCONTROL'+owner+str(index));saved=send(server,project,'control.docx',raw)
            row=await_row(server,saved['document_id'],'ready')
            control={'entry':row,'raw':raw,'truth':truth,'format':'docx','sha256':sha(raw),'other':projects[1-index]}
            verify_original(server,control,project);controls.append(control)
        raw,truth=native_input('docx','CRASHTARGET'+owner+phase.replace('-',''))
        keep('managed-hard-exit/'+owner+'-'+phase+'.docx',raw)
        binding={**server.context,'project_id':projects[0]['id'],'project_key':projects[0]['stable_key'] if owner=='local' else projects[0]['source_key'],
            'name':'crash.docx','submission_id':uuid4().hex,'sha256':sha(raw),'bytes':len(raw)}
        begun=server.call('POST','/documents/uploads',binding).json();uid=begun['upload_id']
        for index,offset in enumerate(range(0,len(raw),begun['block_bytes'])):
            part=raw[offset:offset+begun['block_bytes']]
            server.call('PUT','/documents/uploads/'+uid+'/parts/'+str(index),raw=part,headers={'X-Chunk-SHA256':sha(part)})
        (gate/'armed.json').write_text(json.dumps({'phase':phase,'sha256':sha(raw)}))
        outcome={}
        def committing():
            try:
                response=server.client.post(server.prefix+'/documents/uploads/'+uid+'/commit',json=server.context)
                outcome.update(status=response.status_code,response=response.text)
            except Exception as error:outcome.update(error=type(error).__name__,message=str(error))
        request=threading.Thread(target=committing);request.start();deadline=time.monotonic()+15
        while not (gate/'checkpoint.json').exists():
            assert time.monotonic()<deadline and request.is_alive(),outcome
            time.sleep(.01)
        checkpoint=json.loads((gate/'checkpoint.json').read_bytes())
        assert all(checkpoint[k]==server.serving_stamp[k] for k in ('pid','created','argv'))
        snapshots=Snapshots(Archive(server.db));state_path=snapshots.root/'transfers'/uid/'state.json'
        state=json.loads(state_path.read_bytes());assert state['committed'] is True
        if phase=='after-accept':assert state['accepted'] is True and state['pending_acceptance'] is False
        else:assert state['pending_acceptance'] is True and state.get('accepted') is not True
        with snapshots.db.connect() as c:
            captured=c.execute('SELECT count(*) FROM document_captures WHERE raw_sha256=?',(sha(raw),)).fetchone()[0]
            assert captured==(0 if phase=='before-domain' else 1)
        assert snapshots.blob('raw',sha(raw)).read_bytes()==raw
        observe('managed-before-actual-hard-exit',{'checkpoint':checkpoint,'state':state,'captured':captured})
        process=matching_process(server.serving_stamp);assert process is not None
        process.kill();server.process.wait(timeout=10);request.join(timeout=10)
        assert not request.is_alive() and outcome.get('error'),outcome
        server.stop();(gate/'armed.json').unlink();server.start()
        state=json.loads(state_path.read_bytes());state['created_at']=time.time()-25*3600
        state_path.write_text(json.dumps(state));keep('managed-hard-exit/'+owner+'-'+phase+'-aged-state.json',state_path.read_bytes())
        probe={**binding,'submission_id':uuid4().hex,'sha256':sha(b'Z'),'bytes':1,'name':'probe.docx'}
        server.call('POST','/documents/uploads',probe)
        assert snapshots.blob('raw',sha(raw)).exists()==(phase!='before-domain')
        if phase=='before-domain':
            with snapshots.db.connect() as c:assert c.execute('SELECT count(*) FROM document_captures WHERE raw_sha256=?',(sha(raw),)).fetchone()[0]==0
            response=server.client.post(server.prefix+'/documents/uploads/'+uid+'/commit',json=server.context)
            observe('managed-expired-replay-rejection',{'owner':owner,'phase':phase,'upload_id':uid,'status':response.status_code,'response':response.json()})
            assert 400<=response.status_code<500 and '过期' in response.text
        else:
            receipt=checkpoint['receipt'];row=await_row(server,receipt['document_id'],'ready')
            assert row['latest_attempt']['capture_id']==receipt['capture_id'] and row['latest_attempt']['attempt_id']==receipt['attempt_id']
            item={'entry':row,'raw':raw,'truth':truth,'format':'docx','sha256':sha(raw),'other':projects[1]}
            verify_original(server,item,projects[0])
            if phase=='after-domain':
                # The durable domain owns the raw bytes independently. An
                # expired pending nonce must still be fenced, never revived.
                replay=server.client.post(server.prefix+'/documents/uploads/'+uid+'/commit',json=server.context)
                observe('managed-expired-replay-rejection',{'owner':owner,'phase':phase,'upload_id':uid,'status':replay.status_code,'response':replay.json()})
                assert 400<=replay.status_code<500 and '过期' in replay.text
                verify_original(server,item,projects[0])
            else:
                replay=server.call('POST','/documents/uploads/'+uid+'/commit',server.context).json()
                assert all(replay[k]==receipt[k] for k in ('document_id','capture_id','attempt_id'))
                assert json.loads(state_path.read_bytes())['accepted'] is True
        for index,control in enumerate(controls):verify_original(server,control,projects[index])
        observe('managed-actual-hard-exit-closed',{'owner':owner,'phase':phase,'checkpoint':checkpoint,'request':outcome,
            'raw_present':snapshots.blob('raw',sha(raw)).exists(),'unpublished_bytes':snapshots._unpublished_bytes()})
    finally:
        (gate/'release').touch()
        if request is not None:request.join(timeout=10)
        server.stop()


@pytest.mark.parametrize('owner',['local','hub'])
def test_managed_raw_commit_domain_rejection_does_not_pin_orphan_forever(w,monkeypatch,owner):
    actor=Creator(w,owner);snapshots=Snapshots(actor.db)
    controls=[actor.add('docx','ACCEPTCONTROL'+owner+str(i),p) for i,p in enumerate(actor.projects)]
    baseline={i['id']:actor.read(i) for i in controls}
    rejected=[]
    for index,project in enumerate(actor.projects):
        item=actor.add('docx','ACCEPTTARGET'+owner+str(index),project)
        current=actor.entries()[item['id']];raw,_=docx_fixture('ORPHAN'+owner+str(index))
        keep('managed-domain-rejection/'+owner+str(index)+'.docx',raw)
        body={**actor.project(project),**actor.comparison(current),'document_id':item['id'],
              'name':item['name'],'submission_id':uuid4().hex,'sha256':sha(raw),'bytes':len(raw)}
        begun=actor.request('POST','/documents/uploads',body).json();uid=begun['upload_id']
        for block,offset in enumerate(range(0,len(raw),begun['block_bytes'])):
            part=raw[offset:offset+begun['block_bytes']]
            actor.request('PUT','/documents/uploads/'+uid+'/parts/'+str(block),raw=part,headers={'X-Chunk-SHA256':sha(part)})
        original=BlobTransfers.commit;reached=[]
        def cross_domain(transfers,transfer_id,validator,**kwargs):
            result=original(transfers,transfer_id,validator,**kwargs)
            if transfer_id==uid:
                assert snapshots.blob('raw',sha(raw)).read_bytes()==raw
                row=actor.entries()[item['id']]
                actor.request('DELETE','/documents/library/'+item['id'],{**actor.project(project),**actor.comparison(row)})
                reached.append(True)
                observe('managed-domain-removed-after-real-inner-commit',{'owner':owner,'upload_id':uid,
                    'binding':body,'state':json.loads((snapshots.root/'transfers'/uid/'state.json').read_bytes())})
            return result
        with monkeypatch.context() as gate:
            gate.setattr(BlobTransfers,'commit',cross_domain)
            response=actor.request('POST','/documents/uploads/'+uid+'/commit',actor.context,reject=True)
        assert reached==[True] and 400<=response.status_code<500
        with actor.db.connect() as db:
            assert db.execute('SELECT count(*) FROM document_captures WHERE raw_sha256=?',(sha(raw),)).fetchone()[0]==0
            assert db.execute('SELECT count(*) FROM document_library_submissions WHERE submission_id=?',(body['submission_id'],)).fetchone()[0]==0
        state_path=snapshots.root/'transfers'/uid/'state.json';state=json.loads(state_path.read_bytes())
        state['created_at']=time.time()-25*3600;state_path.write_text(json.dumps(state),encoding='utf-8')
        keep('managed-domain-rejection/'+owner+str(index)+'-aged-state.json',state_path.read_bytes())
        rejected.append({'upload_id':uid,'body':body,'raw_sha256':sha(raw),'bytes':len(raw)})
    probe={**actor.project(actor.projects[0]),'name':'capacity-probe.docx','submission_id':uuid4().hex,
           'sha256':sha(b'Z'),'bytes':1}
    actor.request('POST','/documents/uploads',probe)
    actual={'owner':owner,'rejected':rejected,'unpublished_bytes':snapshots._unpublished_bytes(),
            'raw_still_present':[i['raw_sha256'] for i in rejected if snapshots.blob('raw',i['raw_sha256']).exists()]}
    observe('managed-domain-rejection-after-admission',actual)
    for item in controls:assert actor.read(item)==baseline[item['id']]
    assert actual['raw_still_present']==[] and actual['unpublished_bytes']==1
