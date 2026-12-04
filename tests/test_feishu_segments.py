"""Daily boundaries, full membership, late history, replay and stable citations."""
import copy
import json
from datetime import datetime
import pytest
from smm_local.core import Archive
from smm_local.feishu_segments import date_key
from smm_local.feishu_knowledge import Knowledge
from smm_local.feishu_knowledge_jobs import KnowledgeJobs
from smm_local.federation import search_archive,read_archive
from feishu_fixture import Rig,message


@pytest.mark.parametrize('utc,expected',[
 ('2024-01-01T15:59:59.999+00:00','2024-01-01'),('2024-01-01T16:00:00.000+00:00','2024-01-02'),
 ('2024-02-28T16:00:00.000+00:00','2024-02-29'),('2024-02-29T16:00:00.000+00:00','2024-03-01'),
 ('2023-12-31T16:00:00.000+00:00','2024-01-01'),('2024-04-30T16:00:00.000+00:00','2024-05-01')])
def test_beijing_calendar_boundaries(utc,expected):
    assert date_key(int(datetime.fromisoformat(utc).timestamp()*1000))==expected


@pytest.mark.parametrize('bad',[-1,True,1.5,'1000',None,10**30])
def test_invalid_creation_time_rejected(bad):
    with pytest.raises(ValueError):date_key(bad)


def organize(rig,k,sid):
    with rig.db.connect() as con:controls=k.controls(con,k.source(con,sid))
    job=k.start('organize',sid,**controls);KnowledgeJobs(rig.db,rig.manager).run_pending(once=True)
    assert next(t for t in k.materials()['tasks'] if t['id']==job['id'])['status']=='complete'


def test_large_day_pagination_keeps_all_messages_and_next_day_identity(tmp_path):
    rig=Rig(Archive(tmp_path/'large.sqlite3'),tmp_path/'profile')
    rig.state['chat']['group-a']=[message('msg-'+str(i).zfill(3),'group-a','daykeyword 原文 '+str(i),1000+i) for i in range(153)]
    rig.configure();source=rig.choose('group-a')[0];rig.sync(full=True);k=Knowledge(rig.db,rig.manager);organize(rig,k,source['id'])
    rig.forbid=True
    hit=k.search('daykeyword',local=True)['results'];assert len(hit)==1
    ref=hit[0]['reference'];body=k.read(ref,limit=50);actual=[]
    while True:
        assert (body['start'],body['end'],body['total_messages'])==(len(actual),min(len(actual)+50,153),153)
        actual.extend((m['feishu']['message_id'],m['text']) for m in body['messages'])
        if not body['next_page_token']:break
        body=k.read(ref,page_token=body['next_page_token'],limit=50)
    assert actual==[('msg-'+str(i).zfill(3),'daykeyword 原文 '+str(i)) for i in range(153)]
    assert body['total_messages']==153 and body['next_page_token'] is None
    previous=k.read(ref,page_token=body['previous_page_token'],limit=50)
    assert (previous['start'],previous['end'],previous['total_messages'])==(100,150,153)
    assert [(m['feishu']['message_id'],m['text']) for m in previous['messages']]==[('msg-'+str(i).zfill(3),'daykeyword 原文 '+str(i)) for i in range(100,150)]


def test_history_append_edit_move_and_unmodified_references(tmp_path):
    rig=Rig(Archive(tmp_path/'history.sqlite3'),tmp_path/'profile');rig.configure();sources=rig.choose('group-a','group-b');rig.sync(full=True);k=Knowledge(rig.db,rig.manager)
    for source in sources:organize(rig,k,source['id'])
    old_b=k.search('poplarrootunique',local=True)['results'][0]['reference']
    old_a=k.search('oakrootunique',local=True)['results'][0]['reference']
    original=search_archive(rig.db,'oakrootunique',local=True)['results'][0]['matched_messages'][0]['reference']
    rig.state['chat']['group-a'].append(message('tomorrow','group-a','tomorrowunique',86400000))
    rig.sync(full=True);organize(rig,k,sources[0]['id'])
    assert k.read(old_a)['date']=='1970-01-01' and k.read(old_b)['date']=='1970-01-01'
    assert read_archive(rig.db,reference=original)['messages'][0]['text']=='群聊橡树 原始约定 oakrootunique'
    tomorrow=k.search('tomorrowunique',local=True)['results'][0];assert tomorrow['date']=='1970-01-02'
    rig.state['chat']['group-a'].append(message('late','group-a','lateunique',500))
    rig.sync(full=True);organize(rig,k,sources[0]['id'])
    with pytest.raises(ValueError):k.read(old_a)
    assert k.read(old_b)['source_id']==sources[1]['id']
    changed=k.search('lateunique',local=True)['results'][0];assert changed['date']=='1970-01-01'
    # A stable message moves from the old date into an already existing next date.
    late=rig.state['chat']['group-a'][-1];late['create_time']='86400500';late['body']['content']=json.dumps({'text':'movedunique'})
    rig.sync(full=True);organize(rig,k,sources[0]['id'])
    assert k.search('lateunique',local=True)['results']==[]
    moved=k.search('movedunique',local=True)['results'][0];assert moved['date']=='1970-01-02'
    actual=k.read(moved['reference'],limit=50)
    assert [m['feishu']['message_id'] for m in actual['messages']]==['late']
    with pytest.raises(ValueError):k.read(tomorrow['reference'])
    assert k.read(old_b)['source_id']==sources[1]['id']
