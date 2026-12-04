"""Visible retention changes must invalidate only their affected citations."""
import json
import time

import pytest
from fastapi.testclient import TestClient

from smm_local.api import create_app
from smm_local import references
from smm_local.feishu_knowledge import Knowledge
from test_feishu_storage import legacy_archive
from test_feishu_retention_runs import bot,setup
from test_feishu_retention_recovery import organize
from feishu_retention_scan import scan_db,scan_files


def test_legacy_explicit_retention_is_offline_and_scoped(tmp_path,monkeypatch):
    db,source,ordinary=legacy_archive(tmp_path)
    from smm_local.feishu_cli import FeishuCLI
    calls=[]
    def forbidden(*args,**kwargs):
        calls.append(args);raise AssertionError("offline maintenance called CLI")
    monkeypatch.setattr(FeishuCLI,"_run",forbidden)
    tail='legacyoldtailuniquenotprefix'
    with db.connect() as con:
        row=con.execute("SELECT m.id,m.text,f.raw FROM messages m JOIN feishu_message_metadata f ON f.id=m.id WHERE f.message_id='legacy-app'").fetchone()
        raw=json.loads(row['raw']);raw['body']['content']=json.dumps({'text':row['text']+tail})
        con.execute('UPDATE messages SET text=? WHERE id=?',(row['text']+tail,row['id']))
        con.execute('UPDATE feishu_message_metadata SET raw=? WHERE id=?',(json.dumps(raw),row['id']))
        db._reindex(con,source['conversation_id'])
    app=create_app(db,auto_sync=False,sync_on_start=False)
    before=db.read(source['conversation_id'],include_message_ids=True)['messages']
    refs={m['feishu']['message_id']:references.issue(db,source['conversation_id'],[m]) for m in before}
    with TestClient(app) as api:
        def wait(response):
            assert response.status_code==200,response.text
            deadline=time.monotonic()+25
            while True:
                task=api.get('/api/feishu/storage/task/'+response.json()['id']).json()
                if task['status'] in {'succeeded','failed','stopped','cleanup_pending'}:break
                assert time.monotonic()<deadline,task
                time.sleep(.05)
            assert task['status']=='succeeded',task
        lossless=api.post('/api/feishu/storage/preview',json={})
        assert lossless.status_code==200,lossless.text
        wait(api.post('/api/feishu/storage/optimize',json={'preview_token':lossless.json()['preview_token']}))
        for mid,expected in [('legacy-user','长用户 oldhumananchor '*1500),('legacy-app','旧机器人 oldbotanchor '*1500+tail)]:
            assert references.read(db,refs[mid])['messages'][0]['text']==expected
        preview=api.post('/api/feishu/storage/preview',json={'apply_retention':True})
        assert preview.status_code==200,preview.text
        response=api.post('/api/feishu/storage/optimize',json={'preview_token':preview.json()['preview_token']})
        assert response.status_code==200,response.text
        deadline=time.monotonic()+25
        while True:
            task=api.get('/api/feishu/storage/task/'+response.json()['id']).json()
            if task['status'] in {'succeeded','failed','stopped','cleanup_pending'}:break
            assert time.monotonic()<deadline,task
            time.sleep(.05)
        assert task['status']=='succeeded',task
    assert scan_db(db.db_path,tail)==[]
    assert scan_files(tmp_path,tail)==[]
    for path in tmp_path.rglob("*"):
        if path.is_file() and path.read_bytes()[:16]==b"SQLite format 3\0":
            assert scan_db(path,tail)==[]
    assert calls==[]
    actual={m['feishu']['message_id']:m for m in db.read(source['conversation_id'])['messages']}
    assert actual['legacy-user']['text']=='长用户 oldhumananchor '*1500
    assert actual['legacy-app']['text']==('旧机器人 oldbotanchor '*1500)[:300]
    assert references.read(db,refs['legacy-user'])['messages'][0]['text']=='长用户 oldhumananchor '*1500
    with pytest.raises(ValueError,match='保留规则.*调整'):
        references.read(db,refs['legacy-app'])
    with db.connect() as con:
        raws=[json.loads(r[0]) for r in con.execute('SELECT raw FROM feishu_message_metadata WHERE message_id=\'legacy-app\'')]
        assert len(json.loads(raws[0]['body']['content'])['text'])==300
    assert any(p['id']==ordinary['id'] for p in db.projects())


def test_middle_versions_collected_and_old_quote_explained(tmp_path):
    pairs=[bot(i,1000+i*10) for i in range(5)]
    rig,source=setup(tmp_path,[r for r,_ in pairs[:4]])
    assert rig.sync(full=True)['status']=='complete'
    k=Knowledge(rig.db,rig.manager);organize(rig,source,k)
    old_day=k.search('prefixanchor1',local=True)['results'][0]['reference']
    messages=rig.db.read(source['conversation_id'],include_message_ids=True)['messages']
    old={m['feishu']['message_id']:references.issue(rig.db,source['conversation_id'],[m]) for m in messages}
    rig.state['chat']['group-a']=[r for r,_ in pairs]
    assert rig.sync(full=True)['status']=='complete'
    rig.forbid=True
    assert {m['feishu']['message_id']:m['text'] for m in rig.db.read(source['conversation_id'])['messages']}=={
        r['message_id']:text[:300] if i in {0,4} else '' for i,(r,text) in enumerate(pairs)}
    for i in [1,2,3]:assert scan_db(rig.db.db_path,'prefixanchor'+str(i))==[]
    assert references.read(rig.db,old['bot-0'])['messages'][0]['text']==pairs[0][1][:300]
    with pytest.raises(ValueError,match='保留规则.*调整'):references.read(rig.db,old['bot-1'])
    with pytest.raises(ValueError,match='保留规则.*调整'):k.read(old_day)
