"""Public Web/CLI protocols and a real UTF-8 subprocess transport fixture."""
import json
import os
from pathlib import Path
import subprocess
import sys
import time

from fastapi.testclient import TestClient
import pytest

from smm_local.api import create_app
from smm_local.core import Archive
from smm_local.feishu_cli import FeishuCLI, FeishuError
from smm_local.federation import search_archive, read_archive
from feishu_fixture import Rig, respond


def test_api_selection_guards_status_and_async_task(tmp_path,monkeypatch):
    db=Archive(tmp_path/'api.sqlite3');rig=Rig(db,tmp_path/'config');rig.configure()
    monkeypatch.setattr('smm_local.feishu.FeishuCLI',rig.factory)
    with TestClient(create_app(db,auto_sync=False,sync_on_start=False)) as client:
        response=client.get('/api/feishu/status')
        assert response.status_code==200 and response.json()['configured'] is True
        project=response.json()['project']['id']
        assert client.post('/api/feishu/configure',json={'cli':'arbitrary'}).status_code==404
        assert client.get('/api/feishu/status?profile=other').status_code==400
        assert client.post('/api/feishu/sources',json={'chat_id':'group-a','project_id':project}).status_code==422
        assert db.status()['messages']==0
        page=client.post('/api/feishu/chats',json={'limit':2}).json()
        assert {c['chat_id'] for c in page['items']}=={'group-a','group-b'}
        assert page['has_more'] is True
        second=client.post('/api/feishu/chats',json={'limit':2,'page_token':page['page_token']}).json()
        assert {c['chat_id'] for c in second['items']}=={'human-dm'}
        source=client.post('/api/feishu/sources',json={'chat_id':'group-a'}).json()
        assert db.status()['messages']==0
        task=client.post('/api/feishu/sync',json={'source_id':source['id'],'expected_revision':client.get('/api/feishu/auto/status').json()['revision_token']}).json()
        deadline=time.monotonic()+10
        while time.monotonic()<deadline:
            state=client.get('/api/feishu/status').json()
            actual=next(t for t in state['tasks'] if t['id']==task['id'])
            if actual['status'] not in {'pending','running'}:break
            time.sleep(.02)
        assert actual['status']=='complete',state
        rig.forbid=True
        result=client.post('/api/search',json={'query':'oakrootunique','local':True}).json()
        root=next(m for h in result['results'] for m in h['matched_messages'] if m['feishu']['message_id']=='root-a')
        body=client.post('/api/read',json={'reference':root['reference']})
        assert body.status_code==200
        assert body.json()['messages'][0]['text']=='群聊橡树 原始约定 oakrootunique'
        context=client.post('/api/feishu/context',json={'reference':root['reference'],'limit':2})
        assert context.status_code==200
        assert [m['feishu']['message_id'] for m in context.json()['messages']]==['reply-a1','reply-a2']
        other=db.create_project('other')['id']
        assert client.post('/api/projects/assign',json={'conversation_id':source['conversation_id'],'project_id':other}).status_code==400
        assert client.delete('/api/feishu/sources/'+source['id']).status_code==200
        assert client.post('/api/read',json={'reference':root['reference']}).status_code==400
        assert client.get('/api/conversations/'+str(source['conversation_id'])).status_code==400
        assert client.post('/api/feishu/context',json={'reference':root['reference']}).status_code==400
        assert client.post('/api/search',json={'query':'oakrootunique','local':True}).json()['results']==[]


def test_api_control_origin_and_extra_identity_carriers(tmp_path,monkeypatch):
    db=Archive(tmp_path/'control.sqlite3');rig=Rig(db,tmp_path/'config');rig.configure()
    monkeypatch.setattr('smm_local.feishu.FeishuCLI',rig.factory)
    rig.choose('group-a')
    with TestClient(create_app(db,auto_sync=False,sync_on_start=False,service_token='local-control'),base_url='http://127.0.0.1:8766') as client:
        assert client.post('/api/feishu/sync',json={'expected_revision':'unauthorized-request'}).status_code==403
        assert client.post('/api/feishu/sources',headers={'Origin':'https://other.invalid','X-SMM-UI':'1'},json={'chat_id':'group-a'}).status_code==403
        headers={'Origin':'http://127.0.0.1:8766','X-SMM-UI':'1'}
        assert client.post('/api/feishu/sources?account=other',headers=headers,json={'chat_id':'group-a'}).status_code==400
        assert client.post('/api/feishu/sources',headers=headers,json={'chat_id':'group-a','account':'other'}).status_code==422
        assert client.post('/api/feishu/chats',headers=headers,json={'limit':True}).status_code==422
        assert client.post('/api/feishu/chats',headers=headers,json={'limit':0}).status_code==422
        assert client.post('/api/feishu/chats',headers=headers,json={'limit':51}).status_code==422
        assert client.post('/api/feishu/chats',headers=headers,json={'limit':1}).status_code==200


def test_transport_uses_utf8_argument_array_and_no_secret_error(tmp_path):
    rig=Rig(Archive(tmp_path/'transport.sqlite3'),tmp_path/'中文 CLI directory')
    observed=[]
    def runner(command,**kwargs):
        observed.append(command)
        # Real child process transports the fixture's full argv and UTF-8 output.
        args=json.dumps(command[1:],ensure_ascii=False)
        expected=respond(rig.state,command[1:])
        script='import json,sys; assert json.loads(sys.argv[1])==json.loads(sys.argv[2]); sys.stdout.buffer.write(sys.argv[3].encode("utf-8"))'
        child=subprocess.run([sys.executable,'-c',script,args,args,expected[1].decode()],stdin=subprocess.DEVNULL,capture_output=True,timeout=10)
        assert child.returncode==0,child.stderr
        return subprocess.CompletedProcess(command,expected[0],child.stdout,expected[2])
    config={'cli':sys.executable,'config_dir':str(rig.directory),'profile':None}
    client=FeishuCLI(config,runner=runner)
    identity=client.inspect()
    config.update(identity,profile=identity['app_id'])
    client=FeishuCLI(config,runner=runner)
    directory=client.chats(limit=2)
    assert directory['items'][0]['name']=='同名技术群'
    assert all(isinstance(c,list) for c in observed)
    assert any(c[1:3]==['--profile','fixture-app'] for c in observed)
    with pytest.raises(FeishuError) as error:client.message('unknown')
    assert 'secret-fixture-token-never-log' not in str(error.value)


def test_identity_change_during_request_discards_page(tmp_path):
    rig=Rig(Archive(tmp_path/'identity.sqlite3'),tmp_path/'config');rig.configure();source=rig.choose('group-a')[0]
    def change(command):
        if command.count('/open-apis/im/v1/messages'):
            rig.state['user']='changed-during-call'
    rig.after=change
    assert rig.sync(full=True)['status']=='failed'
    assert rig.db.status()['messages']==0
    assert not search_archive(rig.db,'oakrootunique',local=True)['results']


def test_remove_during_page_cannot_publish_or_restore(tmp_path):
    rig=Rig(Archive(tmp_path/'race.sqlite3'),tmp_path/'config');rig.configure();source=rig.choose('group-a')[0]
    def remove(command):
        if command.count('/open-apis/im/v1/messages'):
            rig.manager.remove(source['id']);rig.after=None
    rig.after=remove
    rig.sync(full=True)
    assert rig.db.status()['messages']==0
    assert not search_archive(rig.db,'oakrootunique',local=True)['results']
    assert rig.manager.status()['sources'][0]['active']==0


@pytest.mark.parametrize('failed_chat',['group-a','human-dm'])
def test_fresh_tokens_cannot_hide_repeated_history_pages(tmp_path,failed_chat):
    rig=Rig(Archive(tmp_path/'loop.sqlite3'),tmp_path/'config');rig.configure();rig.choose('group-a','human-dm')
    original=rig.manager._client
    pages=[]
    def factory(config=None,cancelled=None):
        client=original(config,cancelled)
        read=client.messages
        def messages(kind,container,token=None,upper_ms=None,**kwargs):
            if kind=='chat' and container==failed_chat:
                pages.append(token)
                assert len(pages)<5, 'unbounded repeated pages'
                return {'items':rig.state['chat'][failed_chat][:2],'has_more':True,'page_token':'fresh-'+str(len(pages))}
            return read(kind,container,token,upper_ms)
        client.messages=messages
        return client
    rig.manager._client=factory
    task=rig.sync(full=True)
    states={s['chat_id']:s for s in rig.manager.status()['sources']}
    assert task['status']=='failed'
    readable='human-dm' if failed_chat=='group-a' else 'group-a'
    assert states[failed_chat]['status']=='failed' and 'pagination' in states[failed_chat]['error']
    assert states[readable]['status']=='complete'
    body=rig.db.read(states[readable]['conversation_id'])
    assert {m['feishu']['message_id'] for m in body['messages']}==rig.expected(readable)
    truth={m['message_id']:json.loads(m['body']['content'])['text'] for m in rig.state['chat'][readable]}
    for tid in {m.get('thread_id') for m in rig.state['chat'][readable]}-{None}:
        truth.update({m['message_id']:json.loads(m['body']['content'])['text'] for m in rig.state['thread'][tid]})
    assert {m['feishu']['message_id']:m['text'] for m in body['messages']}==truth
    with rig.db.connect() as con:
        retained={m[0] for m in con.execute('SELECT message_id FROM feishu_message_metadata WHERE source=?',(states[failed_chat]['id'],))}
    assert retained=={m['message_id'] for m in rig.state['chat'][failed_chat][:2]}
    assert len(pages)==2


@pytest.mark.skipif(os.name=='nt',reason='POSIX executable fixture; Windows native official CLI still requires live setup')
def test_production_subprocess_uses_literal_paths_profile_and_environment(tmp_path):
    directory=tmp_path/'中文 CLI config';directory.mkdir();(directory/'config.json').write_text('{}')
    executable=tmp_path/'中文 executable directory'/'read-only cli';executable.parent.mkdir()
    log=tmp_path/'child-argv.jsonl'
    root=str(Path(__file__).resolve().parents[1])
    source=f'''#!{sys.executable}
import json,os,sys
sys.path.insert(0,{root!r}+'/tests')
from feishu_fixture import dataset,respond
assert os.environ['LARKSUITE_CLI_CONFIG_DIR']=={str(directory)!r}
assert os.environ['LARKSUITE_CLI_LOG_DIR']=={str(tmp_path/'logs')!r}
with open({str(log)!r},'a',encoding='utf-8') as f:f.write(json.dumps(sys.argv[1:],ensure_ascii=False)+'\\n')
code,out,err=respond(dataset(),sys.argv[1:])
sys.stdout.buffer.write(out);sys.stderr.buffer.write(err);sys.exit(code)
'''
    executable.write_text(source,encoding='utf-8');executable.chmod(0o700)
    client=FeishuCLI({'cli':str(executable),'config_dir':str(directory),'profile':'fixture-app','log_dir':str(tmp_path/'logs')})
    page=client.chats(limit=2)
    assert [row['chat_id'] for row in page['items']]==['group-a','group-b']
    calls=[json.loads(line) for line in log.read_text().splitlines()]
    assert ['--profile','fixture-app','im','+chat-list','--as','user','--types','group,p2p','--sort','create_time','--page-size','2','--format','json'] in calls
    with pytest.raises(FeishuError) as error:client.message('unknown')
    assert error.value.code=='upstream' and 'secret-fixture-token-never-log' not in str(error.value)


@pytest.mark.parametrize('args',[['context','--limit','bad'],['add'],['status','--profile','other']])
def test_feishu_cli_syntax_errors_are_structured(tmp_path,args):
    result=subprocess.run([sys.executable,'-m','smm_local.cli','--db',str(tmp_path/'unused.sqlite3'),'feishu',*args],env={**os.environ,'PYTHONPATH':str(Path('src').resolve()),'PYTHONUTF8':'1'},capture_output=True,timeout=10)
    assert result.returncode==2
    assert json.loads(result.stderr.decode('utf-8'))['error']['code']=='input'
    assert result.stdout==b''
