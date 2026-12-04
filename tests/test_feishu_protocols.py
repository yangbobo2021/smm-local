"""Feishu offline stdio and Hub upload privacy with positive controls."""
import asyncio
import json
import os
import sys
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from smm_local.core import Archive
from smm_local.feishu import Feishu
from smm_local import federation
from feishu_fixture import Rig
from test_005_contracts import pair, add_local, connect, bodies


def test_feishu_never_uploads_with_ordinary_positive_control(pair, tmp_path):
    rig=Rig(pair.local,tmp_path/'feishu-config');rig.configure();rig.choose('group-a','human-dm');assert rig.sync(full=True)['status']=='complete'
    add_local(pair,'positive-control','ordinary','ordinaryuploaduniquepositive')
    connect(pair);federation.choose_upload(pair.local,'all',[]);federation.push_pending(pair.local)
    assert bodies(pair.remote)==['ordinaryuploaduniquepositive']
    wire=json.dumps(pair.calls,ensure_ascii=False)
    for private in ['oakrootunique','私人依据','fixture-user','group-a','human-dm','root-a','reply-a1']:
        assert private not in wire
    assert any(route=='/upload' for route,_ in pair.calls)
    result=federation.search_archive(pair.local,'oakrootunique',limit=50)
    matches=[m for h in result['results'] for m in h['matched_messages']]
    assert [m['feishu']['message_id'] for m in matches]==['root-a']
    assert federation.read_archive(pair.local,reference=matches[0]['reference'])['messages'][0]['text']=='群聊橡树 原始约定 oakrootunique'


def test_feishu_stdio_reads_exact_text_context_and_removed_eligibility(tmp_path):
    db=Archive(tmp_path/'stdio.sqlite3');rig=Rig(db,tmp_path/'config');rig.configure();sources=rig.choose('group-a','human-dm');assert rig.sync(full=True)['status']=='complete'
    # Any accidental CLI read now fails: saved reads must stay offline.
    with db.connect() as con:
        row=con.execute('SELECT payload FROM feishu_configuration').fetchone();config=json.loads(row[0]);config['cli']=str(tmp_path/'does-not-exist')
        con.execute('UPDATE feishu_configuration SET payload=?',(json.dumps(config),))
    async def scenario():
        params=StdioServerParameters(command=sys.executable,args=['-m','smm_local.mcp_server','--db',str(db.db_path)],env={**os.environ,'PYTHONPATH':os.path.abspath('src'),'PYTHONUTF8':'1'})
        with (tmp_path/'stdio.stderr').open('w',encoding='utf-8') as stderr:
            async with stdio_client(params,errlog=stderr) as (reader,writer):
                async with ClientSession(reader,writer) as session:
                    await session.initialize()
                    tools={t.name:t for t in (await session.list_tools()).tools}
                    assert {'list_feishu_sources','read_feishu_context'} <= tools.keys()
                    assert all(tools[n].annotations.readOnlyHint for n in ['list_feishu_sources','read_feishu_context'])
                    async def call(name,body):
                        response=await session.call_tool(name,body)
                        assert not response.isError,response
                        return json.loads(response.content[0].text)
                    state=await call('list_feishu_sources',{})
                    assert {s['chat_id'] for s in state['sources']}=={'group-a','human-dm'}
                    result=await call('search_conversations',{'query':'oakrootunique','local':True,'scope':'project','project_id':state['project']['id']})
                    matches=[m for h in result['results'] for m in h['matched_messages']]
                    assert [m['feishu']['message_id'] for m in matches]==['root-a']
                    ref=matches[0]['reference'];text=await call('read_conversation',{'reference':ref})
                    assert text['messages'][0]['text']=='群聊橡树 原始约定 oakrootunique'
                    context=await call('read_feishu_context',{'reference':ref,'limit':2})
                    assert [m['feishu']['message_id'] for m in context['messages']]==['reply-a1','reply-a2']
                    tail=await call('read_feishu_context',{'reference':ref,'limit':2,'page_token':context['next_page_token']})
                    assert [m['feishu']['message_id'] for m in tail['messages']]==['reply-a3']
                    Feishu(db).remove(sources[0]['id'])
                    response=await session.call_tool('read_conversation',{'reference':ref});assert response.isError
                    response=await session.call_tool('read_feishu_context',{'reference':ref});assert response.isError
                    assert (await call('search_conversations',{'query':'oakrootunique','local':True}))['results']==[]
    asyncio.run(scenario())
