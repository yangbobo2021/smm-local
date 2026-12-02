"""Installed native CLI/service/stdio flow; synthetic input and independent ledger."""
import asyncio
import hashlib
import json
from pathlib import Path
import sqlite3
import time


def verify(*,root,profile,db,python,cli,py,wait,env,run):
    # The input ledger and explicit retained-ID set are independent of product
    # classification, parsing, run detection, compression and output decoding.
    def message(mid,chat,text,created,kind='text'):
        return {'message_id':mid,'chat_id':chat,'create_time':str(created),'update_time':str(created),
            'msg_type':kind,'deleted':False,'updated':False,'sender':{'id_type':'open_id','id':'sender-'+chat,'sender_type':'user'},
            'body':{'content':json.dumps({'text':text},ensure_ascii=False)}}
    chat='storage-011';created=1767283200000
    user='nativehumananchor '+('用户完整 👩🏽\u200d💻 e\u0301\n'*600)
    legacy_app='legacyappnativeanchor '+('旧机器人保持完整 '*700)+' LEGACYAPPTAIL'
    legacy_user='legacyhumannativeanchor '+('旧用户完整 '*700)
    rows=[message('legacy-user',chat,legacy_user,created),message('legacy-app',chat,legacy_app,created+10),
          message('native-user',chat,user,created+20)]
    for i in range(6):
        body=f'nativebotprefix{i} '+('机器人正文 '*100)+f' FORBIDDENTAILONLY{i}'
        if i==2:body+=' https://tenant.feishu.cn/docx/documentOne https://tenant.feishu.cn/sheets/spreadsheetOne https://tenant.feishu.cn/base/baseOne'
        row=message('native-bot-'+str(i),chat,body,created+30+i)
        row['sender']={'id':'fixture-app-'+str(i%2),'id_type':'app_id','sender_type':'app','is_agent':False};rows.append(row)
    rows[1]['sender']={'id':'fixture-legacy-app','id_type':'app_id','sender_type':'app'}
    unknown='nativeunknownanchor '+('未知完整 '*800)
    row=message('native-unknown',chat,unknown,created+50);row['sender']={};rows.append(row)
    row=message('native-system',chat,'系统已取得原始结构 '*100,created+60,kind='system');rows.append(row)
    card='原卡片标题\n原卡片正文 nativecardanchor '+('卡片真实文字 '*90)
    row=message('native-card',chat,'',created+70,kind='interactive');row['sender']={'id':'fixture-card-app','id_type':'app_id','sender_type':'app'}
    row['body']['content']=json.dumps({'schema':'2.0','header':{'title':{'tag':'plain_text','content':'原卡片标题'}},
        'body':{'elements':[{'tag':'markdown','content':card.split('\n',1)[1]}]}},ensure_ascii=False);rows.append(row)
    expected={'legacy-user':legacy_user,'legacy-app':legacy_app,'native-user':user,
        **{'native-bot-'+str(i):json.loads(rows[3+i]['body']['content'])['text'][:300] if i in {0,5} else '' for i in range(6)},
        'native-unknown':unknown,'native-system':'','native-card':card[:300]}
    (profile/'fixture-control.json').write_text(json.dumps({'storage_chat':chat,'storage_messages':rows},ensure_ascii=False),encoding='utf-8')
    directory=cli('feishu','chats','--limit','50');seen=set()
    while not any(c['chat_id']==chat for c in directory['items']):
        assert directory['has_more'] and directory['page_token'] not in seen,directory
        seen.add(directory['page_token'])
        directory=cli('feishu','chats','--limit','50','--page-token',directory['page_token'])
    source=cli('feishu','add','--chat-id',chat)
    # Seed precisely the old 009 schema identities before first new-code sync.
    seed=r'''import json,sys
from smm_local.core import Archive
p=json.loads(sys.argv[2]);d=Archive(sys.argv[1])
with d.connect() as c:
 for r in p['rows']:
  t=json.loads(r['body']['content'])['text'];created=int(r['create_time'])
  ident=c.execute("INSERT INTO messages(conversation_id,source_key,position,role,text,timestamp) VALUES(?,?,?,'speaker',?,'2026-01-02T00:00:00+08:00') RETURNING id",(p['conversation'],r['message_id'],created,t)).fetchone()[0]
  c.execute("INSERT INTO feishu_message_metadata(id,source,message_id,created_ms,updated_ms,msg_type,sender,source_state,version,raw,captured_at) VALUES(?,?,?,?,?,'text',?,'current_at_capture',?,?, '2026-01-02')",(ident,p['source'],r['message_id'],created,created,json.dumps(r['sender']), 'old-'+r['message_id'],json.dumps(r,ensure_ascii=False)))
 d._reindex(c,p['conversation'])
print(json.dumps({'seeded':2}))'''
    assert py('storage-old-seed',seed,str(db),json.dumps({'source':source['id'],'conversation':source['conversation_id'],'rows':rows[:2]},ensure_ascii=False))=={'seeded':2}
    wait(cli('feishu','sync','--source-id',source['id']))
    wait(cli('feishu','organize','--source-id',source['id']),True)
    cli('feishu','materials','set',source['id'],'--enabled','yes')
    wait(cli('feishu','materials','refresh','--source-id',source['id']),True)
    # General read accepts a stable local ID, separate from knowledge refs.
    def check_messages():
        messages=source_body()
        assert {m['feishu']['message_id']:m['text'] for m in messages}==expected
        assert [m['feishu']['message_id'] for m in messages]==[r['message_id'] for r in rows]
        for m in messages:
            f=m['feishu'];mid=f['message_id']
            assert f['author_type']==('unknown' if mid=='native-unknown' else 'system' if mid=='native-system' else 'app' if mid in {'legacy-app','native-card'} or mid.startswith('native-bot-') else 'user')
            assert f['retention']['legacy_protected'] is (mid in {'legacy-user','legacy-app'})
        return messages
    # The general CLI read has no local flag; routing is already explicit.
    def source_body():return cli('read',str(source['conversation_id']))['messages']
    messages=check_messages()
    generic=cli('search','legacyhumannativeanchor','--local')['results']
    user_ref=next(m['reference'] for h in generic for m in h['matched_messages'] if m.get('feishu',{}).get('message_id')=='legacy-user')
    bot_hits=cli('search','legacyappnativeanchor','--local')['results']
    bot_ref=next(m['reference'] for h in bot_hits for m in h['matched_messages'] if m.get('feishu',{}).get('message_id')=='legacy-app')
    assert cli('read','--reference',user_ref)['messages'][0]['text']==legacy_user
    def stored_queries():
        for i in range(6):assert cli('feishu','search','FORBIDDENTAILONLY'+str(i),'--local')['results']==[]
        for query,kind,text in [('docxcellunique','docx','表内原文 docxcellunique'),('sheetendunique','sheets','末页末列 sheetendunique\n第二行'),('bitableendunique','bitable','多维表末页 bitableendunique')]:
            result=cli('feishu','search',query,'--local')['results'];assert len(result)==1 and result[0]['type']==kind
            assert cli('feishu','read','--reference',result[0]['reference'])['text'].startswith(text)
    stored_queries()
    state=cli('feishu','storage','status');assert state['legacy_protected']>=2 and state['retention']['omitted']==4
    def finish(task):
        deadline=time.monotonic()+60
        while True:
            current=cli('feishu','storage','task',task['id'])
            if current['status'] in {'succeeded','failed','stopped','cleanup_pending'}:break
            assert time.monotonic()<deadline,current
            time.sleep(.05)
        assert current['status']=='succeeded',current
        assert current['cleanup_pending_bytes']==0 and current['after_space']['managed_total_bytes']>0
        return current
    preview=cli('feishu','storage','preview');assert preview['mode']=='lossless'
    task=cli('feishu','storage','optimize','--preview-token',preview['preview_token']);finish(task)
    assert cli('feishu','storage','optimize','--preview-token',preview['preview_token'])['id']==task['id']
    check_messages();stored_queries()
    assert cli('read','--reference',user_ref)['messages'][0]['text']==legacy_user
    assert cli('read','--reference',bot_ref)['messages'][0]['text']==legacy_app
    # Existing-service HTTP is a second public entry, with its own accepted token.
    preview=cli('feishu','storage','preview','--apply-retention');assert preview['mode']=='retention'
    posted=py('storage-http-optimize','import json,sys;from smm_local.core import Archive;from smm_local.service import ensure_service,_request;d=Archive(sys.argv[1]);print(json.dumps(_request(ensure_service(d,sync_on_start=False),"/api/feishu/storage/optimize",method="POST",data={"preview_token":sys.argv[2]})))',str(db),preview['preview_token'])
    finish(posted);expected['legacy-app']=legacy_app[:300]
    after=source_body();assert {m['feishu']['message_id']:m['text'] for m in after}==expected
    assert cli('read','--reference',user_ref)['messages'][0]['text']==legacy_user
    stale=py('storage-old-bot-rejected','import json,sys;from smm_local.core import Archive;from smm_local import references;d=Archive(sys.argv[1])\ntry:references.read(d,sys.argv[2])\nexcept ValueError as e:print(json.dumps({"error":str(e)},ensure_ascii=False))\nelse:raise AssertionError("old bot citation remained readable")',str(db),bot_ref)
    assert '保留规则' in stale['error']
    stored_queries()
    audit=(profile/'calls.jsonl').read_bytes()
    (profile/'fixture-control.json').write_text('{"deny_cli":true}',encoding='utf-8')
    async def stdio():
        from mcp import ClientSession,StdioServerParameters
        from mcp.client.stdio import stdio_client
        params=StdioServerParameters(command=str(python),args=['-I','-X','utf8','-m','smm_local.mcp_server','--db',str(db)],env=env)
        with (root/'storage-mcp.stderr').open('w',encoding='utf-8') as error:
            async with stdio_client(params,errlog=error) as (reader,writer):
                async with ClientSession(reader,writer) as session:
                    await session.initialize()
                    async def call(name,args):
                        r=await session.call_tool(name,args);assert not r.isError,r
                        return json.loads(r.content[0].text)
                    state=await call('get_feishu_storage_status',{});assert state['retention']['omitted']==4
                    for query,body in [('nativehumananchor',user),('nativeunknownanchor',unknown),('nativecardanchor',card[:300])]:
                        hits=(await call('search_feishu_knowledge',{'query':query,'local':True}))['results'];assert len(hits)==1
                        data=await call('read_feishu_knowledge',{'reference':hits[0]['reference'],'limit':50})
                        if data['previous_page_token']:data=await call('read_feishu_knowledge',{'reference':hits[0]['reference'],'limit':50,'page_token':data['previous_page_token']})
                        assert body in [m['text'] for m in data['messages']]
    asyncio.run(stdio());assert (profile/'calls.jsonl').read_bytes()==audit
    (root/'storage-ledger.json').write_text(json.dumps({'source':source['id'],'expected':expected,'messages':after,'user_reference':user_ref,'rejected_bot_reference':bot_ref,'tasks':[task['id'],posted['id']]},ensure_ascii=False,indent=2),encoding='utf-8')
    return ['storage_four_classes','storage_old_identity_protection','storage_card_native_get_list','storage_run_first_last',
        'storage_native_cli_preview_task','storage_actual_http_optimize','storage_lossless_old_refs','storage_explicit_retention_old_quote',
        'storage_saved_materials_after_clipping','storage_actual_stdio_retained_body','storage_no_upstream_on_reads']
