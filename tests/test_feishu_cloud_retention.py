"""Complete retained snapshots through text and actual table read surfaces."""
import pytest
from smm_local.feishu_cli import FeishuError
from test_feishu_cloud_documents import cloud, controls, refresh


def full_snapshot(knowledge,reference):
    body=knowledge.read(reference,start=0)
    assert body['start']==0 and body['end']==body['text_length']
    result={key:body[key] for key in ('id','type','version','title','coverage','captured_at','consistency','text','start','end','text_length','locations','tables','source_ids','associations')}
    tables={}
    for table in body['tables']:
        cells=[]
        for row in range(1,table['rows']+1,200):
            for column in range(1,table['columns']+1,50):
                window=knowledge.read(reference,view='table',table_id=table['id'],row_start=row,row_end=min(row+200,table['rows']+1),column_start=column,column_end=min(column+50,table['columns']+1))
                assert window['table']['id']==table['id']
                cells.extend(window['table']['cells'])
        assert len({(c['row'],c['column']) for c in cells})==len(cells)
        tables[table['id']]=sorted(cells,key=lambda c:(c['row'],c['column']))
    result['full_table_cells']=tables
    return result


def test_explicit_capture_search_read_pause_and_withdraw(cloud):
    before=len(cloud.calls)
    assert len(cloud.k.materials()['resources'])==3
    assert not cloud.k.search('docxcellunique',local=True)['results']
    with pytest.raises(FeishuError):cloud.k.start('materials',cloud.source['id'],**controls(cloud))
    assert len(cloud.calls)==before
    cloud.k.set_policy(cloud.source['id'],True,**controls(cloud))
    assert len(cloud.calls)==before
    assert refresh(cloud)['status']=='complete'
    refs={};preserved={}
    for query,kind,expected in [('docxcellunique','docx','表内原文 docxcellunique'),('sheetendunique','sheets','末页末列 sheetendunique\n第二行'),('bitableendunique','bitable','多维表末页 bitableendunique')]:
        hits=cloud.k.search(query,local=True)['results'];assert len(hits)==1 and hits[0]['type']==kind
        ref=hits[0]['reference'];refs[kind]=ref
        body=cloud.k.read(ref);assert body['text'].startswith(expected);preserved[kind]=body
        table=cloud.k.read(ref,view='table',row_start=hits[0]['location']['row'],column_start=hits[0]['location']['column'])
        assert table['table']['cells'][0]['value']==expected
    versions={r['id']:r['version'] for r in cloud.k.materials()['resources']}
    assert refresh(cloud)['status']=='complete'
    assert {r['id']:r['version'] for r in cloud.k.materials()['resources']}==versions
    preserved={kind:full_snapshot(cloud.k,ref) for kind,ref in refs.items()}
    cloud.k.set_policy(cloud.source['id'],False,**controls(cloud));cloud.forbid=True
    calls=len(cloud.calls);jobs=len(cloud.k.materials()['tasks'])
    with pytest.raises(FeishuError) as error:cloud.k.start('materials',cloud.source['id'],**controls(cloud))
    assert error.value.code=='input' and len(cloud.calls)==calls and len(cloud.k.materials()['tasks'])==jobs
    for kind,ref in refs.items():assert full_snapshot(cloud.k,ref)==preserved[kind]
    cloud.manager.remove(cloud.source['id'])
    for ref in refs.values():
        with pytest.raises(FeishuError):cloud.k.read(ref)
    assert cloud.k.search('bitableendunique',local=True)['results']==[]

def test_failed_refresh_keeps_published_snapshot_other_resources_continue(cloud):
    cloud.k.set_policy(cloud.source['id'],True,**controls(cloud));assert refresh(cloud)['status']=='complete'
    ref=cloud.k.search('docxcellunique',local=True)['results'][0]['reference']
    old=full_snapshot(cloud.k,ref)
    cloud.cloud['doc_title']='未发布的新标题'
    cloud.cloud['blocks'][1]['text']['elements'][0]['text_run']['content']='未发布的新开头 changedheadunique'
    cloud.cloud['fail_pages'].add(('/open-apis/docx/v1/documents/documentOne/blocks','2'))
    cloud.cloud['cells']['sheet-last',205,105]='刷新后的 new_sheetendunique'
    cloud.cloud['records']['tbl-last'][-1]['fields']['正文']='刷新后的 new_bitableendunique'
    assert refresh(cloud)['status']=='failed'
    retained=full_snapshot(cloud.k,ref)
    for field in ('id','type','version','title','coverage','captured_at','text','tables','locations','start','end','consistency'):
        assert retained[field]==old[field],field
    assert retained==old
    assert not cloud.k.search('changedheadunique',local=True)['results']
    for query,kind,expected in [('new_sheetendunique','sheets','刷新后的 new_sheetendunique'),('new_bitableendunique','bitable','刷新后的 new_bitableendunique')]:
        hit=cloud.k.search(query,local=True)['results'][0];assert hit['type']==kind
        assert cloud.k.read(hit['reference'])['text'].startswith(expected)
    states={r['type']:r for r in cloud.k.materials()['resources']}
    assert states['docx']['status']=='failed' and states['sheets']['status']==states['bitable']['status']=='ready'
