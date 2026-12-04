"""Regression guards for visible snapshots, provenance and bounded reading."""
import json
import pytest
from smm_local.core import Archive
from smm_local.feishu_knowledge import Knowledge
from smm_local.feishu_knowledge_jobs import KnowledgeJobs
from feishu_fixture import Rig, message
from test_feishu_cloud_documents import cloud, controls, refresh


def test_all_daily_matches_and_cross_day_reply_sources(tmp_path):
    rig=Rig(Archive(tmp_path/'days.sqlite3'),tmp_path/'profile')
    rig.state['chat']['group-a']=[message('previous','group-a','previousdayunique',1704124799000),
        message('reply','group-a','twomatchesunique first',1704124800000,root='previous',parent='previous'),
        message('second','group-a','twomatchesunique second',1704124801000)]
    rig.configure();source=rig.choose('group-a')[0];rig.sync(full=True);k=Knowledge(rig.db,rig.manager)
    with rig.db.connect() as con: fence=k.controls(con,k.source(con,source['id']))
    k.start('organize',source['id'],**fence);KnowledgeJobs(rig.db,rig.manager).run_pending(once=True)
    hit=k.search('twomatchesunique',local=True)['results'][0]
    assert [m['message_id'] for m in hit['matched_messages']]==['reply','second']
    assert all(m['reference'] for m in hit['matched_messages'])
    body=k.read(hit['reference'])
    assert [m['feishu']['message_id'] for m in body['related_messages']]==['previous']
    assert body['related_messages'][0]['text']=='previousdayunique'
    assert body['related_messages'][0]['reference']
    assert body['total_messages']==2


def test_dirty_daily_snapshot_is_visible_as_pending(tmp_path):
    rig=Rig(Archive(tmp_path/'dirty.sqlite3'),tmp_path/'profile')
    rig.configure();source=rig.choose('group-a')[0];rig.sync(full=True);k=Knowledge(rig.db,rig.manager)
    with rig.db.connect() as con: fence=k.controls(con,k.source(con,source['id']))
    k.start('organize',source['id'],**fence);KnowledgeJobs(rig.db,rig.manager).run_pending(once=True)
    hit=k.search('oakrootunique',local=True)['results'][0]
    assert k.read(hit['reference'])['snapshot_state']=='ready'
    rig.state['chat']['group-a'].append(message('new','group-a','latemessageunique',9000));rig.sync(full=True)
    assert k.read(hit['reference'])['snapshot_state']=='pending_update'
    assert k.search('oakrootunique',local=True)['results'][0]['snapshot_state']=='pending_update'


def test_fixed_text_window_does_not_create_empty_loop(cloud):
    cloud.k.set_policy(cloud.source['id'],True,**controls(cloud));assert refresh(cloud)['status']=='complete'
    ref=cloud.k.search('docxheadunique',local=True)['results'][0]['reference']
    body=cloud.k.read(ref,start=0,end=3)
    assert body['start']==0 and body['end']==3 and len(body['text'])==3
    assert body['next_page_token'] is None


def test_removed_embedded_table_loses_last_qualification(cloud):
    # The Sheet is available only through a declared embed, not a direct link.
    raw=next(m for m in cloud.state['chat']['group-a'] if m['message_id']=='cloud-links')
    raw['body']['content']=json.dumps({'text':'https://tenant.feishu.cn/docx/documentOne'})
    cloud.cloud['blocks'][0]['children'].append('embedded-sheet')
    cloud.cloud['blocks'].append({'block_id':'embedded-sheet','sheet':{'token':'spreadsheetOne_sheet-first'}})
    cloud.sync(full=True);cloud.k.set_policy(cloud.source['id'],True,**controls(cloud));assert refresh(cloud)['status']=='complete'
    ref=cloud.k.search('sheetendunique',local=True)['results'][0]['reference']
    assert cloud.k.read(ref)['type']=='sheets'
    cloud.cloud['blocks'].pop();cloud.cloud['blocks'][0]['children'].pop();cloud.cloud['doc_revision']+=1
    assert refresh(cloud)['status']=='complete'
    assert cloud.k.search('sheetendunique',local=True)['results']==[]
    with pytest.raises(ValueError):cloud.k.read(ref)
