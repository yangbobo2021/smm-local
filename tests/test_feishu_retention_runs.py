"""Stable, independent message-ID ledgers for continuous-bot retention."""
import json

import pytest

from smm_local.core import Archive
from feishu_fixture import Rig, message


def bot(index, created, *, chat='group-a', thread=None):
    text=f'prefixanchor{index} '+('正文abc ' * 70)+f'TAILONLY{index}'
    raw=message('bot-'+str(index),chat,text,created,thread=thread)
    raw['sender']={'id':'bot-author-'+str(index%2),'id_type':'app_id','sender_type':'app','is_agent':False}
    return raw,text


def setup(tmp_path, rows):
    rig=Rig(Archive(tmp_path/'runs.sqlite3'),tmp_path/'cli')
    rig.state['chat']['group-a']=rows
    rig.state['thread']={}
    rig.state['page_size']=2
    rig.configure();source=rig.choose('group-a')[0]
    return rig,source


def check(rig, source, expected):
    messages=rig.db.read(source['conversation_id'])['messages']
    actual={m['feishu']['message_id']:m for m in messages}
    assert set(actual)==set(expected)
    assert {mid:m['text'] for mid,m in actual.items()}==expected
    for mid,text in expected.items():
        if mid.startswith('bot-'):
            assert actual[mid]['feishu']['author_type']=='app'
            assert actual[mid]['feishu']['retention']['state']==('truncated' if text else 'omitted')
    with rig.db.connect() as con:
        raws={r['message_id']:r['raw'] for r in con.execute('SELECT message_id,raw FROM feishu_message_metadata WHERE source=?',(source['id'],))}
    for mid,text in expected.items():
        if mid.startswith('bot-') and not text:
            assert 'prefixanchor'+mid.removeprefix('bot-') not in raws[mid]
    return messages


@pytest.mark.parametrize('case',[4,5,6,13,'user','system','unknown','empty','midnight','threads','duplicate','ties'])
def test_grouped_run_ledger(tmp_path,case):
    n=case if isinstance(case,int) else 4 if case=='duplicate' else 9 if case=='threads' else 6 if case=='midnight' else 5
    pairs=[bot(i,1767283200000+i*10) for i in range(n)]
    rows=[r for r,_ in pairs]
    expected={r['message_id']:text[:300] for r,text in pairs}
    if isinstance(case,int) and n>=5 or case=='ties':
        expected={r['message_id']:text[:300] if i in {0,n-1} else '' for i,(r,text) in enumerate(pairs)}
    if case in {'user','system','unknown','empty'}:
        breaker=message('breaker','group-a','' if case in {'system','empty'} else 'break marker',1767283200015,
                        kind='system' if case=='system' else 'text')
        if case in {'unknown','empty'}:breaker['sender']={}
        if case=='system':breaker['sender']={'id':'bot','id_type':'app_id','sender_type':'app'}
        rows.insert(2,breaker)
        expected['breaker']='' if case in {'system','empty'} else 'break marker'
    if case=='midnight':
        # Independent UTC+08 midnight: 2026-01-02 00:00, exact +/-1ms.
        boundary=1767283200000
        for i,row in enumerate(rows):
            row['create_time']=str(boundary-3+i if i<3 else boundary+i-3)
    if case=='threads':
        for i,row in enumerate(rows):
            if i<6:row['thread_id']='thread-independent-'+str(i//3)
    if case=='ties':
        for row in rows:row['create_time']='1767283200000'
        rows=[rows[i] for i in [3,0,4,2,1]]
    if case=='duplicate':
        rows.insert(2,dict(rows[1]))
    rig,source=setup(tmp_path,rows)
    assert rig.sync(full=True)['status']=='complete'
    result=check(rig,source,expected)
    independent_order=sorted({r['message_id']:(int(r['create_time']),r['message_id']) for r in rows},
                             key=lambda mid:next((int(r['create_time']),mid) for r in rows if r['message_id']==mid))
    assert [m['feishu']['message_id'] for m in result]==independent_order


def test_append_replaces_previous_last(tmp_path):
    pairs=[bot(i,1000+i*10) for i in range(6)]
    rig,source=setup(tmp_path,[r for r,_ in pairs[:4]])
    for n in [4,5,6]:
        rig.state['chat']['group-a']=[r for r,_ in pairs[:n]]
        assert rig.sync(full=True)['status']=='complete'
        expected={r['message_id']:text[:300] if n<5 or i in {0,n-1} else '' for i,(r,text) in enumerate(pairs[:n])}
        check(rig,source,expected)
    rig.forbid=True
    check(rig,source,expected)
