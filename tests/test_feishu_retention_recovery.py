"""Late arrival restores needed prefixes only during an explicitly requested sync."""
import copy
import json

from smm_local.feishu_knowledge import Knowledge
from smm_local.feishu_knowledge_jobs import KnowledgeJobs
from test_feishu_retention_runs import bot, setup
from feishu_fixture import message
from feishu_retention_scan import scan_db,scan_files


def organize(rig,source,k):
    with rig.db.connect() as con:controls=k.controls(con,k.source(con,source['id']))
    task=k.start('organize',source['id'],**controls)
    KnowledgeJobs(rig.db,rig.manager).run_pending(once=True)
    assert next(t for t in k.materials()['tasks'] if t['id']==task['id'])['status']=='complete'


def versions(db):
    with db.connect() as con:
        return {'messages':[(r[0],r[1]) for r in con.execute('SELECT message_id,version FROM feishu_message_metadata ORDER BY message_id')],
                'days':[(r[0],r[1]) for r in con.execute('SELECT id,version FROM feishu_days ORDER BY id')]}


def test_late_human_restores_from_explicit_point_reads(tmp_path):
    pairs=[bot(i,1000+i*10) for i in range(5)]
    rig,source=setup(tmp_path,[r for r,_ in pairs])
    assert rig.sync(full=True)['status']=='complete'
    initial={r['message_id']:text[:300] if i in {0,4} else '' for i,(r,text) in enumerate(pairs)}
    initial_messages=rig.db.read(source['conversation_id'])['messages']
    assert {m['feishu']['message_id']:m['text'] for m in initial_messages}==initial
    assert {m['feishu']['message_id'] for m in initial_messages if m['feishu']['retention']['state']=='omitted'}=={'bot-1','bot-2','bot-3'}
    k=Knowledge(rig.db,rig.manager);organize(rig,source,k)
    assert k.search('prefixanchor1',local=True)['results']==[]
    initial_hits=k.search('prefixanchor0',local=True)['results'];assert len(initial_hits)==1
    initial_day=k.read(initial_hits[0]['reference'],limit=50)
    assert [m['feishu']['message_id'] for m in initial_day['messages']]==['bot-0','bot-1','bot-2','bot-3','bot-4']
    assert {m['feishu']['message_id']:m['text'] for m in initial_day['messages']}==initial
    assert {m['feishu']['message_id'] for m in initial_day['messages'] if m['feishu']['retention']['state']=='omitted'}=={'bot-1','bot-2','bot-3'}
    human=message('late-human','group-a','迟到用户 保持完整',1015)
    rig.state['chat']['group-a']=[pairs[0][0],human,pairs[-1][0]]
    rig.state['point']={r['message_id']:copy.deepcopy(r) for r,_ in pairs[1:-1]}
    before_calls=len(rig.calls)
    task=rig.sync(full=True);assert task['status']=='complete',task
    point_paths={cmd[cmd.index('GET')+1] for cmd in rig.calls[before_calls:] if 'GET' in cmd and any('/open-apis/im/v1/messages/bot-' in arg for arg in cmd)}
    assert point_paths=={'/open-apis/im/v1/messages/bot-'+str(i) for i in [1,2,3]}
    expected={r['message_id']:text[:300] for r,text in pairs};expected['late-human']='迟到用户 保持完整'
    actual=rig.db.read(source['conversation_id'])['messages']
    assert {m['feishu']['message_id']:m['text'] for m in actual}==expected
    def check_after():
        rig.forbid=True
        hits=k.search('prefixanchor1',local=True)['results'];assert len(hits)==1
        page=k.read(hits[0]['reference'],limit=50)
        if page['previous_page_token']:page=k.read(hits[0]['reference'],page_token=page['previous_page_token'],limit=50)
        assert [m['feishu']['message_id'] for m in page['messages']]==['bot-0','bot-1','late-human','bot-2','bot-3','bot-4']
        assert {m['feishu']['message_id']:m['text'] for m in page['messages']}==expected
        assert {m['feishu']['message_id']:m['text'] for m in rig.db.read(source['conversation_id'])['messages']}==expected
        for i in range(5):
            assert scan_db(rig.db.db_path,'TAILONLY'+str(i))==[]
            assert scan_files(tmp_path,'TAILONLY'+str(i))==[]
    check_after()
    first=versions(rig.db);rig.forbid=False
    assert rig.sync(full=True)['status']=='complete'
    assert versions(rig.db)==first
    check_after()
