"""Saved link discovery, independent associations and changing read fences."""
import json
import pytest
from smm_local.feishu_materials import targets, target_details, eligible
from smm_local.feishu_knowledge_jobs import KnowledgeJobs
from smm_local import references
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
    p=next(p for p in cloud.manager.policy_list() if p['source_id']==other['id'])
    cloud.manager.policy_set(other['id'],'sync',p['revision_token'])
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
    assert len(before)==2 and len({e['parent_resource_id'] for e in before})==2
    raw['body']['content']=json.dumps({'text':'https://tenant.feishu.cn/docx/documentTwo'});cloud.sync(full=True)
    after=cloud.k.read(ref)['associations']
    assert len(after)==1 and after[0]['parent_resource_id'] in {e['parent_resource_id'] for e in before}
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
