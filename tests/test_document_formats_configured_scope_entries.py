"""Configured project scopes cross real CLI/stdio/Web parameter bridges."""
import asyncio
import json
import os
from pathlib import Path
import subprocess
import sys
import pytest

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from smm_hub.projects import HubProjects
from smm_local import references

from document_helpers import observe
from document_formats_managed_empty_fixture import blank_original
from document_formats_web_helpers import Browser
from test_document_formats_federated_ranking import sha
from test_document_formats_management import Creator
from test_document_formats_processed_crash import NetworkWorld
from test_document_formats_retry import cli, keep, child_source_guard
from test_document_formats_source_result_budget import single_cell
from test_document_formats_upload_restart import Server

pytestmark=pytest.mark.skipif(not os.environ.get('PLAYWRIGHT_BROWSERS_PATH'),reason='requires explicitly prepared Chromium; skipped is not CLI/stdio/Web acceptance')

def test_configured_scope_bridges_and_blank_stdio_original_references(tmp_path,monkeypatch):
    hub=Server(tmp_path/'hub','hub');hub.db=hub.root/'smm-hub.sqlite3'
    local=Server(tmp_path/'local-web','local');items=[];blanks=[]
    try:
        hub.start();w=NetworkWorld(hub,tmp_path/'sender');a=w.project('scope A');c=w.project('scope C')
        for project,label in ((a,'A'),(c,'C')):
            for suffix in ('alpha','beta'):
                text='entryscopeneedle '+label+' '+suffix;raw=single_cell(text,False)
                path=w.local.file(label+'-'+suffix+'.docx',raw=raw);source=w.local.add(path,[project]);w.local.refresh(source)
                row,=w.local.files(source);assert row['latest_attempt']['status']=='ready'
                items.append({'group':label,'raw':raw,'text':text,'path':path,'row':row,
                    'origin':{'device_id':w.device,'archive_id':w.archive,'document_id':row['id']}})
        for format in ('docx','xlsx'):
            raw=blank_original(format,'BLANKSTDIO'+format);path=w.local.file('blank.'+format,raw=raw)
            source=w.local.add(path,[a]);w.local.refresh(source);row,=w.local.files(source)
            assert row['latest_attempt']['status']=='empty-success' and row['text_length']==0 and row['original_reference']
            blanks.append({'format':format,'raw':raw,'path':path,'row':row,'origin':{'device_id':w.device,'archive_id':w.archive,'document_id':row['id']}})
        assert not w.sync()['pending'];actor=Creator(w,'hub');b=actor.projects[0]
        for suffix in ('alpha','beta'):
            text='entryscopeneedle B '+suffix;raw=single_cell(text,False)
            _,_,row=actor.upload({'name':'B-'+suffix+'.docx','project':b},raw)
            assert row['latest_attempt']['status']=='ready'
            items.append({'group':'B','raw':raw,'text':text,'path':Path(row['path']),'row':row,
                'origin':{'device_id':w.context()['hub_id'],'archive_id':references.material(w.pair.remote)[0],'document_id':row['id']}})
        graph=HubProjects(w.pair.remote);ha=w.hub_project_for(a);hc=w.hub_project_for(c)
        graph.link(ha['id'],b['id']);graph.link(b['id'],hc['id'])
        assert len({tuple(i['origin'].values()) for i in items})==6
        for item in items+blanks:
            keep('entry-scope/inputs/'+sha(item['raw']),item['raw']);item['path'].unlink()
        local.db=w.pair.local.db_path;local.start(deny=[i['path'] for i in items+blanks])
        cases=[('default-all',{},'ABC'),('local-all',{'local':True},'AC'),
               ('default-A',{'scope':'project','project_id':a},'AB'),
               ('local-A',{'scope':'project','project_id':a,'local':True},'A'),
               ('hub-root-B',{'scope':'project','hub_project_id':b['id']},'ABC'),
               ('default-C',{'scope':'project','project_id':c},'BC')]
        known={tuple(i['origin'][k] for k in ('device_id','archive_id','document_id')):i for i in items}
        def verify(value,groups,label):
            hits=value['results'];expected={key for key,i in known.items() if i['group'] in groups}
            actual=[tuple(h['origin'][k] for k in ('device_id','archive_id','document_id')) for h in hits]
            assert len(actual)==len(set(actual))==len(expected) and set(actual)==expected,(label,actual,expected)
            for hit,key in zip(hits,actual,strict=True):
                item=known[key];assert hit['version']==hit['processing_version']==1
                assert hit['sha256']==sha(item['raw']) and hit['text']==item['text'] and hit['text_sha256']==sha(item['text'].encode())
            observe('configured-entry-scope',{'entry':label,'expected_origins':sorted(expected),'response':value})
        def arguments(options):
            args=['search','entryscopeneedle','--limit','50']
            for key,value in options.items():
                args+=['--'+key.replace('_','-')]+([] if value is True else [str(value)])
            return args
        log=child_source_guard(tmp_path,[i['path'] for i in items+blanks],monkeypatch)
        control=subprocess.run([sys.executable,'-c','from pathlib import Path;import sys;Path(sys.argv[1]).read_bytes()',str(items[0]['path'])],capture_output=True,env=dict(os.environ),timeout=10)
        assert control.returncode!=0 and b'forbidden original source read' in control.stderr
        baseline=log.read_bytes()
        for label,options,groups in cases:verify(cli(w.local,*arguments(options)),groups,'CLI-'+label)
        async def stdio():
            params=StdioServerParameters(command=sys.executable,args=['-B','-X','utf8','-m','smm_local.mcp_server','--db',str(w.pair.local.db_path)],env=dict(os.environ))
            stderr=tmp_path/'stdio.stderr'
            with stderr.open('w',encoding='utf-8') as errors:
                async with stdio_client(params,errlog=errors) as (reader,writer):
                    async with ClientSession(reader,writer) as session:
                        await session.initialize()
                        async def call(name,body):
                            response=await session.call_tool(name,body);observe('entry-scope-stdio',{'name':name,'input':body,'response':response.model_dump(mode='json')})
                            assert not response.isError and len(response.content)==1 and response.content[0].type=='text'
                            return json.loads(response.content[0].text)
                        for label,options,groups in cases:
                            verify(await call('search_documents',{'query':'entryscopeneedle','limit':50,**options}),groups,'stdio-'+label)
                        for item in blanks:
                            reference=item['row']['original_reference']
                            info=await call('read_document',{'reference':reference,'view':'original-info'})
                            assert info['origin']==item['origin'] and info['version']==info['processing_version']==1
                            assert info['available'] and info['sha256']==sha(item['raw']) and info['bytes']==len(item['raw'])
                            assert info['format']==item['format']
                            target=tmp_path/('stdio-blank-'+item['row']['id'])
                            receipt=cli(w.local,'read','--reference',reference,'--original-output',target)
                            assert receipt['sha256']==sha(item['raw']) and target.read_bytes()==item['raw']
                            keep('entry-scope/downloads/'+sha(item['raw']),target.read_bytes())
            keep('entry-scope/stdio.stderr',stderr.read_bytes())
        asyncio.run(stdio())
        evidence=Path(os.environ.get('ACCEPTANCE_EVIDENCE_DIR',str(tmp_path)))/'entry-scope-web';evidence.mkdir()
        from playwright.sync_api import expect
        with Browser(local,evidence) as web:
            expect(web.page.locator('#doc-archive-mode')).to_have_value('combined')
            for label,options,groups in cases:
                web.page.locator('#doc-archive-mode').select_option('local' if options.get('local') else 'combined')
                web.page.locator('#doc-scope').select_option(options.get('scope','all'))
                if 'hub_project_id' in options:
                    web.page.locator('#doc-root-kind').select_option('hub')
                    web.page.locator('#doc-hub-project').select_option(str(options['hub_project_id']))
                elif 'project_id' in options:
                    web.page.locator('#doc-root-kind').select_option('local');web.project({'id':options['project_id']})
                web.page.locator('#doc-limit').select_option('50');web.page.locator('#doc-query').fill('entryscopeneedle')
                value=(web.search({'id':a},'entryscopeneedle',archive_mode='combined') if label=='default-A'
                       else web.action(None,web.page.locator('#doc-search-submit').click,'/documents/search'))
                verify(value,groups,'Web-'+label)
                expect(web.page.locator('#doc-results .result')).to_have_count(2*len(groups))
                assert set(web.page.locator('#doc-results .result pre').all_text_contents())=={i['text'] for i in items if i['group'] in groups}
                web.screenshot(label)
            observe('configured-scope-web-events',{'events':web.events,'errors':web.errors,'unexpected':web.unexpected})
            assert not web.errors and not web.unexpected
        assert log.read_bytes()==baseline
    finally:
        try:local.stop()
        finally:hub.stop()
