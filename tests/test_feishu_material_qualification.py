"""Saved link discovery, independent associations and changing read fences."""
import json
import pytest
from smm_local.feishu_materials import targets, target_details, eligible
from smm_local.feishu_knowledge_jobs import KnowledgeJobs
from smm_local import references
from smm_local.archive_protocol import digest
from feishu_fixture import message
from test_feishu_cloud_documents import cloud, controls, refresh


def test_saved_share_urls_hidden_targets_and_unsafe_links():
    body={'text':'https://tenant.feishu.cn/docx/one#block-a',
          'post':{'content':[[{'tag':'a','text':'同名显示','href':'https://tenant.feishu.cn/sheets/two?sheet=tab2'}]]},
          'interactive':{'elements':[{'tag':'button','url':'https://tenant.feishu.cn/base/three?table=tbl&view=view'}]},
          'wiki':'https://tenant.feishu.cn/wiki/four',
          'legacy':'https://tenant.feishu.cn/docs/old',
          'bad':['http://tenant.feishu.cn/docx/no','https://feishu.cn.evil.test/docx/no',
                 'https://x:secret@tenant.feishu.cn/docx/no','https://tenant.feishu.cn:bad/docx/no',
                 'https://tenant.feishu.cn/docx/no/extra']}
    raw={'body':{'content':json.dumps(body)}}
    assert targets(raw)==[('bitable','three'),('docx','one'),('sheets','two'),('unsupported:docs','old'),('wiki','four')]
    assert target_details(raw)['sheets','two']==['https://tenant.feishu.cn/sheets/two?sheet=tab2']


def test_unsupported_reference_is_visible_without_resource_reads(cloud):
    cloud.state['chat']['group-a'].append(message('legacy','group-a','https://tenant.feishu.cn/docs/old',8000))
    cloud.sync(full=True);calls=len(cloud.calls)
    resource=next(r for r in cloud.k.materials()['resources'] if r['type']=='unsupported:docs')
    assert resource['status']=='unsupported' and resource['error']
    assert len(cloud.calls)==calls
    cloud.k.set_policy(cloud.source['id'],True,**controls(cloud));assert refresh(cloud)['status']=='failed'
    assert not any('/docs/' in str(args) for args in cloud.calls[calls:])
    assert cloud.k.search('docxcellunique',local=True)['results']


def test_shared_resource_survives_one_source_then_last_withdrawal(cloud):
    other=cloud.choose('group-b')[0]
    cloud.state['chat']['group-b'].append(message('shared','group-b','https://tenant.feishu.cn/docx/documentOne',9000))
    cloud.sync(full=True);cloud.k.set_policy(cloud.source['id'],True,**controls(cloud));assert refresh(cloud)['status']=='complete'
    hit=cloud.k.search('docxcellunique',local=True)['results'][0];ref=hit['reference']
    assert set(hit['source_ids'])=={cloud.source['id'],other['id']}
    cloud.manager.remove(cloud.source['id'])
    assert cloud.k.read(ref)['source_ids']==[other['id']]
    assert cloud.k.search('docxcellunique',local=True)['results'][0]['id']==hit['id']
    cloud.manager.remove(other['id'])
    with pytest.raises(ValueError):cloud.k.read(ref)
    assert cloud.k.search('docxcellunique',local=True)['results']==[]
    # A new continuous source generation cannot revive the old citation.
    cloud.choose('group-b')
    policy=next(p for p in cloud.manager.policy_list() if p['source_id']==other['id'])
    assert policy['state']=='excluded'  # add no longer clears the user's choice.
    cloud.manager.policy_set(other['id'],'sync',policy['revision_token'])
    cloud.sync(full=True)
    with pytest.raises(ValueError):cloud.k.read(ref)
    assert cloud.k.search('docxcellunique',local=True)['results']==[]


def test_association_pages_cover_all_dates_and_bind_resource(cloud):
    for i in range(4):
        cloud.state['chat']['group-a'].append(message('assoc-'+str(i),'group-a','https://tenant.feishu.cn/docx/documentOne',1704124800000+i*86400000))
    cloud.sync(full=True);cloud.k.set_policy(cloud.source['id'],True,**controls(cloud));assert refresh(cloud)['status']=='complete'
    ref=cloud.k.search('docxcellunique',local=True)['results'][0]['reference']
    page=cloud.k.read(ref,limit=2);actual=[];next_token=page['next_associations_page_token']
    while True:
        actual.extend(page['associations'])
        if not page['next_associations_page_token']:break
        page=cloud.k.read(ref,limit=2,associations_page_token=page['next_associations_page_token'])
    assert {a['message_id'] for a in actual}=={'cloud-links','assoc-0','assoc-1','assoc-2','assoc-3'}
    assert len(actual)==len({a['message_id'] for a in actual})==page['associations_total']==5
    assert {a['date'] for a in actual}=={'1970-01-01','2024-01-02','2024-01-03','2024-01-04','2024-01-05'}
    for association in actual:
        original=references.read(cloud.db,association['message_reference'])['messages']
        assert [m['feishu']['message_id'] for m in original]==[association['message_id']]
    with pytest.raises(ValueError):cloud.k.read(ref,limit=3,associations_page_token=next_token)
    other=cloud.k.search('sheetendunique',local=True)['results'][0]['reference']
    with pytest.raises(ValueError):cloud.k.read(other,limit=2,associations_page_token=next_token)
    changed=cloud.state['chat']['group-a'][-1];changed['body']['content']=json.dumps({'text':'https://tenant.feishu.cn/docx/another'})
    cloud.sync(full=True)
    with pytest.raises(ValueError):cloud.k.read(ref,limit=2,associations_page_token=next_token)


def test_one_message_two_parents_keep_independent_embedded_edges(cloud):
    raw=next(m for m in cloud.state['chat']['group-a'] if m['message_id']=='cloud-links')
    raw['body']['content']=json.dumps({'text':'https://tenant.feishu.cn/docx/documentOne https://tenant.feishu.cn/docx/documentTwo'})
    cloud.cloud['blocks'][0]['children'].append('embedded')
    cloud.cloud['blocks'].append({'block_id':'embedded','sheet':{'token':'spreadsheetOne_sheet-first'}})
    cloud.sync(full=True);cloud.k.set_policy(cloud.source['id'],True,**controls(cloud));assert refresh(cloud)['status']=='complete'
    hit=cloud.k.search('sheetendunique',local=True)['results'][0];ref=hit['reference']
    before=cloud.k.read(ref)['associations']
    expected_parents={digest([cloud.source['account'],'docx',t]) for t in ('documentOne','documentTwo')}
    assert len(before)==2 and {e['parent_resource_id'] for e in before}==expected_parents
    raw['body']['content']=json.dumps({'text':'https://tenant.feishu.cn/docx/documentTwo'});cloud.sync(full=True)
    after=cloud.k.read(ref)['associations']
    assert len(after)==1 and after[0]['parent_resource_id']==digest([cloud.source['account'],'docx','documentTwo'])
    assert refresh(cloud)['status']=='complete'
    assert cloud.k.read(ref)['text'].startswith('末页末列 sheetendunique')


def test_read_return_rechecks_last_qualification(cloud,monkeypatch):
    cloud.k.set_policy(cloud.source['id'],True,**controls(cloud));assert refresh(cloud)['status']=='complete'
    ref=cloud.k.search('docxcellunique',local=True)['results'][0]['reference']
    original=cloud.k._associations
    def remove_after_read(*args,**kwargs):
        result=original(*args,**kwargs);cloud.manager.remove(cloud.source['id']);return result
    monkeypatch.setattr(cloud.k,'_associations',remove_after_read)
    with pytest.raises(ValueError):cloud.k.read(ref)


def test_hidden_target_change_replaces_old_qualification_with_same_text(cloud):
    raw=next(m for m in cloud.state['chat']['group-a'] if m['message_id']=='cloud-links')
    raw['msg_type']='post'
    def body(token):return json.dumps({'content':[[{'tag':'a','text':'同名显示','href':'https://tenant.feishu.cn/docx/'+token}]]})
    raw['body']['content']=body('documentOne');cloud.sync(full=True)
    cloud.k.set_policy(cloud.source['id'],True,**controls(cloud));assert refresh(cloud)['status']=='complete'
    old=cloud.k.search('docxcellunique',local=True)['results'][0]
    with cloud.db.connect() as con:
        before=con.execute("SELECT m.text,f.version FROM feishu_message_metadata f JOIN messages m ON m.id=f.id WHERE message_id='cloud-links'").fetchone()
    raw['body']['content']=body('documentTwo');cloud.sync(full=True)
    with cloud.db.connect() as con:
        after=con.execute("SELECT m.text,f.version FROM feishu_message_metadata f JOIN messages m ON m.id=f.id WHERE message_id='cloud-links'").fetchone()
    assert before['text']==after['text']=='同名显示' and before['version']!=after['version']
    assert cloud.k.search('docxcellunique',local=True)['results']==[]
    with pytest.raises(ValueError):cloud.k.read(old['reference'])
    assert refresh(cloud)['status']=='complete'
    new=cloud.k.search('docxcellunique',local=True)['results'];assert len(new)==1
    assert new[0]['id']!=old['id']
    with cloud.db.connect() as con:assert con.execute('SELECT token FROM feishu_resources WHERE id=?',(new[0]['id'],)).fetchone()[0]=='documentTwo'


def test_recalled_parent_keeps_saved_child_without_new_upstream_reads(cloud):
    raw=next(m for m in cloud.state['chat']['group-a'] if m['message_id']=='cloud-links')
    raw['body']['content']=json.dumps({'text':'https://tenant.feishu.cn/docx/documentOne'})
    cloud.state['chat']['group-a'].append(message('still-current','group-a','https://tenant.feishu.cn/docx/documentOne',9000))
    cloud.cloud['blocks'][0]['children'].append('embedded')
    cloud.cloud['blocks'].append({'block_id':'embedded','sheet':{'token':'spreadsheetOne_sheet-first'}})
    cloud.sync(full=True);cloud.k.set_policy(cloud.source['id'],True,**controls(cloud));assert refresh(cloud)['status']=='complete'
    ref=cloud.k.search('sheetendunique',local=True)['results'][0]['reference']
    raw['deleted']=True;cloud.sync(full=True)
    cloud.cloud['blocks'].pop();cloud.cloud['blocks'][0]['children'].pop();cloud.cloud['doc_revision']+=1
    assert refresh(cloud)['status']=='complete'
    kept=cloud.k.read(ref)
    assert [(a['message_id'],a['historical']) for a in kept['associations']]==[('cloud-links',1)]
    before=len(cloud.calls);assert refresh(cloud)['status']=='complete'
    assert not any('sheets' in args or any('/sheets/' in str(a) for a in args) for args in cloud.calls[before:])
    assert cloud.k.read(ref)['text'].startswith('末页末列 sheetendunique')


def test_new_wiki_reference_is_pending_without_implicit_resolution(cloud):
    raw=next(m for m in cloud.state['chat']['group-a'] if m['message_id']=='cloud-links')
    raw['body']['content']=json.dumps({'text':'https://tenant.feishu.cn/wiki/nodeOne'})
    cloud.sync(full=True);cloud.k.set_policy(cloud.source['id'],True,**controls(cloud));assert refresh(cloud)['status']=='complete'
    assert cloud.k.search('docxcellunique',local=True)['results'][0]['type']=='docx'
    cloud.state['chat']['group-a'].append(message('another-wiki','group-a','https://tenant.feishu.cn/wiki/nodeOne',9000))
    cloud.sync(full=True);calls=len(cloud.calls)
    pending=next(r for r in cloud.k.materials()['resources'] if r['type']=='wiki')
    assert pending['status']=='unread' and len(cloud.calls)==calls
    assert refresh(cloud)['status']=='complete'
    hit=cloud.k.search('docxcellunique',local=True)['results'];assert len(hit)==1
    assert {a['message_id'] for a in cloud.k.read(hit[0]['reference'])['associations']}=={'cloud-links','another-wiki'}


@pytest.mark.parametrize('action',['policy','remove','config'])
def test_inflight_controls_block_late_material_publication(cloud,action):
    cloud.k.set_policy(cloud.source['id'],True,**controls(cloud));assert refresh(cloud)['status']=='complete'
    old=cloud.k.search('docxcellunique',local=True)['results'][0]['reference']
    cloud.cloud['blocks'][1]['text']['elements'][0]['text_run']['content']='late_callback_unique'
    triggered=False
    def change(command):
        nonlocal triggered
        if triggered or '/open-apis/docx/v1/documents/documentOne/blocks' not in command:return
        triggered=True
        if action=='policy':cloud.k.set_policy(cloud.source['id'],False,**controls(cloud))
        elif action=='remove':cloud.manager.remove(cloud.source['id'])
        else:
            # Simulates an already committed reconfiguration, not a fake task cursor.
            with cloud.db.connect() as con:con.execute('UPDATE feishu_configuration SET revision=revision+1')
    cloud.after=change
    result=refresh(cloud)
    assert triggered and result['status'] in {'failed','stopped'}
    assert cloud.k.search('late_callback_unique',local=True)['results']==[]
    if action=='remove':
        with pytest.raises(ValueError):cloud.k.read(old)
    else:
        assert cloud.k.read(old)['text'].startswith('表内原文 docxcellunique')
