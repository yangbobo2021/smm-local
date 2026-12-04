"""Installed three-platform Feishu probe using a real native synthetic CLI.

All business expectations are synthetic. No credentials or live server access.
The fixture package stays outside the product wheels.
"""
from __future__ import annotations
import argparse
import asyncio
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--wheels',required=True);parser.add_argument('--output',required=True);parser.add_argument('--storage',action='store_true',help='also verify 011 installed storage paths')
    args=parser.parse_args();repo=Path(__file__).resolve().parents[2];root=Path(args.output).resolve();root.mkdir(parents=True,exist_ok=False)
    env={k:v for k,v in os.environ.items() if k!='PYTHONPATH'};env.update(PYTHONUTF8='1',PYTHONIOENCODING='utf-8')
    commands=[]
    def run(label,command,*,cwd=None,timeout=120):
        result=subprocess.run([str(a) for a in command],capture_output=True,env=env,cwd=cwd or tempfile.gettempdir(),timeout=timeout)
        (root/(label+'.stdout')).write_bytes(result.stdout);(root/(label+'.stderr')).write_bytes(result.stderr)
        commands.append({'label':label,'argv':[str(a) for a in command],'cwd':str(cwd or tempfile.gettempdir()),'exit_code':result.returncode,
                         'stdout_sha256':hashlib.sha256(result.stdout).hexdigest(),'stderr_sha256':hashlib.sha256(result.stderr).hexdigest()})
        (root/'commands.json').write_text(json.dumps(commands,ensure_ascii=False,indent=2),encoding='utf-8')
        if result.returncode:raise AssertionError(label+' failed: '+result.stderr.decode('utf-8','replace')[-2000:])
        return result.stdout
    prefix=root/'local-env';run('venv',['uv','venv','--python',sys.executable,prefix])
    python=prefix/('Scripts/python.exe' if os.name=='nt' else 'bin/python')
    wheels=Path(args.wheels).resolve();wheel=next(wheels.glob('smm_local-*.whl'))
    inputs=root/'input-wheels';inputs.mkdir();shutil.copyfile(wheel,inputs/wheel.name);wheel=inputs/wheel.name
    requirements=root/'base-requirements.txt'
    run('locked-requirements',['uv','export','--frozen','--no-emit-project','--no-hashes','--output-file',requirements],cwd=repo)
    run('install-locked-base',['uv','pip','sync','--python',python,requirements])
    run('install-candidate',['uv','pip','install','--no-deps','--python',python,wheel])
    fixture=root/'fixture-package';shutil.copytree(repo/'scripts/acceptance/feishu_fixture_package',fixture)
    for name in ('feishu_fixture.py','feishu_knowledge_fixture.py','document_formats_platform.py'):shutil.copyfile(repo/'tests'/name,fixture/name)
    run('install-fixture',['uv','pip','install','--no-deps','--python',python,fixture])
    native=prefix/('Scripts/lark-cli-fixture.exe' if os.name=='nt' else 'bin/lark-cli-fixture')
    assert native.is_file() and (os.name!='nt' or native.suffix=='.exe')
    profile=root/'中文 profile';profile.mkdir();(profile/'config.json').write_text('{"fixture":true}',encoding='utf-8')
    db=root/'已安装 档案.sqlite3';smm=prefix/('Scripts/smm.exe' if os.name=='nt' else 'bin/smm')
    env.update(SMM010_AUDIT_ROOT=str(root),SMM010_AUDIT_DB=str(db))
    sequence=0
    def cli(*argv):
        nonlocal sequence
        sequence+=1
        return json.loads(run('cli-'+str(sequence).zfill(3),[smm,'--db',db,*argv],timeout=60))
    def py(label,code,*argv):
        return json.loads(run(label,[python,'-I','-X','utf8','-c',code,*argv]))
    imported=py('installed-identity','import json,sys,smm_local;print(json.dumps({"module":smm_local.__file__,"prefix":sys.prefix,"path":sys.path,"version":sys.version}))')
    # Homebrew has a stdlib sitecustomize before venv site-packages. A unique
    # .pth explicitly loads our test module on all interpreters, including -I.
    (Path(imported['module']).parent.parent/'smm010_acceptance.pth').write_text('import smm_feishu_acceptance_guard\n',encoding='utf-8')
    (Path(imported['module']).parent.parent/'smm010_acceptance_scope.json').write_text(json.dumps({'root':str(root),'archive':str(db)}),encoding='utf-8')
    calibrated=py('network-guard-selftest','import json,os,socket;os.environ["SMM010_AUDIT_SELFTEST"]="1";a,b=socket.socketpair();a.send(b"ok");assert b.recv(2)==b"ok";a.close();b.close();checks=[]\nfor kind in ("resolve","connect"):\n try:\n  if kind=="resolve":socket.getaddrinfo("example.invalid",443)\n  else:\n   with socket.socket() as channel:channel.connect(("198.51.100.7",443))\n except OSError as error:\n  assert "isolated probe denied external network" in str(error);checks.append(kind)\n else:raise AssertionError("external network was not denied")\nprint(json.dumps({"internal_socketpair":True,"denied":checks}))')
    assert calibrated=={'internal_socketpair':True,'denied':['resolve','connect']}
    assert str(prefix) in imported['module'] and str(repo/'src') not in imported['path']
    with zipfile.ZipFile(wheel) as archive:
        installed=Path(imported['module']).parent
        for name in archive.namelist():
            if name.startswith('smm_local/') and not name.endswith('/'):
                assert (installed/name[len('smm_local/'):]).read_bytes()==archive.read(name),name
    py('pause-unrelated-sync','import sys,json;from smm_local.core import Archive;d=Archive(sys.argv[1]);d.set_settings(sync_paused=True);print(json.dumps({"paused":True}))',str(db))
    expected={'docx':('docxcellunique','表内原文 docxcellunique'),'sheets':('sheetendunique','末页末列 sheetendunique\n第二行'),'bitable':('bitableendunique','多维表末页 bitableendunique')}
    refs={}
    def wait(task,knowledge=False):
        # Native CLI startup + the shared account quota can legitimately keep
        # a multi-page materials task active beyond 90s on Intel CI. This is
        # only the harness completion budget; request/stop deadlines are intact.
        deadline=time.monotonic()+240
        while time.monotonic()<deadline:
            status=cli('feishu','status');items=status['knowledge']['tasks'] if knowledge else status['tasks']
            current=next(t for t in items if t['id']==task['id'])
            if current['status'] not in {'pending','running'}:
                assert current['status']=='complete',current
                return current
            time.sleep(.1)
        raise AssertionError('installed task did not finish')
    try:
        cli('feishu','configure','--cli',str(native),'--config-dir',str(profile))
        directory=cli('feishu','chats','--limit','50');assert {x['chat_id'] for x in directory['items']}=={'group-a','group-b'}
        source=cli('feishu','add','--chat-id','group-a');wait(cli('feishu','sync','--source-id',source['id']))
        wait(cli('feishu','organize','--source-id',source['id']),True)
        for query,date in [('beforemidnightprobe','2024-01-01'),('aftermidnightprobe','2024-01-02')]:
            hits=cli('feishu','search',query,'--local')['results'];assert len(hits)==1 and hits[0]['date']==date
            body=cli('feishu','read','--reference',hits[0]['reference']);assert len(body['messages'])==1
        from feishu_knowledge_lifecycle import verify_timezones
        timezone_checks=verify_timezones(root=root,env=env,run=run,py=py,cli=cli,source=source,wait=wait)
        state=cli('feishu','materials','list');assert {x['type'] for x in state['resources']}==set(expected)
        calls=(profile/'calls.jsonl').read_text(encoding='utf-8')
        cli('feishu','materials','set',source['id'],'--enabled','yes')
        assert (profile/'calls.jsonl').read_text(encoding='utf-8')==calls
        wait(cli('feishu','materials','refresh','--source-id',source['id']),True)
        for kind,(query,text) in expected.items():
            hits=cli('feishu','search',query,'--local')['results'];assert len(hits)==1 and hits[0]['type']==kind
            ref=hits[0]['reference'];refs[kind]=ref
            body=cli('feishu','read','--reference',ref);assert body['text'].startswith(text)
            table=cli('feishu','read','--reference',ref,'--view','table');assert table['table']['cells'][0]['value']==text
        # Real installed API service, not a TestClient/source-tree facade.
        service=py('service-identity','import sys,json;from smm_local.core import Archive;from smm_local.service import ensure_service;print(json.dumps(ensure_service(Archive(sys.argv[1]),sync_on_start=False)))',str(db))
        (root/'service-identity.json').write_text(json.dumps(service,indent=2),encoding='utf-8')
        for kind,(query,text) in expected.items():
            result=py('api-search-'+kind,'import sys,json;from smm_local.core import Archive;from smm_local.service import ensure_service,_request;d=Archive(sys.argv[1]);print(json.dumps(_request(ensure_service(d,sync_on_start=False),"/api/feishu/knowledge/search",method="POST",data={"query":sys.argv[2],"local":True})))',str(db),query)
            assert len(result['results'])==1 and result['results'][0]['type']==kind
            body=py('api-read-'+kind,'import sys,json;from smm_local.core import Archive;from smm_local.service import ensure_service,_request;d=Archive(sys.argv[1]);print(json.dumps(_request(ensure_service(d,sync_on_start=False),"/api/feishu/knowledge/read",method="POST",data={"reference":sys.argv[2]})))',str(db),result['results'][0]['reference'])
            assert body['text'].startswith(text)
            table=py('api-table-'+kind,'import sys,json;from smm_local.core import Archive;from smm_local.service import ensure_service,_request;d=Archive(sys.argv[1]);print(json.dumps(_request(ensure_service(d,sync_on_start=False),"/api/feishu/knowledge/read",method="POST",data={"reference":sys.argv[2],"view":"table"})))',str(db),result['results'][0]['reference'])
            assert table['table']['cells'][0]['value']==text
        from feishu_knowledge_lifecycle import verify
        lifecycle_checks=verify(repo=repo,root=root,profile=profile,db=db,cli=cli,py=py,refs=refs,expected=expected,wait=wait)
        from feishu_knowledge_organize_lifecycle import verify as verify_organize
        lifecycle_checks+=verify_organize(root=root,profile=profile,db=db,cli=cli,py=py,source=source,wait=wait)
        if args.storage:
            from feishu_storage_user_path import verify as verify_storage
            lifecycle_checks+=verify_storage(root=root,profile=profile,db=db,python=python,cli=cli,py=py,wait=wait,env=env,run=run)
        (profile/'fixture-control.json').write_text('{"deny_cli":true}',encoding='utf-8')
        before=(profile/'calls.jsonl').read_text(encoding='utf-8')
        async def stdio():
            from mcp import ClientSession,StdioServerParameters
            from mcp.client.stdio import stdio_client
            params=StdioServerParameters(command=str(python),args=['-I','-X','utf8','-m','smm_local.mcp_server','--db',str(db)],env=env)
            with (root/'mcp.stderr').open('w',encoding='utf-8') as err:
                async with stdio_client(params,errlog=err) as (reader,writer):
                    async with ClientSession(reader,writer) as session:
                        await session.initialize()
                        async def call(name,body):
                            result=await session.call_tool(name,body);assert not result.isError,result
                            return json.loads(result.content[0].text)
                        for kind,(query,text) in expected.items():
                            result=await call('search_feishu_knowledge',{'query':query,'local':True});assert len(result['results'])==1 and result['results'][0]['type']==kind
                            body=await call('read_feishu_knowledge',{'reference':result['results'][0]['reference']});assert body['text'].startswith(text)
                            table=await call('read_feishu_knowledge',{'reference':result['results'][0]['reference'],'view':'table'});assert table['table']['cells'][0]['value']==text
                            (root/('mcp-'+kind+'.json')).write_text(json.dumps({'search':result,'read':body,'table':table},ensure_ascii=False,indent=2),encoding='utf-8')
        asyncio.run(stdio())
        for kind,ref in refs.items():assert cli('feishu','read','--reference',ref)['text'].startswith(expected[kind][1])
        assert (profile/'calls.jsonl').read_text(encoding='utf-8')==before
        audit=[json.loads(line) for line in (root/'network-audit.jsonl').read_text(encoding='utf-8').splitlines()]
        assert any(e['accepted'] and not e['selftest'] for e in audit)
        assert all(e['accepted'] for e in audit if not e['selftest'])
        cli('stop-on-demand')
        for kind,ref in refs.items():assert cli('feishu','read','--reference',ref)['text'].startswith(expected[kind][1])
        assert (profile/'calls.jsonl').read_text(encoding='utf-8')==before
        result={'status':'passed','scope':'installed CLI/API/stdio daily + Docx/Sheets/Bitable + offline saved reads; not full lifecycle/platform delivery',
                'platform':sys.platform,'python':sys.version,'wheel_sha256':hashlib.sha256(wheel.read_bytes()).hexdigest(),
                'installed':imported,'native_cli':str(native),'checks':['real_native_cli','utc8_boundaries','three_types_cli','three_types_api','three_types_stdio','exact_refs_tables','no_cli_on_saved_reads','saved_refs_after_service_stop','installed_network_guard',*timezone_checks,*lifecycle_checks]}
        (root/'result.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps({'status':'passed','platform':sys.platform,'checks':result['checks']}))
    finally:
        if db.exists():
            try:cli('stop-on-demand')
            except Exception:pass
        # This scope belongs only to this native archive. Later policy tests
        # and exchanged archives use their own calibrated observer; retaining
        # a per-venv scope would falsely reject those independent endpoints.
        scope=Path(imported['module']).parent.parent/'smm010_acceptance_scope.json'
        if scope.exists():
            (root/'guard-scope.json').write_bytes(scope.read_bytes())
            scope.unlink()


if __name__=='__main__':main()
