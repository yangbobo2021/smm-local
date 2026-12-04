import argparse,asyncio,hashlib,importlib.util,importlib.metadata as meta,json,os,subprocess,sys,tempfile,zipfile,tomllib
from pathlib import Path
from mcp import ClientSession,StdioServerParameters
from mcp.client.stdio import stdio_client
parser=argparse.ArgumentParser(description="Check independently installed SMM wheels and release Skill ZIPs using synthetic data only.")
parser.add_argument('--checkout',type=Path,required=True)
mode=parser.add_mutually_exclusive_group(required=True)
mode.add_argument('--hub-python',type=Path)
mode.add_argument('--local-only',action='store_true',help='Verify Local without installing or importing Hub on this computer')
parser.add_argument('--output',type=Path,required=True)
args=parser.parse_args()
ROOT=args.checkout.resolve()
VERSION=tomllib.loads((ROOT/"pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
LOCAL=Path(sys.executable);HUB=Path(os.path.abspath(args.hub_python)) if args.hub_python else None
report={'scope':'local-only' if args.local_only else 'local-and-hub','version':VERSION,'python':sys.version,'checks':{},'commands':[]}
def call(args,env=None):
 argv=list(map(str,args))
 if len(argv)>1 and argv[1]=='-I':argv[2:2]=['-X','utf8']
 p=subprocess.run(argv,env=env,text=True,encoding='utf-8',capture_output=True,timeout=60,cwd=tempfile.gettempdir())
 report['commands'].append({'argv':argv,'exit_code':p.returncode})
 assert p.returncode==0,p.stderr
 return p.stdout
assert call([LOCAL,'-I','-c',"import sys;assert sys.flags.utf8_mode==1;print('中文')"])=='中文\n'
report['checks']['isolated_utf8_roundtrip']=True
installations=[('smm-local',LOCAL,'smm_hub')]+([('smm-hub',HUB,'smm_local')] if HUB else [])
for name,py,missing in installations:
 data=json.loads(call([py,'-I','-c',f'import importlib.metadata as m,importlib.util as u,json;print(json.dumps({{"version":m.version("{name}"),"other_absent":u.find_spec("{missing}") is None}}))']))
 assert data=={'version':VERSION,'other_absent':True};report['checks'][name]=data
if HUB:
 assert '--state-dir' in call([HUB,'-I','-m','smm_hub.cli','serve-hub','--help'])
 call([HUB,'-I','-m','smm_hub.cli','hub','vibeinsight','configure','--help'])
assert '--before' in call([LOCAL,'-I','-m','smm_local.cli','source','batches','--help'])
storage_help=call([LOCAL,'-I','-m','smm_local.cli','feishu','storage','--help'])
assert all(name in storage_help for name in ('status','preview','optimize','task'))
assert '--preview-token' in call([LOCAL,'-I','-m','smm_local.cli','feishu','storage','optimize','--help'])
assert call([LOCAL,'-I','-c','import smm_local;print(smm_local.__version__)']).strip()==VERSION
call([LOCAL,'-I','-m','smm_local.mcp_server','--help'])
for group, names in [('auto', ('start','stop','status')), ('policy', ('list','set','export','import')), ('auth', ('status','authorize','disconnect')), ('errors', ('list','show','export'))]:
 help_text=call([LOCAL,'-I','-m','smm_local.cli','feishu',group,'--help'])
 assert all(name in help_text for name in names),(group,help_text)
report['checks']['feishu_incremental_management_help']=True
report['checks']['public_help']=True
for name in ['smm-search','smm-source-adapter']:
 with zipfile.ZipFile(ROOT/'dist'/f'{name}-{VERSION}.zip') as z:
  assert all(p.startswith(name+'/') and '..' not in Path(p).parts for p in z.namelist())
  assert name+'/SKILL.md' in z.namelist()
  if name=='smm-search':assert f'PACKAGE = "smm-local=={VERSION}"' in z.read(name+'/scripts/first_use.py').decode()
 report['checks'][name+'-zip']=True
with tempfile.TemporaryDirectory(prefix='smm050-smoke-') as d:
 home=Path(d);src=home/'source';src.mkdir();db=home/'archive.sqlite3'
 env={**os.environ,'HOME':str(home),'USERPROFILE':str(home),'CLAUDE_CONFIG_DIR':str(home/'.claude'),'CODEX_HOME':str(home/'.codex')}
 expected='releaseproof050 '+('长对话原文检查。'*120)+' preserve exact original'
 records=[{'type':'session_meta','payload':{'id':'release-smoke-050','cwd':str(home/'project')}},
 {'type':'response_item','ordinal':2,'payload':{'type':'message','role':'user','content':[{'type':'input_text','text':'releaseproof050 question'}]}},
 {'type':'response_item','ordinal':3,'payload':{'type':'message','role':'assistant','content':[{'type':'output_text','text':expected}]}}]
 (src/'sample.jsonl').write_text(''.join(json.dumps(x,ensure_ascii=False)+'\n' for x in records))
 got=json.loads(call([LOCAL,'-I','-m','smm_local.cli','--db',db,'sync','--source','codex','--root',src],env));assert got['messages_new']==2,got
 hit=json.loads(call([LOCAL,'-I','-m','smm_local.cli','--db',db,'search','releaseproof050','--local'],env))['results'][0]
 read=json.loads(call([LOCAL,'-I','-m','smm_local.cli','--db',db,'read',hit['id']],env))
 assert [m['text'] for m in read['messages']]==['releaseproof050 question',expected]
 storage=json.loads(call([LOCAL,'-I','-m','smm_local.cli','--db',db,'feishu','storage','status'],env))
 assert storage['archive_scope']=='local' and storage['busy'] is False
 assert storage['messages']==dict.fromkeys(('user','app','system','unknown'),0)
 assert storage['tasks']==[]
 report['checks']['feishu_storage_readonly_status']=True
 document_ends=[('local',[LOCAL,'-I','-m','smm_local.cli','--db',db])]+([('hub',[HUB,'-I','-m','smm_hub.cli','hub','--state-dir',home/'hub'])] if HUB else [])
 for label,prefix in document_ends:
  document=f'releasedocument{label}050 第一行\n原始正文逐字核对。'
  source=home/(label+'.txt');source.write_bytes(document.replace('\n','\r\n').encode())
  project=json.loads(call([*prefix,'project','create',label+' release document'],env))
  origin=json.loads(call([*prefix,'documents','add',source,'--project-id',project['id']],env))
  call([*prefix,'documents','refresh','--source-id',origin['id']],env)
  hits=json.loads(call([*prefix,'documents','search',f'releasedocument{label}050','--scope','project','--project-id',project['id']],env))['results']
  assert len(hits)==1,hits
  text=json.loads(call([*prefix,'documents','read','--reference',hits[0]['reference']],env))
  assert text['text']==document,text
  report['checks'][label+'_project_document_text_sha256']=hashlib.sha256(document.encode()).hexdigest()
 async def check():
  params=StdioServerParameters(command=str(LOCAL),args=['-I','-X','utf8','-m','smm_local.mcp_server','--db',str(db)],env=env)
  async with stdio_client(params) as (r,w):
   async with ClientSession(r,w) as client:
    await client.initialize();tools=await client.list_tools();schemas={x.name:x.inputSchema for x in tools.tools}
    assert 'local' in schemas['search_conversations']['properties'] and 'hub_message_id' in schemas['read_conversation']['properties']
    assert {'list_document_sources','search_documents','read_document'}<=schemas.keys()
    assert 'get_feishu_storage_status' in schemas and not any('storage' in n and n!='get_feishu_storage_status' for n in schemas)
    storage_result=await client.call_tool('get_feishu_storage_status',{});assert not storage_result.isError
    storage_data=json.loads(storage_result.content[0].text)
    assert storage_data['archive_scope']=='local' and storage_data['busy'] is False and storage_data['tasks']==[]
    report['checks']['stdio_feishu_storage_readonly_status']=True
    assert 'get_feishu_sync_status' in schemas
    sync_result=await client.call_tool('get_feishu_sync_status',{});assert not sync_result.isError
    sync_data=json.loads(sync_result.content[0].text)
    assert sync_data['configured'] is False,sync_data
    report['checks']['stdio_feishu_sync_cached_status']=True
    result=await client.call_tool('search_conversations',{'query':'releaseproof050','local':True});assert not result.isError
    data=json.loads(result.content[0].text);h=next(x for x in data['results'] if x['source_session_id']=='release-smoke-050')
    msg=next(x for x in h['matched_messages'] if x['position']==3);assert msg['preview_truncated'] and len(msg['preview'])<=600
    full=await client.call_tool('read_conversation',{'conversation_id':h['id'],'start':3,'end':3});assert not full.isError
    assert json.loads(full.content[0].text)['messages'][0]['text']==expected
 asyncio.run(check())
 report['checks']['cli_import_search_original']=True;report['checks']['stdio_mcp_search_original_schema']=True
 report['checks']['original_sha256']=hashlib.sha256(expected.encode()).hexdigest()
report['status']='passed'
args.output.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print(json.dumps(report,ensure_ascii=False,indent=2))
