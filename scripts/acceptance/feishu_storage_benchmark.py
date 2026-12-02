"""Installed full-product, alternating baseline/candidate benchmark (private data).

Input index: [{"id":"D009", "path":"/read-only/frozen.sqlite3"}, ...].
Originals are never opened by the product. All responses are gzip-preserved.
"""
import argparse
import asyncio
from contextlib import AsyncExitStack
import gzip
import hashlib
import json
import math
import os
from pathlib import Path
import shutil
import statistics
import subprocess
import time
from urllib.request import Request,urlopen

QUERIES=['项目','代码','问题','同步','数据','SMM','VibeInsight','用户','飞书','活跃日',
         '实现','测试','PR','SPEC','PLAN','对话','文档','搜索','检索','Windows',
         '版本 更新','用户 项目','数据 同步','2024','2025','2026','SQLite','权限','修复','zznosuchbenchmark011']


def summarize(values):
    ordered=sorted(values)
    return {'n':len(values),'median_ms':statistics.median(values),'p95_ms':ordered[math.ceil(len(values)*.95)-1],'max_ms':max(values)}


def file_sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--baseline-python',type=Path,required=True);p.add_argument('--candidate-python',type=Path,required=True)
    p.add_argument('--input-index',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--rounds',type=int,default=3)
    a=p.parse_args();assert a.rounds>=3
    out=a.output.resolve();out.mkdir(parents=True,exist_ok=False)
    shutil.copyfile(Path(__file__),out/'input-driver.py')
    env={k:v for k,v in os.environ.items() if k not in {'PYTHONPATH','CODEX_THREAD_ID','CODEX_SESSION_ID','CLAUDE_SESSION_ID'}}
    env.update(PYTHONUTF8='1',PYTHONIOENCODING='utf-8')
    interpreters={'baseline':a.baseline_python.absolute(),'candidate':a.candidate_python.absolute()};commands=[];records=[];failures=[]
    (out/'queries.json').write_text(json.dumps(QUERIES,ensure_ascii=False),encoding='utf-8')
    def run(label,argv,timeout=180):
        result=subprocess.run([str(x) for x in argv],env=env,cwd=out,capture_output=True,timeout=timeout)
        for stream in ('stdout','stderr'):(out/(label+'.'+stream)).write_bytes(getattr(result,stream))
        commands.append({'label':label,'argv':[str(x) for x in argv],'exit_code':result.returncode})
        (out/'commands.json').write_text(json.dumps(commands),encoding='utf-8')
        assert result.returncode==0,(label,result.stderr.decode('utf-8','replace')[-3000:])
        return json.loads(result.stdout)
    assets=json.loads(a.input_index.read_text(encoding='utf-8'));states={};identities={}
    query_sets={v['id']:v.get('queries',QUERIES) for v in assets}
    assert all(len(v)>=30 for v in query_sets.values())
    (out/'queries.json').write_text(json.dumps(query_sets,ensure_ascii=False,indent=2),encoding='utf-8')
    for label,python in interpreters.items():
        identities[label]=run(label+'-identity',[python,'-I','-X','utf8','-c','import json,sys,smm_local,importlib.metadata as m;print(json.dumps({"module":smm_local.__file__,"version":m.version("smm-local"),"python":sys.version,"dependencies":{d.metadata["Name"]:d.version for d in m.distributions()}}))'])
    assert identities['baseline']['dependencies']==identities['candidate']['dependencies'],'match full-product dependency versions before measuring'
    for asset in assets:
        original=Path(asset['path']);original_sha=file_sha(original)
        assert original_sha==asset.get('sha256',original_sha)
        states[asset['id']]={}
        for label,python in interpreters.items():
            folder=out/asset['id']/label;folder.mkdir(parents=True);path=folder/'archive.sqlite3'
            prepared=Path(asset['candidate_path']) if label=='candidate' and asset.get('prepared_candidate') else original
            assert file_sha(prepared)==asset.get('candidate_sha256',file_sha(prepared)) if prepared!=original else True
            shutil.copyfile(prepared,path)
            path.chmod(0o600)
            states[asset['id']][label]={'db':path,'python':python,'original_sha256':original_sha}
            init='import json,sys;from smm_local.core import Archive;d=Archive(sys.argv[1]);d.set_settings(sync_paused=True);c=d.connect();c.execute("PRAGMA wal_checkpoint(TRUNCATE)");c.execute("VACUUM");c.execute("PRAGMA wal_checkpoint(TRUNCATE)");c.close();print(json.dumps({"ok":True}))'
            run(asset['id']+'-'+label+'-init',[python,'-I','-X','utf8','-c',init,path])
            if label=='candidate' and not asset.get('prepared_candidate'):
                code='import json,sys;from smm_local.core import Archive;from smm_local.feishu import Feishu;from smm_local.feishu_storage import Storage;from smm_local.feishu_storage_jobs import StorageJobs;d=Archive(sys.argv[1]);Feishu(d);j=StorageJobs(d);t=j.start(Storage(d).preview()["preview_token"]);j.run_pending(once=True);r=j.storage.task(t["id"]);print(json.dumps(r));assert r["status"]=="succeeded"'
                task=run(asset['id']+'-lossless',[python,'-I','-X','utf8','-c',code,path]);states[asset['id']][label]['task']=task
            boot='import json,sys;from smm_local.core import Archive;from smm_local.service import ensure_service;print(json.dumps(ensure_service(Archive(sys.argv[1]),sync_on_start=False)))'
            states[asset['id']][label]['endpoint']=run(asset['id']+'-'+label+'-endpoint',[python,'-I','-X','utf8','-c',boot,path])
        assert file_sha(original)==original_sha,'read-only source changed'
    def persist(item,value):
        raw=json.dumps(value,ensure_ascii=False,separators=(',',':')).encode('utf-8');sha=hashlib.sha256(raw).hexdigest()
        blobs=out/'responses';blobs.mkdir(exist_ok=True);target=blobs/(sha+'.json.gz')
        if not target.exists():target.write_bytes(gzip.compress(raw,mtime=0))
        item.update(response_sha256=sha,response_bytes=len(raw),response_file=str(target.relative_to(out)))
        records.append(item)
        with (out/'requests.jsonl').open('a',encoding='utf-8') as stream:stream.write(json.dumps(item,ensure_ascii=False)+'\n')
    def signature(value,read=False):
        if not read:
            hits=value.get('results',value if isinstance(value,list) else [])
            return [(h.get('type',h.get('kind','conversation')),h.get('id',h.get('conversation_id')),h.get('score'),
                     [(m.get('message_id'),m.get('position')) for m in h.get('matched_messages',[])]) for h in hits]
        if value.get('messages') is not None:
            return [(m.get('position'),m.get('role'),m.get('text'),m.get('feishu',{}).get('message_id')) for m in value['messages']]
        return (value.get('text'),value.get('start'),value.get('end'),value.get('table'),value.get('tables'),value.get('locations'))
    async def measure():
        from mcp import ClientSession,StdioServerParameters
        from mcp.client.stdio import stdio_client
        async with AsyncExitStack() as stack:
            sessions={}
            for asset_id,pair in states.items():
                for label,state in pair.items():
                    error=stack.enter_context((out/(asset_id+'-'+label+'-stdio.stderr')).open('w',encoding='utf-8'))
                    io=await stack.enter_async_context(stdio_client(StdioServerParameters(command=str(state['python']),args=['-I','-X','utf8','-m','smm_local.mcp_server','--db',str(state['db'])],env=env),errlog=error))
                    session=await stack.enter_async_context(ClientSession(*io));await session.initialize();sessions[asset_id,label]=session
            async def request(interface,asset_id,label,kind,query=None,reference=None):
                state=states[asset_id][label];reading=reference is not None
                body={'reference':reference} if reading else {'query':query,'scope':'all','local':True,'limit':5}
                start=time.perf_counter()
                if interface=='stdio':
                    tool=('read_feishu_knowledge' if kind=='knowledge' else 'read_conversation') if reading else ('search_feishu_knowledge' if kind=='knowledge' else 'search_conversations')
                    result=await sessions[asset_id,label].call_tool(tool,body)
                    assert not result.isError,result
                    value=json.loads(result.content[0].text)
                elif interface=='http':
                    endpoint=state['endpoint'];path=('/api/feishu/knowledge/read' if reading else '/api/feishu/knowledge/search') if kind=='knowledge' else ('/api/read' if reading else '/api/search')
                    req=Request(endpoint['url'].rstrip('/')+path,data=json.dumps(body).encode(),headers={'Content-Type':'application/json','X-SMM-Service':endpoint['token']})
                    with urlopen(req,timeout=60) as response:value=json.load(response)
                else:
                    argv=[str(state['python']),'-I','-X','utf8','-m','smm_local.cli','--db',str(state['db'])]
                    argv+=['feishu','read' if reading else 'search'] if kind=='knowledge' else ['read' if reading else 'search']
                    argv+=['--reference',reference] if reading else [query,'--scope','all','--local','--limit','5']
                    result=subprocess.run(argv,env=env,cwd=out,capture_output=True,timeout=60)
                    assert result.returncode==0,result.stderr.decode('utf-8','replace')
                    value=json.loads(result.stdout)
                elapsed=(time.perf_counter()-start)*1000
                return value,elapsed
            verified_old=set()
            for asset_id in states:
                for interface in ('http','stdio','cli'):
                    for round_index in range(-1,a.rounds):
                        for index,query in enumerate(query_sets[asset_id]):
                            kind='conversation' if index%2==0 else 'knowledge'
                            observed={};reads={}
                            # Order alternates across rounds and queries; warmup
                            # is retained but excluded from warm percentiles.
                            order=('baseline','candidate') if (index+round_index)%2 else ('candidate','baseline')
                            for label in order:
                                for action in ('search','read'):
                                    item={'asset':asset_id,'interface':interface,'round':round_index,'query_index':index,'kind':kind,'label':label,'action':action}
                                    try:
                                        if action=='search':
                                            value,ms=await request(interface,asset_id,label,kind,query=query);observed[label]=value
                                        else:
                                            hits=observed[label].get('results',[])
                                            if not hits:continue
                                            value,ms=await request(interface,asset_id,label,kind,reference=hits[0]['reference']);reads[label]=value
                                        item.update(elapsed_ms=ms,status='passed');persist(item,value)
                                    except Exception as error:
                                        item.update(status='failed',error=str(error));persist(item,{'error':str(error)});failures.append(item);raise
                            assert signature(observed['baseline'])==signature(observed['candidate']),('ranking mismatch',asset_id,interface,query)
                            if reads:assert signature(reads['baseline'],True)==signature(reads['candidate'],True),('read mismatch',asset_id,interface,query)
                            old_key=(asset_id,interface,kind)
                            if reads and old_key not in verified_old:
                                old_ref=observed['baseline']['results'][0]['reference']
                                old_body,old_ms=await request(interface,asset_id,'candidate',kind,reference=old_ref)
                                assert signature(old_body,True)==signature(reads['baseline'],True),('0.6 reference changed',old_key)
                                persist({'asset':asset_id,'interface':interface,'round':round_index,'query_index':index,'kind':kind,'label':'candidate','action':'old_reference_read','elapsed_ms':old_ms,'status':'passed'},old_body)
                                verified_old.add(old_key)
                        print(asset_id,interface,'round',round_index,'done',flush=True)
    try:asyncio.run(measure())
    finally:
        for asset_id,pair in states.items():
            for label,state in pair.items():
                run(asset_id+'-'+label+'-stop',[state['python'],'-I','-X','utf8','-m','smm_local.cli','--db',state['db'],'stop-on-demand'])
        (out/'identities.json').write_text(json.dumps(identities,indent=2),encoding='utf-8')
    physical={}
    for asset_id,pair in states.items():
        physical[asset_id]={}
        for label,state in pair.items():
            files={str(f.relative_to(state['db'].parent)):f.stat().st_size for f in state['db'].parent.rglob('*') if f.is_file()}
            physical[asset_id][label]={'files':files,'total_bytes':sum(files.values())}
        physical[asset_id]['lossless_reduction']=1-physical[asset_id]['candidate']['total_bytes']/physical[asset_id]['baseline']['total_bytes']
    (out/'physical-space.json').write_text(json.dumps(physical,indent=2),encoding='utf-8')
    groups={};passed=not failures
    for asset_id in states:
        for interface in ('cli','http','stdio'):
            for action in ('search','read'):
                selected=[r for r in records if r['asset']==asset_id and r['interface']==interface and r['action']==action and r['round']>=0 and r['status']=='passed']
                metrics={label:summarize([r['elapsed_ms'] for r in selected if r['label']==label]) for label in interpreters}
                limit=max(metrics['baseline']['p95_ms']*1.5,metrics['baseline']['p95_ms']+50)
                okay=metrics['candidate']['p95_ms']<=limit;passed &=okay
                groups[asset_id+'/'+interface+'/'+action]={'metrics':metrics,'limit_ms':limit,'passed':okay}
            if asset_id=='D009':
                values=[r['elapsed_ms'] for r in records if r['asset']==asset_id and r['interface']==interface and r['action']=='search' and r['kind']=='conversation' and r['round']>=0 and r['status']=='passed' and r['label']=='candidate']
                metrics=summarize(values);passed &=metrics['p95_ms']<=2000
                groups[asset_id+'/'+interface+'/ordinary']={'metrics':metrics,'limit_ms':2000,'passed':metrics['p95_ms']<=2000}
    result={'status':'passed' if passed else 'failed','rounds':a.rounds,'queries':{k:len(v) for k,v in query_sets.items()},'physical_space':physical,'comparison':'same independently retained corpus' if any(x.get('prepared_candidate') for x in assets) else 'lossless original corpus','groups':groups,'failures':failures}
    (out/'result.json').write_text(json.dumps(result,indent=2),encoding='utf-8');print(json.dumps(result));assert passed,result


if __name__=='__main__':main()
