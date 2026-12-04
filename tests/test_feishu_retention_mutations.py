"""Explicit unknown identity, cleared scope and failed point reads are distinct."""
import copy
import json

import pytest

from smm_local.feishu_knowledge import Knowledge
from test_feishu_retention_runs import bot,setup
from test_feishu_retention_recovery import organize,versions
from feishu_fixture import message
from feishu_retention_scan import scan_db


@pytest.mark.parametrize('case',['thread','date','user','unknown','system','missing_sender','denied_point'])
def test_mutated_run_retains_correct_scope(tmp_path,case):
    pairs=[bot(i,1000+i*10,thread='topic-a' if case=='thread' else None) for i in range(5)]
    rig,source=setup(tmp_path,[copy.deepcopy(r) for r,_ in pairs])
    assert rig.sync(full=True)['status']=='complete'
    k=Knowledge(rig.db,rig.manager);organize(rig,source,k)
    initial={r['message_id']:text[:300] if i in {0,4} else '' for i,(r,text) in enumerate(pairs)}
    assert {m['feishu']['message_id']:m['text'] for m in rig.db.read(source['conversation_id'])['messages']}==initial
    ref=k.search('prefixanchor0',local=True)['results'][0]['reference']
    assert {m['feishu']['message_id']:m['text'] for m in k.read(ref,limit=50)['messages']}==initial
    rows=[copy.deepcopy(r) for r,_ in pairs];changed=rows[2]
    expected={r['message_id']:text[:300] for r,text in pairs}
    if case=='thread':changed['thread_id']=None
    if case=='date':changed['create_time']=str(1000+2*10+24*60*60*1000)
    if case=='user':
        changed['sender']={'id':'human','id_type':'open_id','sender_type':'user'};expected['bot-2']=pairs[2][1]
    if case=='unknown':changed['sender']={};expected['bot-2']=pairs[2][1]
    if case=='system':changed['msg_type']='system';expected['bot-2']=''
    if case=='missing_sender':del changed['sender'];expected=initial
    if case=='denied_point':
        rows=[rows[0],message('late-human','group-a','迟到用户，补取失败不得发布',1015),rows[-1]]
    rig.state['chat']['group-a']=rows;old_versions=versions(rig.db)
    before_calls=len(rig.calls)
    task=rig.sync(full=True)
    if case=='denied_point':
        assert task['status']=='failed',task
        requested={cmd[cmd.index('GET')+1] for cmd in rig.calls[before_calls:] if 'GET' in cmd}
        assert requested & {'/open-apis/im/v1/messages/bot-'+str(i) for i in [1,2,3]}
        assert {m['feishu']['message_id']:m['text'] for m in rig.db.read(source['conversation_id'])['messages']}==initial
        assert versions(rig.db)==old_versions
        assert {m['feishu']['message_id']:m['text'] for m in k.read(ref,limit=50)['messages']}==initial
        state=next(s for s in rig.manager.status()['sources'] if s['id']==source['id'])
        assert state['status']=='failed' and json.loads(state['error'])['code']=='retention_missing'
        with rig.db.connect() as con:
            assert con.execute('SELECT cursor FROM feishu_sources WHERE id=?',(source['id'],)).fetchone()[0] is None
    else:
        assert task['status']=='complete',task
        def check():
            actual=rig.db.read(source['conversation_id'])['messages']
            assert {m['feishu']['message_id']:m['text'] for m in actual}==expected
            ledger={row['message_id']:row for row in rows}
            expected_order=sorted(ledger,key=lambda mid:(int(ledger[mid]['create_time']),mid))
            assert [m['feishu']['message_id'] for m in actual]==expected_order
            for m in actual:
                f=m['feishu'];row=ledger[f['message_id']];index=int(f['message_id'].split('-')[-1])
                original=pairs[index][0]
                author=case if index==2 and case in {'user','unknown','system'} else 'app'
                assert f['author_type']==author
                assert f['sender']==row.get('sender',original['sender'])
                assert f['create_time_ms']==int(row['create_time'])
                assert f['thread_id']==row.get('thread_id')
                assert f['retention']['state']==('omitted' if author=='app' and not expected[f['message_id']] else 'truncated' if author=='app' else 'full')
                assert f['retention']['legacy_protected'] is False
            target=next(m for m in actual if m['feishu']['message_id']=='bot-2')
            if case=='thread':assert target['feishu']['thread_id'] is None
            if case in {'user','unknown','system'}:assert target['feishu']['author_type']==case
            if case=='missing_sender':
                assert target['feishu']['author_type']=='app' and target['feishu']['identity_state']=='previous_verified'
            with rig.db.connect() as con:
                raw=json.loads(con.execute("SELECT raw FROM feishu_message_metadata WHERE message_id='bot-2'").fetchone()[0])
            if case in {'unknown','system','user'}:assert raw==changed
            days=[('prefixanchor0','1970-01-01',{mid:text for mid,text in expected.items() if mid!='bot-2'}),
                  ('prefixanchor2','1970-01-02',{'bot-2':expected['bot-2']})] if case=='date' else [('prefixanchor0','1970-01-01',expected)]
            day_ids=[]
            for query,date,subset in days:
                hits=k.search(query,local=True)['results'];assert len(hits)==1
                hit=hits[0];assert hit['kind']=='day' and hit['date']==date
                page=k.read(hit['reference'],limit=50);assert page['date']==date
                assert {m['feishu']['message_id']:m['text'] for m in page['messages']}==subset
                assert [m['feishu']['message_id'] for m in page['messages']]==[mid for mid in expected_order if mid in subset]
                for m in page['messages']:
                    source_m=next(item for item in actual if item['feishu']['message_id']==m['feishu']['message_id'])
                    for field in ['sender','author_type','thread_id','create_time_ms','retention']:
                        assert m['feishu'][field]==source_m['feishu'][field]
                day_ids.append(hit['id'])
            assert len(set(day_ids))==len(days)
            for i in range(5):
                if i==2 and case in {'user','unknown','system'}:continue
                assert scan_db(rig.db.db_path,'TAILONLY'+str(i))==[]
        check();first=versions(rig.db)
        assert rig.sync(full=True)['status']=='complete'
        assert versions(rig.db)==first
        rig.forbid=True;check()
