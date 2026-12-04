"""Regression guards for visible snapshots, provenance and bounded reading."""
import json
import pytest
from smm_local.core import Archive
from smm_local.feishu_knowledge import Knowledge
from smm_local import references
from smm_local.feishu_knowledge_jobs import KnowledgeJobs
from feishu_fixture import Rig, message
from test_feishu_cloud_documents import cloud, controls, refresh


def test_empty_saved_history_does_not_publish_an_empty_day(tmp_path):
    rig=Rig(Archive(tmp_path/'empty.sqlite3'),tmp_path/'profile');rig.state['chat']['group-a']=[]
    rig.configure();source=rig.choose('group-a')[0];rig.sync(full=True);k=Knowledge(rig.db,rig.manager)
    with rig.db.connect() as con:fence=k.controls(con,k.source(con,source['id']))
    job=k.start('organize',source['id'],**fence);KnowledgeJobs(rig.db,rig.manager).run_pending(once=True)
    assert next(t for t in k.materials()['tasks'] if t['id']==job['id'])['status']=='complete'
    with rig.db.connect() as con:assert con.execute('SELECT count(*) FROM feishu_days').fetchone()[0]==0


def test_all_daily_matches_and_cross_day_reply_sources(tmp_path):
    rig=Rig(Archive(tmp_path/'days.sqlite3'),tmp_path/'profile')
    rig.state['chat']['group-a']=[message('root-previous','group-a','rootdayunique',1704124798000),message('parent-previous','group-a','parentdayunique',1704124799000),
        message('reply','group-a','twomatchesunique first',1704124800000,root='root-previous',parent='parent-previous'),
        message('second','group-a','twomatchesunique second',1704124801000)]
    rig.configure();source=rig.choose('group-a')[0];rig.sync(full=True);k=Knowledge(rig.db,rig.manager)
    with rig.db.connect() as con: fence=k.controls(con,k.source(con,source['id']))
    k.start('organize',source['id'],**fence);KnowledgeJobs(rig.db,rig.manager).run_pending(once=True)
    hit=k.search('twomatchesunique',local=True)['results'][0]
    assert [m['message_id'] for m in hit['matched_messages']]==['reply','second']
    for mid,expected in [('reply','twomatchesunique first'),('second','twomatchesunique second')]:
        ref=next(m['reference'] for m in hit['matched_messages'] if m['message_id']==mid)
        original=references.read(rig.db,ref)['messages']
        assert [(m['feishu']['message_id'],m['text']) for m in original]==[(mid,expected)]
    body=k.read(hit['reference'])
    assert {m['feishu']['message_id']:m['text'] for m in body['related_messages']}=={'root-previous':'rootdayunique','parent-previous':'parentdayunique'}
    for m in body['related_messages']:
        original=references.read(rig.db,m['reference'])['messages']
        assert [(n['feishu']['message_id'],n['text']) for n in original]==[(m['feishu']['message_id'],m['text'])]
    assert body['total_messages']==2


def test_dirty_daily_snapshot_is_visible_as_pending(tmp_path):
    rig=Rig(Archive(tmp_path/'dirty.sqlite3'),tmp_path/'profile')
    rig.configure();source=rig.choose('group-a')[0];rig.sync(full=True);k=Knowledge(rig.db,rig.manager)
    with rig.db.connect() as con: fence=k.controls(con,k.source(con,source['id']))
    k.start('organize',source['id'],**fence);KnowledgeJobs(rig.db,rig.manager).run_pending(once=True)
    hit=k.search('oakrootunique',local=True)['results'][0]
    body=k.read(hit['reference']);assert body['snapshot_state']=='ready'
    assert (body['start'],body['end'],body['total_messages'])==(0,6,6)
    rig.state['chat']['group-a'].append(message('new','group-a','latemessageunique',9000));rig.sync(full=True)
    assert k.read(hit['reference'])['snapshot_state']=='pending_update'
    assert k.search('oakrootunique',local=True)['results'][0]['snapshot_state']=='pending_update'


def test_fixed_text_window_does_not_create_empty_loop(cloud):
    cloud.k.set_policy(cloud.source['id'],True,**controls(cloud));assert refresh(cloud)['status']=='complete'
    ref=cloud.k.search('docxheadunique',local=True)['results'][0]['reference']
    body=cloud.k.read(ref,start=0,end=3)
    assert body['start']==0 and body['end']==3 and len(body['text'])==3
    assert body['text']=='文档开'
    assert body['next_page_token'] is None
    assert body['previous_page_token'] is None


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


def test_default_text_pages_previous_last_empty_and_wrong_token(cloud):
    intro='docxheadunique '+''.join(f'独立行{i:05d}。' for i in range(3000))
    cloud.cloud['blocks'][1]['text']['elements'][0]['text_run']['content']=intro
    expected=intro+'\n表内原文 docxcellunique\n零点发布约定\n文档末尾 docxtailunique'
    cloud.k.set_policy(cloud.source['id'],True,**controls(cloud));assert refresh(cloud)['status']=='complete'
    ref=cloud.k.search('docxheadunique',local=True)['results'][0]['reference']
    cloud.forbid=True
    first=cloud.k.read(ref);assert first['text']==expected[:10000] and first['previous_page_token'] is None
    second=cloud.k.read(ref,page_token=first['next_page_token']);assert second['text']==expected[10000:20000]
    third=cloud.k.read(ref,page_token=second['next_page_token']);assert third['text']==expected[20000:30000]
    if third['next_page_token']:
        last=cloud.k.read(ref,page_token=third['next_page_token']);assert last['text']==expected[30000:]
        previous=cloud.k.read(ref,page_token=last['previous_page_token']);assert previous['text']==third['text']
    else:
        last=third
    previous=cloud.k.read(ref,page_token=third['previous_page_token']);assert previous['text']==second['text']
    assert last['next_page_token'] is None
    empty=cloud.k.read(ref,start=len(expected),end=len(expected));assert empty['text']=='' and empty['start']==empty['end']==len(expected)
    assert empty['next_page_token'] is None and empty['previous_page_token'] is None
    window=cloud.k.read(ref,start=17,end=257);assert window['text']==expected[17:257]
    assert window['next_page_token'] is None and window['previous_page_token'] is None
    other=cloud.k.search('sheetendunique',local=True)['results'][0]['reference']
    for wrong,options in [(other,{}),(ref,{'limit':21})]:
        with pytest.raises(ValueError):cloud.k.read(wrong,page_token=first['next_page_token'],**options)

    # Keep the payload parseable and corrupt only its signature.
    for token,options in [(ref,{}),(ref,{'page_token':first['next_page_token']})]:
        original=options.get('page_token',token)
        wrong=original[:-1]+('A' if original[-1]!='A' else 'B')
        if options:
            with pytest.raises(ValueError):cloud.k.read(token,page_token=wrong)
        else:
            with pytest.raises(ValueError):cloud.k.read(wrong)
