"""Read-only saved real cloud-resource snapshots through installed interfaces.

The official 0.6 interpreter issues citations on a copy. Expected text, units,
tables and cells come from the pre-011 plain payload, not candidate responses.
No upstream refresh or source-qualification change is performed.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess

PREPARE = r'''
import json,sys,re
from pathlib import Path
from smm_local.core import Archive
from smm_local.feishu_knowledge import Knowledge
from smm_local.feishu_materials import eligible
d=Archive(Path(sys.argv[1]));d.set_settings(sync_paused=True);k=Knowledge(d);result=[]
with d.connect() as c:
 for row in c.execute('SELECT * FROM feishu_resources WHERE payload IS NOT NULL ORDER BY id'):
  if not eligible(c,row['id']) or row['published_epoch']!=row['epoch']:continue
  payload=json.loads(row['payload'])
  words=re.findall(r'[A-Za-z][A-Za-z0-9_]{2,}|[\u3400-\u9fff]{2,}',payload['text'])
  query=next(w[:8] for w in words if w)
  ref=k._issue({'type':'resource','id':row['id'],'version':row['version'],'epoch':row['epoch'],'location':None})
  assert any(h['id']==row['id'] for h in k.search(query,local=True,limit=50)['results'])
  result.append({'id':row['id'],'type':row['type'],'reference':ref,'query':query,'payload':payload})
print(json.dumps(result,ensure_ascii=False))
'''

VALIDATE = r'''
import asyncio,gzip,hashlib,json,os,subprocess,sys,time
from pathlib import Path
from smm_local.core import Archive
from smm_local.service import ensure_service,_request,stop_on_demand
from smm_local.feishu_storage import Storage
from smm_local.feishu_storage_jobs import StorageJobs
from mcp import ClientSession,StdioServerParameters
from mcp.client.stdio import stdio_client
assert 'smm011_offline_guard' in sys.modules
root=Path(sys.argv[1]);path=root/'archive.sqlite3';oracle=json.loads((root/'oracle.json').read_text())
db=Archive(path);j=StorageJobs(db);task=j.start(Storage(db).preview()['preview_token']);j.run_pending(once=True)
assert j.storage.task(task['id'])['status']=='succeeded'
endpoint=ensure_service(db,sync_on_start=False);receipts=[];objects=root/'responses';objects.mkdir()
def save(label,options,body):
 raw=json.dumps(body,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode();sha=hashlib.sha256(raw).hexdigest();dest=objects/(sha+'.json.gz')
 if not dest.exists():
  with gzip.open(dest,'wb') as f:f.write(raw)
 receipts.append({'interface':label,'options':options,'response_sha256':sha})
async def main():
 with (root/'stdio.stderr').open('w') as err:
  async with stdio_client(StdioServerParameters(command=sys.executable,args=['-I','-X','utf8','-m','smm_local.mcp_server','--db',str(path)],env={k:v for k,v in os.environ.items() if k.startswith('SMM011_')}),errlog=err) as (r,w):
   async with ClientSession(r,w) as session:
    await session.initialize()
    async def call(interface,action,data):
     if interface=='http':body=_request(endpoint,'/api/feishu/knowledge/'+action,method='POST',data=data,timeout=60)
     elif interface=='stdio':
      response=await session.call_tool(('read_' if action=='read' else 'search_')+'feishu_knowledge',data)
      assert not response.isError,response;body=json.loads(response.content[0].text)
     else:
      args=[sys.executable,'-I','-X','utf8','-m','smm_local.cli','--db',str(path),'feishu',action]
      if action=='search':args += [data['query'],'--local','--limit','50']
      else:
       for k,v in data.items():args += ['--'+k.replace('_','-'),str(v)]
      result=subprocess.run(args,cwd=root,capture_output=True,timeout=60)
      (root/('cli-'+str(len(receipts))+'.stderr')).write_bytes(result.stderr)
      assert result.returncode==0,result.stderr.decode();body=json.loads(result.stdout)
     save(interface,{'action':action,**data},body);return body
    for resource in oracle:
     payload=resource['payload'];ref=resource['reference'];text=payload['text']
     summaries=[{k:v for k,v in table.items() if k!='cells'} for table in payload['tables']]
     for interface in ('cli','http','stdio'):
      found=await call(interface,'search',{'query':resource['query'],'local':True,'limit':50})
      hit=next(h for h in found['results'] if h['id']==resource['id']);assert hit['type']==resource['type']
      # Read both the original 0.6 citation and the current search citation.
      for citation in (ref,hit['reference']):
       body=await call(interface,'read',{'reference':citation,'start':0,'end':min(len(text),20000)})
       assert body['text']==text[:20000] and body['text_length']==len(text)
       assert body['tables']==summaries and body['locations']==[u for u in payload['units'] if u['end']>0 and u['start']<min(len(text),20000)]
       assert (body['coverage'],body['captured_at'],body['consistency'])==(payload['coverage'],payload['captured_at'],payload['consistency'])
      for table in payload['tables']:
       for r0 in range(1,table['rows']+1,200):
        for c0 in range(1,table['columns']+1,50):
         r1=min(r0+200,table['rows']+1);c1=min(c0+50,table['columns']+1)
         opts={'reference':ref,'view':'table','table_id':table['id'],'row_start':r0,'row_end':r1,'column_start':c0,'column_end':c1}
         body=await call(interface,'read',opts)
         expected={**table,'cells':[c for c in table['cells'] if r0<=c['row']<r1 and c0<=c['column']<c1]}
         assert body['table']==expected and body['tables']==summaries
         assert body['window']=={'row_start':r0,'row_end':r1,'column_start':c0,'column_end':c1}
try:asyncio.run(main())
finally:
 stop_on_demand(db)
 (root/'receipts.json').write_text(json.dumps(receipts,ensure_ascii=False,indent=2))
events=[json.loads(line) for line in (root/'offline-audit.jsonl').read_text().splitlines()]
assert events and all(e['accepted'] for e in events)
result={'status':'passed','installed_module':__import__('smm_local').__file__,'resources':[{'type':r['type'],'characters':len(r['payload']['text']),'tables':len(r['payload']['tables']),'cells':sum(len(t['cells']) for t in r['payload']['tables']),'text_sha256':hashlib.sha256(r['payload']['text'].encode()).hexdigest()} for r in oracle],'requests':len(receipts),'interfaces':['cli','http','stdio'],'scope':'saved qualified real snapshots; no fresh upstream discovery or capture'}
(root/'result.json').write_text(json.dumps(result,indent=2));print(json.dumps(result))
'''


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('python','baseline-python','input-index','output'):p.add_argument('--'+name,type=Path,required=True)
    a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=False)
    shutil.copyfile(__file__,out/'input-driver.py');results=[]
    for i,entry in enumerate(json.loads(a.input_index.read_text())):
        root=out/str(i);root.mkdir();source=Path(entry['path']);sha=hashlib.sha256(source.read_bytes()).hexdigest()
        path=root/'archive.sqlite3';shutil.copyfile(source,path);path.chmod(0o600)
        before=subprocess.run([str(a.baseline_python.absolute()),'-I','-X','utf8','-c',PREPARE,str(path)],capture_output=True,timeout=120)
        (root/'prepare.stdout').write_bytes(before.stdout);(root/'prepare.stderr').write_bytes(before.stderr);assert before.returncode==0,before.stderr
        (root/'oracle.json').write_bytes(before.stdout)
        env={**os.environ,'SMM011_OFFLINE':'1','SMM011_AUDIT_FILE':str(root/'offline-audit.jsonl')}
        after=subprocess.run([str(a.python.absolute()),'-I','-X','utf8','-c',VALIDATE,str(root)],env=env,capture_output=True,timeout=300)
        (root/'validate.stdout').write_bytes(after.stdout);(root/'validate.stderr').write_bytes(after.stderr)
        assert hashlib.sha256(source.read_bytes()).hexdigest()==sha
        assert after.returncode==0,after.stderr.decode()[-4000:]
        results.append({**json.loads((root/'result.json').read_text()),'source_sha256':sha,'association_scope':entry['scope']})
    (out/'result.json').write_text(json.dumps({'status':'passed','assets':results},indent=2))


if __name__=='__main__':main()
