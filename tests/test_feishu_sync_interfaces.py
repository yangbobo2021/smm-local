"""Control protocols use cached versions and preserve private import atomicity."""
import json
import pytest
from fastapi.testclient import TestClient
from smm_local.api import create_app
from smm_local.core import Archive
from smm_local.feishu_auth import Auth
from smm_local.feishu_policy import Policy
from smm_local.feishu_cli import FeishuError
from feishu_fixture import Rig


def test_private_import_previews_are_single_use_atomic_and_bound(tmp_path):
    rig=Rig(Archive(tmp_path/'archive.sqlite3'),tmp_path/'profile');rig.configure();rig.choose('group-a','group-b')
    policy=Policy(rig.manager);data=policy.export();ids=[p['source_id'] for p in data['sources']]
    data['sources'][0]['state']='paused';data['sources'][1]['state']='excluded'
    path=tmp_path/'private.json';path.write_text(json.dumps(data))
    before=len(rig.calls);p=policy.preview(data,files=[path])
    assert {s['state'] for s in policy.list()}=={'sync'} and len(rig.calls)==before
    assert p['pull_started'] is False and p['history_deleted'] is False
    path.write_text('{}')
    with pytest.raises(FeishuError,match='变化'):policy.confirm(p['preview_token'])
    assert {s['state'] for s in policy.list()}=={'sync'}
    path.write_text(json.dumps(data));p=policy.preview(data,files=[path])
    old=policy.list()[1];policy.set(old['source_id'],'paused',old['revision_token'])
    with pytest.raises(FeishuError,match='变化'):policy.confirm(p['preview_token'])
    assert next(s for s in policy.list() if s['source_id']==ids[0])['state']=='sync'
    p=policy.preview(data,files=[path]);assert policy.confirm(p['preview_token'])['status']=='applied'
    assert {s['source_id']:s['state'] for s in policy.list()}==dict(zip(ids,['paused','excluded']))
    with pytest.raises(FeishuError):policy.confirm(p['preview_token'])
    assert len(rig.calls)==before
    unknown=json.loads(json.dumps(data));unknown['sources'][1]['chat_id']='synthetic-wrong-chat'
    with pytest.raises(FeishuError):policy.preview(unknown)


def test_http_controls_use_displayed_revisions_and_queries_never_read_upstream(tmp_path,monkeypatch):
    db=Archive(tmp_path/'archive.sqlite3');rig=Rig(db,tmp_path/'profile');rig.configure();rig.choose('human-dm')
    monkeypatch.setattr('smm_local.feishu.FeishuCLI',rig.factory)
    with TestClient(create_app(db,auto_sync=False,sync_on_start=False)) as client:
        before=len(rig.calls)
        status=client.get('/api/feishu/status').json();ar=status['auto']['revision_token'];br=status['auth']['binding_revision_token']
        policies=client.get('/api/feishu/policy').json();p=policies[0];sid=p['source_id']
        for url in ['/api/feishu/auto/status','/api/feishu/auth/status','/api/feishu/policy','/api/feishu/errors','/api/feishu/errors/export']:
            assert client.get(url).status_code==200
        assert len(rig.calls)==before
        assert client.get('/feishu-sync.js').status_code==200
        assert client.post('/api/feishu/sync',json={}).status_code==422
        assert client.post('/api/feishu/auto/start',json={'expected_revision':ar,'interval_seconds':True}).status_code==422
        assert client.post('/api/feishu/auto/start',json={'expected_revision':ar,'min_free_mib':3071}).status_code==400
        assert client.patch('/api/feishu/policy/'+sid,json={'state':'paused','expected_revision':p['revision_token']}).status_code==200
        assert client.post('/api/feishu/sync',json={'source_id':sid,'expected_revision':ar}).json()['error']['code']=='policy_blocked'
        assert client.post('/api/feishu/sync',json={'expected_revision':ar}).json()['status']=='no_work'
        assert client.patch('/api/feishu/policy/'+sid,json={'state':'sync','expected_revision':p['revision_token']}).status_code==409
        assert client.post('/api/feishu/auto/stop',json={}).status_code==200
        assert client.post('/api/feishu/auto/start',json={'expected_revision':ar}).status_code==409
        assert len(rig.calls)==before
        assert client.get('/api/feishu/policy?profile=wrong').status_code==400
        exported=client.get('/api/feishu/policy/export').json()
        exported['sources'][0]['state']='excluded'
        preview=client.post('/api/feishu/policy/import/preview',json={'payload':exported,'binding_revision_token':br})
        assert preview.status_code==200,preview.text
        confirmed=client.post('/api/feishu/policy/import/confirm',json={'preview_token':preview.json()['preview_token']})
        assert confirmed.status_code==200,confirmed.text
        assert client.get('/api/feishu/policy').json()[0]['state']=='excluded'
        assert len(rig.calls)==before
        assert client.post('/api/feishu/auth/disconnect',json={'expected_binding_revision':br}).status_code==200
        assert client.post('/api/feishu/auth/disconnect',json={'expected_binding_revision':br}).status_code==409
