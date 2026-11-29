"""B9 document ingress counts actual ASGI bytes before domain mutation."""
import asyncio,gzip,hashlib,json
from uuid import uuid4
import pytest
from smm_local.managed_document_uploads import ManagedDocumentUploads
from document_helpers import observe
from test_document_formats_management import Creator,native_input
from test_document_formats_replace import business_state,transfer_state
from test_document_formats_retry import keep
from test_hub_documents_contracts import w

LIMIT=16*1024*1024


def body_hash(raw):return hashlib.sha256(raw).hexdigest()


def actual_asgi_request(app,method,path,body,headers,*,tail=False):
    """Call the production ASGI app with independently counted receive frames.

    No TestClient generator/coalescing, fake request.body, or domain substitute.
    A long-tail probe offers more bytes but must stop at the first over-limit
    prefix. Content-Length is intentionally an untrusted ASGI header, not a
    claim that a real HTTP server accepts a malformed wire request.
    """
    pieces=[body[n:n+1024*1024] for n in range(0,len(body),1024*1024)]
    if tail:pieces.extend([b' '*1024*1024]*4)
    consumed=[];sent=[];events=[];request_id=uuid4().hex
    async def run():
        position=0
        async def receive():
            nonlocal position
            if position==len(pieces):await asyncio.Event().wait()
            value=pieces[position];position+=1;record={'index':position-1,'bytes':len(value),'sha256':body_hash(value),'more_body':position<len(pieces),'cumulative_bytes':sum(x['bytes'] for x in consumed)+len(value)};consumed.append(record);events.append({'order':len(events),'kind':'receive',**record})
            return {'type':'http.request','body':value,'more_body':position<len(pieces)}
        async def send(message):
            sent.append(message);raw=message.get('body',b'');events.append({'order':len(events),'kind':'send','type':message['type'],'status':message.get('status'),'bytes':len(raw),'sha256':body_hash(raw),'more_body':message.get('more_body',False)})
        scope={'type':'http','asgi':{'version':'3.0','spec_version':'2.4'},'http_version':'1.1','method':method,'scheme':'http','path':path,'raw_path':path.encode(),'root_path':'','query_string':b'','headers':[(k.lower().encode(),v.encode()) for k,v in {**headers,'x-test-request-id':request_id}.items()],'client':('127.0.0.1',41000),'server':('isolated-test',80)}
        await asyncio.wait_for(app(scope,receive,send),timeout=20)
    asyncio.run(run());start=[m for m in sent if m['type']=='http.response.start'];assert len(start)==1
    response=b''.join(m.get('body',b'') for m in sent if m['type']=='http.response.body')
    return {'request_id':request_id,'scope':{'method':method,'path':path,'headers':headers,'http_version':'1.1','asgi_spec':'2.4'},'events':events,'response_hex':response.hex(),'status':start[0]['status'],'response':json.loads(response),'consumed':consumed,'consumed_bytes':sum(x['bytes'] for x in consumed),'offered_bytes':sum(map(len,pieces)),'offered_frames':[{'index':i,'bytes':len(part),'sha256':body_hash(part)} for i,part in enumerate(pieces)],'response_sha256':body_hash(response)}


def state(creator):
    with creator.db.connect() as c:
        names=[x[0] for x in c.execute("SELECT name FROM sqlite_master WHERE name IN ('document_fts','hub_document_fts')")]
        fts={name:sorted([list(row) for row in c.execute('SELECT rowid,* FROM "'+name+'"')],key=lambda row:json.dumps(row,default=str)) for name in names}
    root=creator.db.db_path.resolve().parent/'.document-snapshots'
    assert root.is_dir(),root
    inventory={}
    for path in sorted(root.rglob('*')):
        name=path.relative_to(root).as_posix()
        assert not path.is_symlink(),path
        if path.is_dir():inventory[name]={'kind':'directory'}
        elif not path.name.endswith('.lock'):
            assert path.is_file(),path
            raw=path.read_bytes();inventory[name]={'kind':'file','bytes':len(raw),'sha256':body_hash(raw)}
    # The managed .documents copies are not the actual snapshot/transfer store.
    # Only advisory .lock files are excluded; raw/results/metadata stay exact.
    return {'business':business_state(creator.db),'fts':fts,'managed_source':transfer_state(creator.db),'snapshots':inventory}


def calibrate_snapshot_inventory(creator):
    baseline=state(creator);inventory=baseline['snapshots'];root=creator.db.db_path.resolve().parent/'.document-snapshots'
    assert any(n.startswith('raw/') and v['kind']=='file' for n,v in inventory.items())
    assert any(n.startswith('results/') and v['kind']=='file' for n,v in inventory.items())
    assert any(n.startswith('transfers/') and n.endswith('/state.json') for n in inventory)
    checks=[]
    for directory in ['raw','results','transfers']:
        sentinel=root/directory/('.http-inventory-control-'+uuid4().hex);assert not sentinel.exists()
        try:
            sentinel.write_bytes(b'OWNED INVENTORY POSITIVE CONTROL')
            changed=state(creator);name=sentinel.relative_to(root).as_posix()
            assert changed!=baseline and changed['snapshots'][name]=={'kind':'file','bytes':32,'sha256':body_hash(b'OWNED INVENTORY POSITIVE CONTROL')}
            checks.append({'directory':directory,'detected_path':name,'before':store_state(baseline),'changed':store_state(changed)})
        finally:sentinel.unlink(missing_ok=True)
        assert state(creator)==baseline
    observe('http-budget-actual-snapshot-inventory-calibration',{'owner':creator.owner,'root':str(root),'checks':checks,'scope':'Only fresh owned sentinels added/removed with no domain requests; existing immutable blobs/metadata never rewritten. Advisory lock files excluded, no other real store member omitted.'})


def store_state(value):
    raw=json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(',',':'),default=str).encode();digest=body_hash(raw);name='http-state/'+digest+'.json.gz';keep(name,gzip.compress(raw,mtime=0));return {'file':name,'bytes':len(raw),'sha256':digest}


async def unbounded_consumer(scope,receive,send):
    total=0
    while True:
        message=await receive();total+=len(message['body'])
        if not message.get('more_body',False):break
    raw=json.dumps({'received':total}).encode();await send({'type':'http.response.start','status':200,'headers':[(b'content-type',b'application/json')]});await send({'type':'http.response.body','body':raw})



def settle(creator):
    import time
    deadline=time.monotonic()+10
    while True:
        with creator.db.connect() as c:
            pending=c.execute("SELECT count(*) FROM document_upload_jobs WHERE state='pending'").fetchone()[0]
            processing=c.execute("SELECT count(*) FROM document_processing_attempts WHERE state IN ('pending','processing')").fetchone()[0]
        if not pending and not processing:return
        assert time.monotonic()<deadline,(pending,processing);time.sleep(.02)


@pytest.mark.parametrize('owner',['local','hub'])
def test_document_http_body_limit_uses_real_bytes_before_mutation(w,owner,monkeypatch):
    # TC-008-complete-resource-boundaries / other-budgets + canonical-other-paths.
    creator=Creator(w,owner);control=creator.add('docx',owner+'BodyBudgetControl',creator.projects[0]);settle(creator);control_entry=creator.read(control)['entry'];calibrate_snapshot_inventory(creator)
    raw,input_truth=native_input('docx',owner+'BodyBudgetInput');project=creator.projects[1]
    app=creator.client.app;auth=creator.client.headers.get('authorization');errors=[];observations=[]
    def prepared(endpoint):
        binding={**creator.project(project),'name':uuid4().hex+'.docx','submission_id':uuid4().hex,'sha256':body_hash(raw),'bytes':len(raw)}
        if endpoint=='begin':return 'POST','/documents/uploads',binding,None
        begun=creator.request('POST','/documents/uploads',binding).json();uid=begun['upload_id']
        if endpoint=='part':return 'PUT','/documents/uploads/'+uid+'/parts/0',None,uid
        for i,start in enumerate(range(0,len(raw),begun['block_bytes'])):
            part=raw[start:start+begun['block_bytes']];creator.request('PUT','/documents/uploads/'+uid+'/parts/'+str(i),raw=part,headers={'X-Chunk-SHA256':body_hash(part)})
        return 'POST','/documents/uploads/'+uid+'/commit',creator.context,uid
    calibration=actual_asgi_request(unbounded_consumer,'POST','/calibration',b' '*(LIMIT+1),{'content-type':'application/octet-stream','content-length':'1'},tail=True)
    assert calibration['status']==200 and calibration['consumed_bytes']==calibration['offered_bytes']==LIMIT+1+4*1024*1024 and calibration['response']['received']==calibration['offered_bytes']
    observe('http-budget-unbounded-consumer-calibration',calibration)
    def complete_upload(upload_id):
        for i,start in enumerate(range(0,len(raw),1024*1024)):
            part=raw[start:start+1024*1024];creator.request('PUT','/documents/uploads/'+upload_id+'/parts/'+str(i),raw=part,headers={'X-Chunk-SHA256':body_hash(part)})
        receipt=creator.request('POST','/documents/uploads/'+upload_id+'/commit',creator.context).json();settle(creator);entry=creator.entries()[receipt['document_id']]
        assert entry['latest_attempt']['capture_id']==receipt['capture_id'] and entry['latest_attempt']['attempt_id']==receipt['attempt_id']
        assert entry['published_snapshot']['status']==entry['latest_attempt']['status']=='ready' and entry['version']==entry['processing_version']==1
        item={'id':entry['id'],'name':'BodyBudgetInput.docx','format':'docx','project':project,'raw':raw,'truth':input_truth,'status':'ready'}
        observed=creator.read(item);assert observed['raw_sha256']==body_hash(raw)
        return {'upload_id':upload_id,'receipt':receipt,'read':observed}
    # A real >1MiB Office original permits a full1MiB part and a final tail.
    from document_formats_upload_fixture import upload_input
    large,_=upload_input('docx',owner+'BodyBlockBoundary');keep('inputs/'+owner+'-block-boundary.docx',large)
    binding={**creator.project(project),'name':owner+'-block-boundary.docx','submission_id':uuid4().hex,'sha256':body_hash(large),'bytes':len(large)}
    begun=creator.request('POST','/documents/uploads',binding).json();uid=begun['upload_id'];before=state(creator);oversize=large[:1024*1024+1]
    rejected=creator.request('PUT','/documents/uploads/'+uid+'/parts/0',raw=oversize,headers={'X-Chunk-SHA256':body_hash(oversize)},reject=True);assert rejected.status_code==400 and state(creator)==before
    for i,start in enumerate(range(0,len(large),1024*1024)):
        part=large[start:start+1024*1024];accepted=creator.request('PUT','/documents/uploads/'+uid+'/parts/'+str(i),raw=part,headers={'X-Chunk-SHA256':body_hash(part)});assert accepted.status_code==200
    receipt=creator.request('POST','/documents/uploads/'+uid+'/commit',creator.context).json();settle(creator);entry=creator.entries()[receipt['document_id']];downloaded=creator.request('POST','/documents/original',{**creator.context,'reference':entry['original_reference']}).content;assert downloaded==large
    observe('http-budget-independent-block-boundary',{'owner':owner,'one_MiB_plus1_rejected':True,'one_MiB_accepted':True,'uid':uid,'rejected_state_before':store_state(before),'entry':entry,'input_sha256':body_hash(large),'input_bytes':len(large)})

    for endpoint in ('begin','part','commit'):
        for length_header in ('absent','underreported','actual'):
            for size,tail in [(LIMIT,False),(LIMIT+1,False),(LIMIT+1,True)]:
                method,path,value,upload_id=prepared(endpoint)
                if endpoint=='part':body=b'x'*size
                else:
                    encoded=json.dumps(value,separators=(',',':')).encode();assert len(encoded)<size;body=encoded+b' '*(size-len(encoded))
                offered=size+(4*1024*1024 if tail else 0);headers={'content-type':'application/octet-stream' if endpoint=='part' else 'application/json'}
                if auth:headers['authorization']=auth
                if length_header!='absent':headers['content-length']=str(1 if length_header=='underreported' else offered)
                complete_body=body+(b' '*(4*1024*1024) if tail else b'')
                if endpoint=='part':headers['x-chunk-sha256']=body_hash(complete_body)
                before=state(creator);calls=[];name='part' if endpoint=='part' else endpoint;original=getattr(ManagedDocumentUploads,name)
                def invoked(self,*args,**kwargs):
                    calls.append({'method':name,'raw_bytes':len(args[2]) if name=='part' else None})
                    return original(self,*args,**kwargs)
                with monkeypatch.context() as m:
                    m.setattr(ManagedDocumentUploads,name,invoked)
                    actual=actual_asgi_request(app,method,creator.prefix+path,body,headers,tail=tail)
                settle(creator);after=state(creator)
                keep('http-bodies/'+body_hash(complete_body)+'.bin.gz',gzip.compress(complete_body,mtime=0))
                expected=413 if size>LIMIT else (400 if endpoint=='part' else 200)
                row={'owner':owner,'endpoint':endpoint,'length_header':length_header,'actual_header_length':headers.get('content-length'),'body_bytes':len(body),'body_sha256':body_hash(body),'full_offered_sha256':body_hash(complete_body),'tail':tail,'expected_status':expected,'actual':actual,'domain_calls':calls,'state_unchanged':before==after,'before':store_state(before),'after':store_state(after)};observations.append(row);observe('http-body-budget',row)
                if actual['status']!=expected:errors.append({'endpoint':endpoint,'length_header':length_header,'size':size,'tail':tail,'actual_status':actual['status'],'expected':expected})
                if size>LIMIT:
                    if calls or before!=after:errors.append({'endpoint':endpoint,'overlimit_reached_domain_or_mutated':True,'calls':calls})
                    if actual['consumed_bytes']!=LIMIT+1 or (tail and actual['consumed_bytes']>=actual['offered_bytes']):errors.append({'endpoint':endpoint,'not_bounded_stream':actual})
                else:
                    assert len(calls)==1 and actual['consumed_bytes']==size
                    if endpoint=='part':assert before==after and calls[0]['raw_bytes']==LIMIT
                if size>LIMIT and actual['status']==413:
                    # Same rejected submission/uid resumes with ordinary bounded bytes.
                    if upload_id is None:upload_id=creator.request('POST','/documents/uploads',value).json()['upload_id']
                    recovery=complete_upload(upload_id);observe('http-budget-same-upload-recovery',{'owner':owner,'endpoint':endpoint,'length_header':length_header,'tail':tail,'request_id':actual['request_id'],'recovery':recovery})
                elif size==LIMIT and endpoint=='begin':
                    assert actual['response']['upload_id'] and actual['response']['block_bytes']==1024*1024
                    complete_upload(actual['response']['upload_id'])
                elif size==LIMIT and endpoint=='commit':
                    receipt=actual['response'];assert receipt['document_id'] and receipt['capture_id'] and receipt['attempt_id']
                    entry=creator.entries()[receipt['document_id']];assert entry['published_snapshot']['capture_id']==receipt['capture_id'] and entry['latest_attempt']['attempt_id']==receipt['attempt_id']
                    item={'id':entry['id'],'name':'BodyBudgetInput.docx','format':'docx','project':project,'raw':raw,'truth':input_truth,'status':'ready'};creator.read(item)
                # The pre-existing published object remains searchable/readable/exact.
                stable=creator.entries()[control['id']];assert stable==control_entry
                unchanged=creator.read(control);assert unchanged['entry']==control_entry and unchanged['raw_sha256']==body_hash(control['raw'])
    assert len(observations)==27
    assert not errors,errors
