"""012 installed Local/service/native synthetic upstream acceptance. No real data."""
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


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--wheels',required=True);parser.add_argument('--output',required=True)
    args=parser.parse_args();repo=Path(__file__).resolve().parents[2];root=Path(args.output).resolve();root.mkdir(parents=True,exist_ok=False)
    env={k:v for k,v in os.environ.items() if k!='PYTHONPATH'};env.update(PYTHONUTF8='1',PYTHONIOENCODING='utf-8')
    prefix=root/'local-env';python=prefix/('Scripts/python.exe' if os.name=='nt' else 'bin/python');commands=[]
    def run(label,argv,*,expected=0,timeout=120,cwd=None):
        command=[str(a) for a in argv];p=subprocess.run(command,cwd=cwd or tempfile.gettempdir(),env=env,capture_output=True,timeout=timeout)
        for suffix,data in [('stdout',p.stdout),('stderr',p.stderr)]: (root/(label+'.'+suffix)).write_bytes(data)
        commands.append({'label':label,'argv':command,'exit_code':p.returncode,'stdout_sha256':hashlib.sha256(p.stdout).hexdigest(),'stderr_sha256':hashlib.sha256(p.stderr).hexdigest()})
        (root/'commands.json').write_text(json.dumps(commands,indent=2),encoding='utf-8')
        assert p.returncode==expected,(label,p.returncode,p.stderr.decode('utf-8','replace')[-1000:])
        return p.stdout if expected==0 else p.stderr
    run('venv',['uv','venv','--python',sys.executable,prefix]);requirements=root/'requirements.txt'
    run('locked-requirements',['uv','export','--frozen','--no-emit-project','--no-hashes','--output-file',requirements],cwd=repo)
    run('install-base',['uv','pip','sync','--python',python,requirements])
    wheel=next(Path(args.wheels).resolve().glob('smm_local-*.whl'));run('install-local',['uv','pip','install','--no-deps','--python',python,wheel])
    fixture=root/'fixture';shutil.copytree(repo/'scripts/acceptance/feishu_fixture_package',fixture)
    for name in ['feishu_fixture.py','feishu_knowledge_fixture.py','document_formats_platform.py']:shutil.copyfile(repo/'tests'/name,fixture/name)
    run('install-fixture',['uv','pip','install','--no-deps','--python',python,fixture])
    profile=root/'中文 profile';profile.mkdir();(profile/'config.json').write_text('{"synthetic":true}',encoding='utf-8')
    db=root/'中文 archive.sqlite3';smm=prefix/('Scripts/smm.exe' if os.name=='nt' else 'bin/smm');native=prefix/('Scripts/lark-cli-fixture.exe' if os.name=='nt' else 'bin/lark-cli-fixture')
    seq=0;checks=[]
    def cli(*argv,expected=0):
        nonlocal seq
        seq+=1;return json.loads(run('cli-'+str(seq).zfill(4),[smm,'--db',db,*argv],expected=expected))
    def py(label,code,*argv):return json.loads(run(label,[python,'-I','-X','utf8','-c',code,*argv]))
    def control(payload):
        temporary=profile/'fixture-control.tmp';temporary.write_text(json.dumps(payload,ensure_ascii=False),encoding='utf-8');temporary.replace(profile/'fixture-control.json')
    def wait(predicate,seconds=60):
        deadline=time.monotonic()+seconds
        while time.monotonic()<deadline:
            value=predicate()
            if value:return value
            time.sleep(.1)
        raise AssertionError('bounded installed acceptance wait expired')
    def task_done(task):
        if task['status']=='no_work':return task
        def finished():
            current=next(t for t in cli('feishu','status')['tasks'] if t['id']==task['id'])
            if current['status'] in {'pending','running','stopping'}:return None
            assert current['status']=='complete',current
            return current
        return wait(finished)
    def messages():
        return py('stored-'+str(len(commands)), 'import json,sys;from smm_local.core import Archive;d=Archive(sys.argv[1]);\nwith d.connect() as c:r=[list(x) for x in c.execute("SELECT message_id,version FROM feishu_message_metadata ORDER BY message_id")]\nprint(json.dumps(r))',str(db))
    try:
        imported=py('identity','import sys,json,smm_local;print(json.dumps({"module":smm_local.__file__,"prefix":sys.prefix}))')
        assert str(prefix) in imported['module']
        py('isolate-agent-import','import json,sys;from smm_local.core import Archive;d=Archive(sys.argv[1]);d.set_settings(sync_paused=True);print(json.dumps({"agent_import_paused":True}))',str(db))
        cli('feishu','configure','--cli',str(native),'--config-dir',str(profile))
        assert cli('feishu','auto','status')['enabled'] is False
        directory=cli('feishu','chats','--limit','50')
        while directory['has_more']:directory=cli('feishu','chats','--limit','50','--page-token',directory['page_token'])
        source=cli('feishu','add','--chat-id','human-dm');sid=source['id'];task_done(cli('feishu','sync','--source-id',sid))
        assert messages()==[['dm-1',messages()[0][1]]]
        p=cli('feishu','policy','list')[0];cli('feishu','policy','set',sid,'--state','paused','--expected-revision',p['revision_token'])
        assert cli('feishu','sync')['status']=='no_work'
        cli('feishu','sync','--source-id',sid,expected=1)
        # Cached queries must remain usable when every native invocation is forbidden.
        control({'deny_cli':True});before=(profile/'calls.jsonl').read_bytes()
        cli('feishu','auto','status');cli('feishu','auth','status');cli('feishu','policy','list');cli('feishu','errors','list')
        assert (profile/'calls.jsonl').read_bytes()==before
        control({});p=cli('feishu','policy','list')[0];cli('feishu','policy','set',sid,'--state','sync','--expected-revision',p['revision_token'])
        ar=cli('feishu','auto','status')['revision_token'];started=cli('feishu','auto','start','--expected-revision',ar,'--interval-seconds','60','--thread-check-seconds','300')
        assert started['enabled'] is True
        # Modify only the controlled upstream after automatic start. No CLI update call follows.
        current=int(time.time()*1000)
        synthetic={'user':'fixture-user','app':'fixture-app','scopes':'im:chat:read im:message:readonly im:message.group_msg:get_as_user im:message.p2p_msg:get_as_user offline_access','page_size':2,'directory':[], 'chat':{'human-dm':[{'message_id':'new-incremental','chat_id':'human-dm','create_time':str(current),'update_time':str(current),'msg_type':'text','sender':{'id_type':'open_id','id':'synthetic-user','sender_type':'user'},'body':{'content':json.dumps({'text':'installedincrementalunique 中文原文'})}}]},'thread':{}}
        control({'sync_state':synthetic})
        found=wait(lambda: next((r for r in messages() if r[0]=='new-incremental'),None),seconds=85)
        result=cli('search','installedincrementalunique','--local');hit=result['results'][0]['matched_messages'][0]
        original=cli('read','--reference',hit['reference']);assert original['messages'][0]['text']=='installedincrementalunique 中文原文'
        checks.append('automatic native round obtains new message after initiating terminal exits')
        endpoint=py('endpoint','import json,sys;from smm_local.core import Archive;from smm_local.service import ensure_service;print(json.dumps(ensure_service(Archive(sys.argv[1]),sync_on_start=False)))',str(db))
        # Keep a private endpoint for the browser continuation; never publish its control token.
        (root/'endpoint-private.json').write_text(json.dumps(endpoint),encoding='utf-8');os.chmod(root/'endpoint-private.json',0o600)
        old=cli('feishu','auto','status')['revision_token'];stopped=cli('feishu','auto','stop');assert stopped['enabled'] is False
        cli('feishu','auto','start','--expected-revision',old,expected=1)
        cli('stop-on-demand');assert cli('feishu','auto','status')['enabled'] is False
        cli('feishu','sync','--source-id',sid);task_done(cli('feishu','sync','--source-id',sid));assert cli('feishu','auto','status')['enabled'] is False
        control({'sync_state':synthetic,'hold_messages':True});ar=cli('feishu','auto','status')['revision_token']
        cli('feishu','auto','start','--expected-revision',ar)
        wait(lambda:(profile/'message-barrier.json').exists(),seconds=15)
        barrier=json.loads((profile/'message-barrier.json').read_text(encoding='utf-8'));start=time.monotonic();cli('feishu','auto','stop')
        wait(lambda:not cli('feishu','auto','status')['tasks'],seconds=60)
        assert time.monotonic()-start<=60
        checks.append('global stop cancels actual in-flight native request within 60 seconds')
        control({'sync_state':synthetic});cli('stop-on-demand');assert cli('feishu','auto','status')['enabled'] is False
        # Both policy and anonymized errors use their actual installed CLI paths.
        policy_file=root/'private-policy.json';cli('feishu','policy','export','--output',str(policy_file));preview=cli('feishu','policy','import','--file',str(policy_file))
        cli('feishu','policy','import','--preview-token',preview['preview_token'])
        diagnostic=root/'diagnostics.json';cli('feishu','errors','export','--output',str(diagnostic));assert json.loads(diagnostic.read_text())['format']=='smm-feishu-diagnostics-v1'
        checks.append('private export-preview-confirm and diagnostics export through installed CLI')
        async def stdio():
            from mcp import ClientSession,StdioServerParameters
            from mcp.client.stdio import stdio_client
            params=StdioServerParameters(command=str(python),args=['-I','-m','smm_local.mcp_server','--db',str(db)],env=env)
            with (root/'mcp.stderr').open('w',encoding='utf-8') as err:
                async with stdio_client(params,errlog=err) as (reader,writer):
                    async with ClientSession(reader,writer) as session:
                        await session.initialize();r=await session.call_tool('get_feishu_sync_status',{'source_id':sid});assert not r.isError
                        body=json.loads(r.content[0].text);assert body['enabled'] is False and body['sources'][0]['source_id']==sid
                        (root/'mcp-status.json').write_text(json.dumps(body),encoding='utf-8')
        control({'deny_cli':True});before=(profile/'calls.jsonl').read_bytes();asyncio.run(stdio());assert (profile/'calls.jsonl').read_bytes()==before
        checks.append('actual stdio read-only state makes no native calls')
        calls=[json.loads(line) for line in (profile/'calls.jsonl').read_text(encoding='utf-8').splitlines()]
        reads=[r for r in calls if '/open-apis/im/v1/messages' in r['argv']]
        assert any(json.loads(r['argv'][r['argv'].index('--params')+1])['start_time']!='0' for r in reads)
        (root/'summary.json').write_text(json.dumps({'status':'passed','platform':sys.platform,'checks':checks,'native_reads':len(reads),'wheel_sha256':hashlib.sha256(wheel.read_bytes()).hexdigest()},indent=2),encoding='utf-8')
    finally:
        control({})
        try:cli('feishu','auto','stop');cli('stop-on-demand')
        except Exception:
            (root/'cleanup-failed.txt').write_text('Inspect task-owned service before deleting this test directory.',encoding='utf-8');raise


if __name__=='__main__':main()
