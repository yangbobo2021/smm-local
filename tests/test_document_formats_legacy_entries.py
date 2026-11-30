"""Supplement G11 with real CLI/stdio/browser reads of the SAME migrated refs.

Historical source bundles/driver remain unchanged. Existing four migration and
fenced-restore runs remain required; these two runs supplement normal old-ref
entry parity before and after actual FTS rebuild/restart, not restore behavior.
"""
from contextlib import contextmanager
import asyncio, base64, hashlib, json, os
from pathlib import Path
import subprocess, sys, socket, time
from uuid import uuid4
import httpx, psutil
from types import SimpleNamespace
import pytest
from test_document_formats_legacy_migration import Run, ROOT, keep, record
from test_document_formats_upload_restart import Server
from document_formats_web_helpers import Browser
from document_formats_exit_observer import waiting_for_owned_exit

CHILD=Path(__file__).with_name('document_formats_legacy_entry_runtime.py')
pytestmark=pytest.mark.skipif(not os.environ.get('PLAYWRIGHT_BROWSERS_PATH'),reason='requires actual prepared Chromium, not browser/platform proof when skipped')


def assert_metadata(actual, item):
    assert actual['origin']==item['expected_origin']
    assert actual['id']==item['read']['id']
    assert actual['version']==item['hit']['version']
    assert actual['sha256']==item['raw_sha256']
    assert actual['text_sha256']==hashlib.sha256(item['text'].encode()).hexdigest()
    assert actual['text_length']==len(item['text'])
    if 'source_ids' in item['read']:assert actual['source_ids']==item['read']['source_ids']


def assert_text(actual, item, *, start=0, end=None):
    assert_metadata(actual,item)
    end=len(item['text']) if end is None else end
    text=item['text']
    assert actual['text']==text[start:end]
    assert actual['id']==item['read']['id']
    assert actual['version']==item['hit']['version']
    assert actual['sha256']==item['raw_sha256']
    assert actual['text_sha256']==hashlib.sha256(text.encode()).hexdigest()
    assert (actual['start'],actual['end'])==(start,end)
    assert actual['start_line']==1+text.count('\n',0,start)
    assert actual['end_line']==1+text.count('\n',0,max(start,end-1))
    for field in ('origin','source_ids'):
        if field in item['read']:assert actual[field]==item['read'][field]


class Entries:
    def __init__(self,run,label):
        self.run=run;self.label=label;self.number=0;self.out=run.root/('entries-'+label);self.out.mkdir()
        self.oracle=json.loads((run.state/'legacy-oracle.json').read_text(encoding='utf-8'))
        self.env=dict(run.env)
        # Historical archives already point to their own now-empty Agent roots.
        # Preserve those settings rather than using a Web fixture that resets them.
        for item in [*self.oracle['local_records'],*self.oracle['hub_records'],*self.oracle['combined']]:
            item['expected_origin']=self.expected_origin(item)
    def argv(self,module,args):
        self.number+=1;log=self.out/(str(self.number)+'-audit.jsonl')
        return [sys.executable,'-I','-X','utf8','-B',str(CHILD),str(ROOT),str(self.run.state/'legacy-oracle.json'),str(log),module,*map(str,args)],log
    def cli(self,owner,*args,code=0):
        prefix=['hub','--state-dir',self.run.state/'hub'] if owner=='hub' else ['--db',self.run.state/'local/archive.sqlite3']
        argv,log=self.argv('smm_hub.cli' if owner=='hub' else 'smm_local.cli',[*prefix,*args]);p=subprocess.run(argv,env=self.env,cwd=self.run.root,capture_output=True,timeout=45)
        keep('entries/'+self.label+'/'+str(self.number)+'.stdout',p.stdout);keep('entries/'+self.label+'/'+str(self.number)+'.stderr',p.stderr)
        record('entries-'+self.label+'-cli-'+str(self.number),{'argv':argv,'returncode':p.returncode,'stdout_base64':base64.b64encode(p.stdout).decode(),'stderr_base64':base64.b64encode(p.stderr).decode()})
        self.audit(log);assert p.returncode==code,(argv,p.stderr)
        return json.loads(p.stdout) if code==0 else p
    def audit(self,log):
        rows=[json.loads(line) for line in log.read_text(encoding='utf-8').splitlines()];keep('entries/'+self.label+'/'+log.name,log.read_bytes())
        split=next(i for i,x in enumerate(rows) if x['kind']=='controls-complete')
        assert {x['kind'] for x in rows[:split] if x['kind'].startswith('denied-')}=={'denied-source-read','denied-processing-import','denied-network'}
        assert not [x for x in rows[split+1:] if x['kind'].startswith('denied-')]
        assert all(x['allowed'] for x in rows[split+1:] if x['kind']=='network-observation')
        assert rows[-1]['kind']=='entry-finished' and rows[-1]['utf8_mode']==1
    @contextmanager
    def local_web(self):
        with socket.socket() as port:port.bind(('127.0.0.1',0));number=port.getsockname()[1]
        nonce=uuid4().hex;database=str(self.run.state/'local/archive.sqlite3')
        argv,log=self.argv('legacy-local-web',[database,number,nonce])
        stdout=self.out/'local-web.stdout';stderr=self.out/'local-web.stderr'
        out=stdout.open('wb');err=stderr.open('wb');child=subprocess.Popen(argv,env=self.env,cwd=self.run.root,stdout=out,stderr=err)
        members=[];identity=None
        try:
            until=time.monotonic()+20
            with httpx.Client(trust_env=False,timeout=.5) as client:
                while True:
                    assert child.poll() is None,stderr.read_bytes()
                    try:
                        response=client.get('http://127.0.0.1:'+str(number)+'/__legacy_entry_identity')
                        if response.status_code==200:
                            identity=response.json();break
                    except httpx.TransportError:pass
                    assert time.monotonic()<until
                    time.sleep(.03)
            parent=psutil.Process(child.pid);live=[parent,*parent.children(recursive=True)]
            assert any(p.pid==identity['pid'] and p.create_time()==identity['created'] for p in live)
            assert identity['database']==database and identity['nonce']==nonce
            assert identity['argv'][1:]==argv[1:]
            assert Path(identity['argv'][0]).resolve() in {Path(sys.executable).resolve(),Path(getattr(sys,'_base_executable',sys.executable)).resolve(),Path(psutil.Process().exe()).resolve()}
            assert Path(identity['executable']).resolve() in {Path(sys.executable).resolve(),Path(getattr(sys,'_base_executable',sys.executable)).resolve(),Path(psutil.Process().exe()).resolve()}
            members=[{'pid':p.pid,'created':p.create_time(),'argv':p.cmdline(),'exe':p.exe()} for p in live]
            assert any(p['pid']==identity['pid'] and p['created']==identity['created'] for p in members)
            record('entries-'+self.label+'-local-web-start',{**identity,'enrolled_members':members})
            with httpx.Client(trust_env=False,timeout=5) as client:
                denied=client.post('http://127.0.0.1:'+str(number)+'/__legacy_entry_shutdown',json={'nonce':'incorrect-'+nonce})
                assert denied.status_code==403
                assert client.get('http://127.0.0.1:'+str(number)+'/__legacy_entry_identity').json()==identity
            record('entries-'+self.label+'-local-web-shutdown-control',{'wrong_nonce_status':denied.status_code,'still_serving':True})
            yield SimpleNamespace(owner='local',port=number,prefix='/api',token=None)
        finally:
            forced=False;stop_error=None;shutdown=None;cleanup_errors=[]
            deadline=time.monotonic()+15
            def enroll_live():
                # Union into startup identities; an exited launcher cannot erase
                # a previously verified serving worker from the exit obligation.
                if child.poll() is not None:return
                parent=psutil.Process(child.pid)
                for process in [parent,*parent.children(recursive=True)]:
                    stamp={'pid':process.pid,'created':process.create_time(),
                           'argv':process.cmdline(),'exe':process.exe()}
                    if not any((x['pid'],x['created'])==(stamp['pid'],stamp['created']) for x in members):members.append(stamp)
            try:
                enroll_live()
                assert identity is not None,'Cannot gracefully stop an unverified test listener'
                assert any(x['pid']==identity['pid'] and x['created']==identity['created'] for x in members)
                with httpx.Client(trust_env=False,timeout=5) as client:
                    response=client.post('http://127.0.0.1:'+str(number)+'/__legacy_entry_shutdown',json={'nonce':nonce})
                shutdown={'status':response.status_code,'body':response.json()}
                assert shutdown=={'status':200,'body':identity}
                child.wait(timeout=max(.01,deadline-time.monotonic()))
                while any(waiting_for_owned_exit(item) for item in members):
                    assert time.monotonic()<deadline,'Owned test worker did not exit before the shutdown deadline'
                    time.sleep(.03)
            except BaseException as error:
                # Forced cleanup is a failed attempt. Preserve its receipt even
                # if enumeration, signaling, or the second wait also fails.
                forced=True;stop_error=repr(error)
                try:enroll_live()
                except BaseException as failure:cleanup_errors.append({'operation':'enroll','error':repr(failure)})
                for item in reversed(members):
                    try:
                        actual=psutil.Process(item['pid'])
                        assert actual.create_time()==item['created'] and actual.cmdline()==item['argv'] and actual.exe()==item['exe'],'Cleanup process identity changed'
                        actual.kill()
                    except psutil.NoSuchProcess:pass
                    except BaseException as failure:cleanup_errors.append({'operation':'kill','pid':item['pid'],'error':repr(failure)})
                try:child.wait(timeout=15)
                except BaseException as failure:cleanup_errors.append({'operation':'wait','error':repr(failure)})
            finally:
                out.close();err.close()
                remaining=[]
                for item in members:
                    try:
                        if waiting_for_owned_exit(item):remaining.append(item)
                    except BaseException as failure:
                        remaining.append({**item,'observation_error':repr(failure)})
                reachable=True
                try:
                    with socket.socket() as port:port.settimeout(.5);reachable=port.connect_ex(('127.0.0.1',number))==0
                except BaseException as failure:cleanup_errors.append({'operation':'port','error':repr(failure)})
                record('entries-'+self.label+'-local-web-stop',{'identity':identity,'members':members,'exit':child.returncode,'remaining':remaining,'listener_open':reachable,'forced':forced,'stop_error':stop_error,'cleanup_errors':cleanup_errors,'shutdown':shutdown})
                keep('entries/'+self.label+'/local-web.stdout',stdout.read_bytes());keep('entries/'+self.label+'/local-web.stderr',stderr.read_bytes())
            assert members and shutdown=={'status':200,'body':identity} and not forced and stop_error is None and not cleanup_errors and child.returncode==0 and not remaining and not reachable
            self.audit(log)

    def expected_origin(self,item):
        if 'origin' in item['hit']:return item['hit']['origin']
        rows=self.oracle['semantic']['local']['settings']['rows']
        archive=json.loads(next(row['value'] for row in rows if row['key']=='archive:identity'))
        return {'device_id':self.oracle['config']['device_id'],'archive_id':archive,'document_id':item['hit']['id']}

    def commands(self):
        for owner,items in [('local',self.oracle['local_records']),('hub',self.oracle['hub_records'])]:
            for item in items:
                found=self.cli(owner,'documents','search',item['query'],'--limit',50,*(['--local','--scope','project','--project-id',item['project']['id']] if owner=='local' else []))
                matches=[h for h in found['results'] if h.get('origin')==self.expected_origin(item) and h['id']==item['hit']['id']]
                assert len(matches)==1 and matches[0]['version']==item['hit']['version'] and matches[0]['sha256']==item['raw_sha256']
                ref=item['hit']['reference'];value=self.cli(owner,'documents','read','--reference',ref,'--start',0,'--end',len(item['text']));assert_text(value,item)
                offset=item['text'].index('Ω');part=self.cli(owner,'documents','read','--reference',ref,'--start',offset,'--end',offset+1);assert_text(part,item,start=offset,end=offset+1)
                info=self.cli(owner,'documents','read','--reference',ref,'--view','original-info');assert info['available'] is False and info['reason']=='legacy_original_not_captured';assert_metadata(info,item)
                dest=self.out/('must-not-be-created-'+str(self.number));self.cli(owner,'documents','read','--reference',ref,'--original-output',dest,code=2);assert not dest.exists()
        for item in self.oracle['conversations']:
            value=self.cli('local','read','--reference',item['hit']['reference']);assert value['messages']==item['read']['messages'] and value['id']==item['read']['id']
    async def mcp(self):
        from mcp import ClientSession,StdioServerParameters
        from mcp.client.stdio import stdio_client
        argv,log=self.argv('smm_local.mcp_server',['--db',self.run.state/'local/archive.sqlite3']);calls=[]
        errors=(self.out/'mcp.stderr').open('w',encoding='utf-8')
        try:
            async with stdio_client(StdioServerParameters(command=argv[0],args=argv[1:],env=self.env,cwd=str(self.run.root)),errlog=errors) as (incoming,outgoing):
                async with ClientSession(incoming,outgoing) as session:
                    await session.initialize()
                    async def call(name,args):
                        result=await session.call_tool(name,args);raw=result.model_dump(mode='json');calls.append({'name':name,'arguments':args,'response':raw});record('entries-'+self.label+'-mcp',calls);assert not result.isError
                        return json.loads(next(x.text for x in result.content if x.type=='text'))
                    # Old own refs and genuinely federated old refs retain their
                    # different origin/archive identity. No freshly issued ref substitutes.
                    for item in [*self.oracle['local_records'],*self.oracle['combined']]:
                        found=await call('search_documents',{'query':item['query'],'limit':50,**({'local':True,'scope':'project','project_id':item['project']['id']} if item in self.oracle['local_records'] else {})})
                        matches=[h for h in found['results'] if h.get('origin')==self.expected_origin(item) and h['id']==item['hit']['id']]
                        assert len(matches)==1 and matches[0]['version']==item['hit']['version'] and matches[0]['sha256']==item['raw_sha256']
                        ref=item['hit']['reference'];value=await call('read_document',{'reference':ref,'start':0,'end':len(item['text'])});assert_text(value,item)
                        at=item['text'].index('Ω');assert_text(await call('read_document',{'reference':ref,'start':at,'end':at+1}),item,start=at,end=at+1)
                        info=await call('read_document',{'reference':ref,'view':'original-info'});assert info['available'] is False and info['reason']=='legacy_original_not_captured';assert_metadata(info,item)
                    for item in [*self.oracle['conversations'],*self.oracle['hub_conversations']]:
                        value=await call('read_conversation',{'reference':item['hit']['reference']})
                        assert value['id']==item['read']['id'] and len(value['messages'])==len(item['read']['messages'])
                        for actual,expected in zip(value['messages'],item['read']['messages']):
                            assert {k:v for k,v in actual.items() if k!='reference'}=={k:v for k,v in expected.items() if k!='reference'}
                            if expected.get('reference'):assert actual['reference']==expected['reference']
                            else:assert actual.get('reference','').startswith('r1.')
        finally:errors.close()
        self.audit(log);keep('entries/'+self.label+'/mcp.stderr',(self.out/'mcp.stderr').read_bytes())
    def browser(self):
        from playwright.sync_api import expect
        with self.local_web() as local:
            servers=[(local,self.oracle['local_records'])]
            if self.oracle['hub_records']:
                hub=SimpleNamespace(owner='hub',port=int(self.run.url.rsplit(':',1)[1]),prefix='/v1',token=(self.run.state/'hub/hub-token').read_text(encoding='utf-8'))
                servers.append((hub,self.oracle['hub_records']))
            for server,items in servers:
                path=self.out/(server.owner+'-browser');path.mkdir()
                with Browser(server,path) as browser:
                    for item in items:
                        # Explicit project scope (including global as its own
                        # project) and returned identity must match the old oracle.
                        project=item.get('project')
                        if project is None:
                            origin=item['hit']['origin'];project_id=item['hit'].get('project_ids',[None])[0]
                            choices=browser.page.locator('#hub-project option').evaluate_all('xs=>xs.map(x=>({id:x.value,name:x.textContent}))')
                            project_id=project_id or next(int(x['id']) for x in choices if ('legacy hub own' in x['name'] if item['query']=='legacyhub' else 'legacy ordinary' in x['name']))
                            project={'id':project_id}
                        found=browser.search(project,item['query']);hits=[h for h in found['results'] if h['id']==item['hit']['id']];assert len(hits)==1 and len(found['results'])==1
                        browser.read();value=browser.text_range(0,len(item['text']));assert_text(value,item)
                        node=browser.page.locator('#doc-reader-text' if server.owner=='local' else '#hub-read-text');expect(node).to_be_visible();assert node.text_content()==item['text']
                        browser.screenshot(item['query']+'-old-text')
                        at=item['text'].index('Ω');assert_text(browser.text_range(at,at+1),item,start=at,end=at+1)
                        info=browser.info();assert info['available'] is False and info['reason']=='legacy_original_not_captured';assert_metadata(info,item)
                        # Read the actual OLD reference from the real browser
                        # context as well as the UI's current search reference.
                        body={'reference':item['hit']['reference'],'start':0,'end':len(item['text'])}
                        if server.owner=='hub':body.update(item['context'])
                        reply=browser.page.evaluate('''async p=>{const r=await fetch(p.url,{method:'POST',headers:{'Content-Type':'application/json','X-SMM-UI':'1',...(p.token?{Authorization:'Bearer '+p.token}:{})},body:JSON.stringify(p.body)});return {status:r.status,body:await r.json()}}''',{'url':server.prefix+'/documents/read','body':body,'token':getattr(server,'token',None) if server.owner=='hub' else None})
                        record('entries-'+self.label+'-browser-old-ref-'+item['query'],reply);assert reply['status']==200;assert_text(reply['body'],item)
                for file in path.iterdir():
                    if file.is_file():keep('entries/'+self.label+'/'+server.owner+'-browser/'+file.name,file.read_bytes())
    def execute(self):
        self.commands();asyncio.run(self.mcp());self.browser()


@pytest.mark.parametrize('generation',['006','007'])
def test_real_migrated_legacy_references_through_cli_stdio_and_web(tmp_path,generation):
    run=Run(tmp_path,generation)
    try:
        run.seed()
        for phase in ('migrated','restarted-rebuilt'):
            if phase=='restarted-rebuilt':run.run(ROOT,'rebuild')
            with run.server(ROOT):
                run.run(ROOT,'verify' if phase=='migrated' else 'entries-verify')
                Entries(run,phase).execute()
                run.run(ROOT,'entries-verify')
            run.snapshot('entries-'+phase)
    finally:
        for path in run.evidence.iterdir():
            if path.is_file():keep('runtime/'+path.name,path.read_bytes())
