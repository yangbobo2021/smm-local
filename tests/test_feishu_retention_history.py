"""Re-admission cannot leave discarded bot content in hidden old generations."""
import json

from smm_local.feishu_knowledge import Knowledge
from test_feishu_retention_runs import bot,setup
from test_feishu_retention_recovery import organize
from feishu_retention_scan import scan_db


def test_hidden_generation_drops_newly_omitted_body(tmp_path):
    pairs=[bot(i,1000+i*10) for i in range(6)]
    rig,source=setup(tmp_path,[r for r,_ in pairs[:4]])
    assert rig.sync(full=True)['status']=='complete'
    k=Knowledge(rig.db,rig.manager);organize(rig,source,k)
    with rig.db.connect() as con:
        original=[dict(r) for r in con.execute('SELECT id,generation,payload FROM feishu_days WHERE source=?',(source['id'],))]
        assert len(original)==1 and 'prefixanchor1' in original[0]['payload']
    rig.manager.remove(source['id']);readded=rig.choose('group-a')[0]
    p=next(p for p in rig.manager.policy_list() if p['source_id']==source['id'])
    rig.manager.policy_set(source['id'],'sync',p['revision_token'])
    readded=next(s for s in rig.manager.status()['sources'] if s['id']==source['id'])
    assert readded['generation']!=source['generation'] and readded['id']==source['id']
    for n in (5,6):
        rig.state['chat']['group-a']=[r for r,_ in pairs[:n]]
        assert rig.sync(full=True)['status']=='complete'
        expected={r['message_id']:text[:300] if i in (0,n-1) else '' for i,(r,text) in enumerate(pairs[:n])}
        assert {m['feishu']['message_id']:m['text'] for m in rig.db.read(source['conversation_id'])['messages']}==expected
        for i in range(1,n-1):assert scan_db(rig.db.db_path,'prefixanchor'+str(i))==[]
        with rig.db.connect() as con:
            old=con.execute('SELECT payload FROM feishu_days WHERE id=?',(original[0]['id'],)).fetchone()
            assert old is not None,'do not solve this by deleting the historical day identity'
            assert json.loads(old[0])['messages'][0]['text']==pairs[0][1][:300]
    rig.forbid=True
    assert scan_db(rig.db.db_path,'prefixanchor4')==[]
