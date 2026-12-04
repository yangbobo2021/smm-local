"""010 public daily-knowledge contracts, with independent expected message IDs."""
import time
from fastapi.testclient import TestClient
from smm_local.api import create_app
from smm_local.core import Archive
from feishu_fixture import Rig, message


def test_daily_api_boundary_full_members_and_offline_refs(tmp_path, monkeypatch):
    rig = Rig(Archive(tmp_path / 'knowledge.sqlite3'), tmp_path / 'profile')
    rig.state['chat'] = {
        'group-a': [message('before', 'group-a', 'beforemidnightunique', 1704124799999),
                    message('after', 'group-a', 'aftermidnightunique', 1704124800000),
                    message('tie-b', 'group-a', 'dailysharedunique second', 1704124800001),
                    message('tie-a', 'group-a', 'dailysharedunique first', 1704124800001)],
        'group-b': [message('other', 'group-b', 'otherconversationunique', 1704124800000)]}
    rig.configure(); sources = rig.choose('group-a', 'group-b'); rig.sync(full=True)
    monkeypatch.setattr('smm_local.feishu.FeishuCLI', rig.factory)
    rig.forbid = True
    with TestClient(create_app(rig.db, auto_sync=False, sync_on_start=False)) as api:
        organized=[]
        for source in sources:
            cfg = rig.manager.config()
            response = api.post('/api/feishu/organize', json={
                'source_id': source['id'], 'account_key': cfg['account_key'],
                'configuration_revision': cfg['revision'], 'source_generation': source['generation'],
                'policy_revision': 0})
            assert response.status_code == 200, response.text
            organized.append(response.json()['id'])
        deadline = time.monotonic() + 30
        while True:
            response = api.post('/api/feishu/knowledge/search', json={'query': 'dailysharedunique', 'local': True})
            assert response.status_code == 200, response.text
            hits = response.json()['results']
            tasks={t['id']:t for t in api.get('/api/feishu/materials').json()['tasks']}
            assert all(tasks[tid]['status'] not in {'failed','stopped'} for tid in organized),tasks
            if (hits and all(tasks[tid]['status']=='complete' for tid in organized)) or time.monotonic() >= deadline: break
            time.sleep(.02)
        assert len(hits) == 1
        hit = hits[0]
        assert hit['kind'] == 'day' and hit['date'] == '2024-01-02'
        assert hit['source_id'] == sources[0]['id']
        read = api.post('/api/feishu/knowledge/read', json={'reference': hit['reference'], 'limit': 2})
        assert read.status_code == 200, read.text
        body = read.json()
        assert [m['feishu']['message_id'] for m in body['messages']] == ['tie-a', 'tie-b']
        previous = api.post('/api/feishu/knowledge/read', json={
            'reference': hit['reference'], 'page_token': body['previous_page_token'], 'limit': 2}).json()
        assert [m['feishu']['message_id'] for m in previous['messages']] == ['after', 'tie-a']
        assert [m['text'] for m in previous['messages']] == ['aftermidnightunique', 'dailysharedunique first']
        # Each adjacent day and another conversation must keep its own identity.
        for query, date, sid, mid in [('beforemidnightunique', '2024-01-01', sources[0]['id'], 'before'),
                                       ('otherconversationunique', '2024-01-02', sources[1]['id'], 'other')]:
            result = api.post('/api/feishu/knowledge/search', json={'query': query, 'local': True}).json()['results']
            assert len(result) == 1
            assert (result[0]['date'], result[0]['source_id']) == (date, sid)
            original = api.post('/api/feishu/knowledge/read', json={'reference': result[0]['reference']}).json()
            assert [m['feishu']['message_id'] for m in original['messages']] == [mid]
        rig.manager.remove(sources[0]['id'])
        assert api.post('/api/feishu/knowledge/read', json={'reference': hit['reference']}).status_code == 400
        assert api.post('/api/feishu/knowledge/search', json={'query': 'dailysharedunique', 'local': True}).json()['results'] == []
