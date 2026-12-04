"""Saved cloud knowledge through real stdio and ordinary document routing."""
import asyncio
import json
import os
from pathlib import Path
import sys
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from smm_local.core import Archive
from smm_local.feishu_knowledge import Knowledge
from smm_local.feishu_knowledge_jobs import KnowledgeJobs
from smm_local.document_search import search, read
from feishu_knowledge_fixture import KnowledgeRig


def prepared(tmp_path):
    rig=KnowledgeRig(Archive(tmp_path/'protocol.sqlite3'),tmp_path/'profile')
    rig.configure();source=rig.choose('group-a')[0];rig.sync(full=True)
    knowledge=Knowledge(rig.db,rig.manager)
    with rig.db.connect() as con:control=knowledge.controls(con,knowledge.source(con,source['id']))
    knowledge.set_policy(source['id'],True,**control)
    with rig.db.connect() as con:control=knowledge.controls(con,knowledge.source(con,source['id']))
    knowledge.start('materials',source['id'],**control);KnowledgeJobs(rig.db,rig.manager).run_pending(once=True)
    assert knowledge.materials()['tasks'][0]['status']=='complete'
    return rig,knowledge,source


def test_cloud_document_provider_range_text_table_and_no_fake_original(tmp_path):
    rig,k,source=prepared(tmp_path);rig.forbid=True
    unrelated=rig.db.create_project('unrelated')['id'];linked=rig.db.create_project('linked')['id']
    rig.db.link_projects(linked,rig.manager.project()['id'])
    for query,kind,expected in [('docxcellunique','docx','表内原文 docxcellunique'),('sheetendunique','sheets','末页末列 sheetendunique\n第二行'),('bitableendunique','bitable','多维表末页 bitableendunique')]:
        assert search(rig.db,query,scope='project',project_id=unrelated,local=True)['results']==[]
        hit=search(rig.db,query,scope='project',project_id=linked,local=True)['results'][0]
        assert hit['format']=='feishu_'+kind and hit['source_ids']==[source['id']]
        body=read(rig.db,hit['reference']);assert body['text'].startswith(expected)
        assert body['original_available'] is False and body['start_line']>=1
        info=read(rig.db,hit['reference'],view='original-info');assert info['available'] is False
        table=read(rig.db,hit['reference'],view='table')
        assert table['cells'][0]['text']==expected
        assert table['cells'][0]['location']['resource_id']==hit['id']


def test_real_stdio_cloud_knowledge_and_document_tools_offline(tmp_path):
    rig,k,source=prepared(tmp_path)
    with rig.db.connect() as con:
        cfg=json.loads(con.execute('SELECT payload FROM feishu_configuration').fetchone()[0]);cfg['cli']=str(tmp_path/'network-prohibited')
        con.execute('UPDATE feishu_configuration SET payload=?',(json.dumps(cfg),))
    async def scenario():
        params=StdioServerParameters(command=sys.executable,args=['-m','smm_local.mcp_server','--db',str(rig.db.db_path)],env={**os.environ,'PYTHONPATH':str(Path('src').resolve()),'PYTHONUTF8':'1'})
        with (tmp_path/'stdio.stderr').open('w',encoding='utf-8') as err:
            async with stdio_client(params,errlog=err) as (reader,writer):
                async with ClientSession(reader,writer) as session:
                    await session.initialize();tools={t.name:t for t in (await session.list_tools()).tools}
                    for name in ['search_feishu_knowledge','read_feishu_knowledge','list_feishu_materials']:
                        assert tools[name].annotations.readOnlyHint is True
                    assert 'refresh_feishu_materials' not in tools
                    async def call(name,body):
                        response=await session.call_tool(name,body);assert not response.isError,response
                        return json.loads(response.content[0].text)
                    state=await call('list_feishu_materials',{'source_id':source['id']})
                    assert {r['type'] for r in state['resources']}=={'docx','sheets','bitable'}
                    for query,kind,expected in [('docxcellunique','docx','表内原文 docxcellunique'),('sheetendunique','sheets','末页末列 sheetendunique\n第二行'),('bitableendunique','bitable','多维表末页 bitableendunique')]:
                        result=await call('search_feishu_knowledge',{'query':query,'local':True});assert len(result['results'])==1
                        hit=result['results'][0];assert hit['type']==kind
                        body=await call('read_feishu_knowledge',{'reference':hit['reference']});assert body['text'].startswith(expected)
                        table=await call('read_feishu_knowledge',{'reference':hit['reference'],'view':'table'})
                        assert table['table']['cells'][0]['value']==expected
                        doc=await call('search_documents',{'query':query,'local':True});assert len(doc['results'])==1
                        exact=await call('read_document',{'reference':doc['results'][0]['reference']});assert exact['text'].startswith(expected)
                    rig.manager.remove(source['id'])
                    response=await session.call_tool('read_feishu_knowledge',{'reference':hit['reference']});assert response.isError
    asyncio.run(scenario())
