"""Synthetic compact archive producer/consumer; never regenerates saved citations."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

PRODUCE=r'''
import json,sys,sqlite3,hashlib,platform
assert 'smm011_offline_guard' in sys.modules
from pathlib import Path
from smm_local.core import Archive
from smm_local.feishu_knowledge import Knowledge
from smm_local import references
root,out=Path(sys.argv[1]),Path(sys.argv[2])
ledger=json.loads((root/'storage-ledger.json').read_text(encoding='utf-8'))
path=root/'已安装 档案.sqlite3';db=Archive(path);k=Knowledge(db)
checks=[]
legacy='legacyhumannativeanchor '+('旧用户完整 '*700)
assert references.read(db,ledger['user_reference'])['messages'][0]['text']==legacy
checks.append({'kind':'conversation','reference':ledger['user_reference'],'expected':{'messages':[{'text':legacy,'message_id':'legacy-user'}]}})
checks.append({'kind':'rejected_conversation','reference':ledger['rejected_bot_reference'],'error':'保留规则'})
for query,kind,text in [('docxcellunique','docx','表内原文 docxcellunique'),('sheetendunique','sheets','末页末列 sheetendunique\n第二行'),('bitableendunique','bitable','多维表末页 bitableendunique')]:
 hit=k.search(query,local=True)['results'];assert len(hit)==1 and hit[0]['type']==kind
 ref=hit[0]['reference'];body=k.read(ref);table=k.read(ref,view='table');assert body['text'].startswith(text) and table['table']['cells'][0]['value']==text
 checks.append({'kind':'resource','reference':ref,'text_prefix':text,'expected':{key:body[key] for key in ['text','start','end','tables','locations']},'table':{key:table[key] for key in ['table','window']}})
# Retained daily content is fixed by the producer's independent literal ledger;
# values in that ledger predate all consumer reads.
hit=k.search('nativehumananchor',local=True)['results'];assert len(hit)==1 and hit[0]['kind']=='day'
ref=hit[0]['reference'];body=k.read(ref,limit=50)
if body['previous_page_token']:body=k.read(ref,limit=50,page_token=body['previous_page_token'])
assert {m['feishu']['message_id']:m['text'] for m in body['messages']}==ledger['expected']
checks.append({'kind':'day','reference':ref,'expected':ledger['expected']})
with db.connect() as source:
 target=sqlite3.connect(out/'archive.sqlite3')
 try:source.backup(target)
 finally:target.close()
raw=(out/'archive.sqlite3').read_bytes()
(out/'manifest.json').write_text(json.dumps({'producer':platform.system(),'python':sys.version,'archive_sha256':hashlib.sha256(raw).hexdigest(),'checks':checks},ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({'producer':platform.system(),'checks':len(checks),'archive_sha256':hashlib.sha256(raw).hexdigest()}))
'''

CONSUME=r'''
import asyncio,json,sys,platform,hashlib,os
assert 'smm011_offline_guard' in sys.modules
from pathlib import Path
from smm_local.core import Archive
from smm_local.service import ensure_service,_request,stop_on_demand
from mcp import ClientSession,StdioServerParameters
from mcp.client.stdio import stdio_client
root=Path(sys.argv[1]);manifest=json.loads(Path(sys.argv[2]).read_text(encoding='utf-8'));path=root/'archive.sqlite3'
assert hashlib.sha256(path.read_bytes()).hexdigest()==manifest['archive_sha256']
db=Archive(path);db.set_settings(sync_paused=True);endpoint=ensure_service(db,sync_on_start=False)
checks=[]
def validate(check,body,table=None):
 if check['kind']=='conversation':
  assert [{'text':m['text'],'message_id':m['feishu']['message_id']} for m in body['messages']]==check['expected']['messages']
 elif check['kind']=='day':
  assert {m['feishu']['message_id']:m['text'] for m in body['messages']}==check['expected']
 else:
  assert body['text'].startswith(check['text_prefix'])
  assert {key:body[key] for key in check['expected']}==check['expected']
  assert {key:table[key] for key in check['table']}==check['table']
def cli(check,table=False):
 import subprocess
 args=[sys.executable,'-I','-X','utf8','-m','smm_local.cli','--db',str(path)]
 args+=['read'] if 'conversation' in check['kind'] else ['feishu','read']
 args+=['--reference',check['reference']]
 if check['kind']=='day':args+=['--limit','50']
 if table:args+=['--view','table']
 r=subprocess.run(args,cwd=root,capture_output=True,timeout=30)
 if check['kind']=='rejected_conversation':
  assert r.returncode!=0 and check['error'] in r.stderr.decode('utf-8');return
 assert r.returncode==0,r.stderr.decode('utf-8');return json.loads(r.stdout)
async def main():
 params=StdioServerParameters(command=sys.executable,args=['-I','-X','utf8','-m','smm_local.mcp_server','--db',str(path)],env={k:v for k,v in os.environ.items() if k.startswith('SMM011_')})
 with (root/'stdio.stderr').open('w',encoding='utf-8') as error:
  async with stdio_client(params,errlog=error) as (reader,writer):
   async with ClientSession(reader,writer) as session:
    await session.initialize()
    async def mcp(check,table=False):
     tool='read_conversation' if 'conversation' in check['kind'] else 'read_feishu_knowledge'
     data={'reference':check['reference']}
     if check['kind']=='day':data['limit']=50
     if table:data['view']='table'
     response=await session.call_tool(tool,data)
     if check['kind']=='rejected_conversation':
      assert response.isError and check['error'] in str(response.content);return
     assert not response.isError,response;return json.loads(response.content[0].text)
    for n,check in enumerate(manifest['checks']):
     if check['kind']=='rejected_conversation':
      cli(check);await mcp(check)
      try:_request(endpoint,'/api/read',method='POST',data={'reference':check['reference']})
      except Exception as e:
       from urllib.error import HTTPError
       assert isinstance(e,HTTPError) and e.code==400
       assert check['error'] in e.read().decode('utf-8')
      else:raise AssertionError('old complete bot reference accepted')
      checks.append({'index':n,'kind':check['kind'],'interfaces':['cli','http','stdio']});continue
     api='/api/read' if check['kind']=='conversation' else '/api/feishu/knowledge/read'
     data={'reference':check['reference']}
     if check['kind']=='day':data['limit']=50
     bodies={}
     for interface in ['cli','http','stdio']:
      body=cli(check) if interface=='cli' else _request(endpoint,api,method='POST',data=data) if interface=='http' else await mcp(check)
      if check['kind']=='day' and body['previous_page_token']:
       # Use the same original producer reference; pagination is a consumer
       # request, never a replacement signed content citation.
       data['page_token']=body['previous_page_token']
       if interface=='http':body=_request(endpoint,api,method='POST',data=data)
       elif interface=='stdio':
        r=await session.call_tool('read_feishu_knowledge',data);assert not r.isError;body=json.loads(r.content[0].text)
       else:
        import subprocess
        r=subprocess.run([sys.executable,'-I','-X','utf8','-m','smm_local.cli','--db',str(path),'feishu','read','--reference',check['reference'],'--limit','50','--page-token',data['page_token']],capture_output=True,timeout=30);assert r.returncode==0,r.stderr;body=json.loads(r.stdout)
       data.pop('page_token',None)
      table=None
      if check['kind']=='resource':table=cli(check,True) if interface=='cli' else _request(endpoint,api,method='POST',data={**data,'view':'table'}) if interface=='http' else await mcp(check,True)
      validate(check,body,table);bodies[interface]={'body':body,'table':table}
     (root/('check-'+str(n)+'.json')).write_text(json.dumps(bodies,ensure_ascii=False),encoding='utf-8');checks.append({'index':n,'kind':check['kind'],'interfaces':list(bodies)})
    # Revoke all producer sources using the normal local CLI. Saved producer
    # resource citations must now fail in every consumer interface.
    import subprocess
    with db.connect() as con:source_ids=[r[0] for r in con.execute('SELECT id FROM feishu_sources WHERE active=1')]
    assert source_ids
    for source_id in source_ids:
     result=subprocess.run([sys.executable,'-I','-X','utf8','-m','smm_local.cli','--db',str(path),'feishu','remove',source_id],capture_output=True,timeout=30)
     assert result.returncode==0,result.stderr
    for check in manifest['checks']:
     if check['kind']!='resource':continue
     args=[sys.executable,'-I','-X','utf8','-m','smm_local.cli','--db',str(path),'feishu','read','--reference',check['reference']]
     result=subprocess.run(args,capture_output=True,timeout=30)
     assert result.returncode!=0 and '资格' in result.stderr.decode('utf-8')
     response=await session.call_tool('read_feishu_knowledge',{'reference':check['reference']})
     assert response.isError and '资格' in str(response.content)
     try:_request(endpoint,'/api/feishu/knowledge/read',method='POST',data={'reference':check['reference']})
     except Exception as error:
      from urllib.error import HTTPError
      assert isinstance(error,HTTPError) and error.code==400
      assert '资格' in error.read().decode('utf-8')
     else:raise AssertionError('revoked source still readable')
    checks.append({'kind':'source_qualification_revoked','resource_count':3,'interfaces':['cli','http','stdio']})
try:asyncio.run(main())
finally:stop_on_demand(db)
result={'status':'passed','producer':manifest['producer'],'consumer':platform.system(),'python':sys.version,'archive_sha256':manifest['archive_sha256'],'checks':checks}
(root/'result.json').write_text(json.dumps(result,indent=2),encoding='utf-8');print(json.dumps(result))
'''


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--python',type=Path,required=True);p.add_argument('--mode',choices=['produce','consume'],required=True)
    p.add_argument('--input',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--fixture-manifest',type=Path)
    a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=False)
    env={k:v for k,v in os.environ.items() if k!='PYTHONPATH'};env.update(PYTHONUTF8='1',PYTHONIOENCODING='utf-8',SMM011_OFFLINE='1',SMM011_AUDIT_FILE=str(out/'offline-audit.jsonl'))
    if a.mode=='produce':args=[a.input.resolve(),out];code=PRODUCE
    else:
        shutil.copyfile(a.input/'archive.sqlite3',out/'archive.sqlite3');args=[out,(a.input/'manifest.json').resolve()];code=CONSUME
    argv=[str(a.python.absolute()),'-I','-X','utf8','-c',code,*map(str,args)]
    # WMI starts a Windows service with a fresh environment. Bind this one
    # dedicated runtime to the same test guard, then remove the scope only
    # after CLI/HTTP/stdio and the owned background service have all closed.
    probe=subprocess.run([str(a.python.absolute()),'-I','-X','utf8','-c',
        'import json,smm011_offline_guard;print(json.dumps(smm011_offline_guard.__file__))'],capture_output=True,timeout=30)
    assert probe.returncode==0,probe.stderr
    guard=Path(json.loads(probe.stdout));scope=guard.with_name('smm011_offline_scope.json')
    calibration_env={k:v for k,v in env.items() if not k.startswith('SMM011_')}
    calibration=subprocess.run([str(a.python.absolute()),'-I','-X','utf8',str(Path(__file__).with_name('feishu_storage_guard_calibration.py').resolve()),
        '--guard',str(guard),'--output',str(out/'facility')],env=calibration_env,capture_output=True,timeout=45)
    (out/'facility.stdout').write_bytes(calibration.stdout);(out/'facility.stderr').write_bytes(calibration.stderr)
    assert calibration.returncode==0,calibration.stderr.decode('utf-8','replace')
    assert not scope.exists(),'another probe still owns the offline runtime scope'
    raw=json.dumps({'offline':True,'audit_file':str(out/'offline-audit.jsonl'),'owner':str(out)},sort_keys=True).encode('utf-8')
    scope.write_bytes(raw);(out/'guard-scope.json').write_bytes(raw)
    (out/'guard-source-sha256.json').write_text(json.dumps({'sha256':hashlib.sha256(guard.read_bytes()).hexdigest()}))
    try:result=subprocess.run(argv,cwd=out,env=env,capture_output=True,timeout=300)
    finally:
        assert scope.read_bytes()==raw,'offline scope owner changed unexpectedly'
        scope.unlink()
        (out/'guard-cleanup.json').write_text(json.dumps({'scope_removed':not scope.exists()}))
    (out/'process.stdout').write_bytes(result.stdout);(out/'process.stderr').write_bytes(result.stderr)
    (out/'command.json').write_text(json.dumps({'argv':argv,'exit_code':result.returncode}),encoding='utf-8')
    assert result.returncode==0,result.stderr.decode('utf-8','replace')[-4000:]
    print(result.stdout.decode('utf-8'))


if __name__=='__main__':main()
