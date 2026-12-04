"""Cloud completeness, exact evidence, explicit policies and publication failures."""
import json
import pytest
from smm_local.core import Archive
from smm_local.feishu_cloud import Capture
from smm_local.feishu_cli import FeishuError
from smm_local.feishu_knowledge import Knowledge
from smm_local.feishu_knowledge_jobs import KnowledgeJobs
from feishu_knowledge_fixture import KnowledgeRig


@pytest.fixture
def cloud(tmp_path):
    rig=KnowledgeRig(Archive(tmp_path/'cloud.sqlite3'),tmp_path/'profile')
    rig.configure();rig.source=rig.choose('group-a')[0];rig.sync(full=True)
    rig.k=Knowledge(rig.db,rig.manager);rig.jobs=KnowledgeJobs(rig.db,rig.manager)
    return rig


def controls(rig):
    with rig.db.connect() as con:return rig.k.controls(con,rig.k.source(con,rig.source['id']))


def refresh(rig):
    task=rig.k.start('materials',rig.source['id'],**controls(rig));rig.jobs.run_pending(once=True)
    return next(t for t in rig.k.materials()['tasks'] if t['id']==task['id'])


def test_docx_complete_blocks_tables_and_locations(cloud):
    c=Capture(cloud.manager._client());result=c.docx('documentOne')
    assert result['title']=='文档名称' and result['consistency']=='version_verified'
    assert {u['location']['block_id']:u['text'] for u in result['units']}=={
        'cell-a':'表内原文 docxcellunique','cell-b':'零点发布约定','intro':'文档开头 docxheadunique','tail':'文档末尾 docxtailunique'}
    assert result['tables'][0]['rows']==1 and result['tables'][0]['columns']==2
    assert [(v['row'],v['column'],v['value']) for v in result['tables'][0]['cells']]==[(1,1,'表内原文 docxcellunique'),(1,2,'零点发布约定')]
    for unit in result['units']:assert result['text'][unit['start']:unit['end']]==unit['text']
    assert {u['location']['block_id']:u['location'] for u in result['units']} == {
        'cell-a':{'block_id':'cell-a','table_id':'table','row':1,'column':1},
        'cell-b':{'block_id':'cell-b','table_id':'table','row':1,'column':2},
        'intro':{'block_id':'intro'},'tail':{'block_id':'tail'}}
    assert len(c.raw_digests)==6


def test_sheets_all_tabs_gaps_right_tail_types_and_formulas(cloud):
    result=Capture(cloud.manager._client()).sheets('spreadsheetOne')
    assert {t['id'] for t in result['tables']}=={'sheet-first','sheet-last'}
    actual={(t['id'],c['row'],c['column']):c['value'] for t in result['tables'] for c in t['cells']}
    expected=dict(cloud.cloud['cells']);expected['sheet-first',3,3]=7
    assert actual==expected
    assert all(type(actual[key]) is type(value) for key,value in expected.items())
    assert {t['id']:(t['name'],t['rows'],t['columns'],t['hidden'],t['source_layout']['merged_cells']) for t in result['tables']} == {sh['sheet_id']:(sh['title'],sh['grid_properties']['row_count'],sh['grid_properties']['column_count'],sh['hidden'],sh['merges']) for sh in cloud.cloud['sheets']}
    indexed={(t['id'],c['row'],c['column']):c for t in result['tables'] for c in t['cells']}
    for key,cell in indexed.items():
        assert cell['sheet_state']==('hidden' if key[0]=='sheet-last' else 'visible')
        assert cell['row_hidden'] is (key[0]=='sheet-first' and key[1]==2)
        assert cell['column_hidden'] is (key[0]=='sheet-first' and key[2]==2)
    assert indexed['sheet-first',1,2]['column_span']==2
    assert indexed['sheet-first',1,2]['row_span']==1
    assert result['tables'][0]['merges']==[{'row_start':1,'row_end':2,'column_start':2,'column_end':4}]
    first=result['tables'][0];last=result['tables'][1]
    assert first['cells'][-1]['formula']=='=SUM(A1:A2)'
    assert (last['rows'],last['columns'],last['hidden'])==(205,105,True)
    assert result['coverage']['gaps']==[]
    assert next(u for u in result['units'] if 'sheetendunique' in u['text'])['location']=={'table_id':'sheet-last','sheet_id':'sheet-last','row':205,'column':105}


def test_bitable_all_tables_fields_records_and_stable_locations(cloud):
    result=Capture(cloud.manager._client()).bitable('baseOne')
    assert {t['id'] for t in result['tables']}=={'tbl-first','tbl-last'}
    actual={}
    for table in result['tables']:
        assert (table['rows'],table['columns'])==(3,2)
        assert table['fields']==cloud.cloud['fields']
        assert table['record_ids']==[r['record_id'] for r in cloud.cloud['records'][table['id']]]
        expected_cells={(ri,ci):(r['record_id'],f['field_id'],f['field_name'],f['type'],r['fields'][f['field_name']]) for ri,r in enumerate(cloud.cloud['records'][table['id']],1) for ci,f in enumerate(cloud.cloud['fields'],1)}
        assert {(c['row'],c['column']):(c['record_id'],c['field_id'],c['field_name'],c['field_type'],c['value']) for c in table['cells']}==expected_cells
        for cell in table['cells']:actual[table['id'],cell['record_id'],cell['field_name']]=cell['value']
    expected={(tid,r['record_id'],f):v for tid,rows in cloud.cloud['records'].items() for r in rows for f,v in r['fields'].items()}
    assert actual==expected
    unit=next(u for u in result['units'] if 'bitableendunique' in u['text'])
    assert unit['location']=={'table_id':'tbl-last','record_id':'tbl-last-r2','field_id':'fld-text','row':3,'column':1}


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
    preserved={kind:cloud.k.read(ref) for kind,ref in refs.items()}
    cloud.k.set_policy(cloud.source['id'],False,**controls(cloud));cloud.forbid=True
    calls=len(cloud.calls);jobs=len(cloud.k.materials()['tasks'])
    with pytest.raises(FeishuError) as error:cloud.k.start('materials',cloud.source['id'],**controls(cloud))
    assert error.value.code=='input' and len(cloud.calls)==calls and len(cloud.k.materials()['tasks'])==jobs
    for kind,ref in refs.items():assert cloud.k.read(ref)==preserved[kind]
    cloud.manager.remove(cloud.source['id'])
    for ref in refs.values():
        with pytest.raises(FeishuError):cloud.k.read(ref)
    assert cloud.k.search('bitableendunique',local=True)['results']==[]


def test_failed_refresh_keeps_published_snapshot_other_resources_continue(cloud):
    cloud.k.set_policy(cloud.source['id'],True,**controls(cloud));assert refresh(cloud)['status']=='complete'
    ref=cloud.k.search('docxcellunique',local=True)['results'][0]['reference']
    old=cloud.k.read(ref)
    cloud.cloud['doc_title']='未发布的新标题'
    cloud.cloud['blocks'][1]['text']['elements'][0]['text_run']['content']='未发布的新开头 changedheadunique'
    cloud.cloud['fail_pages'].add(('/open-apis/docx/v1/documents/documentOne/blocks','2'))
    cloud.cloud['cells']['sheet-last',205,105]='刷新后的 new_sheetendunique'
    cloud.cloud['records']['tbl-last'][-1]['fields']['正文']='刷新后的 new_bitableendunique'
    assert refresh(cloud)['status']=='failed'
    retained=cloud.k.read(ref)
    for field in ('id','type','version','title','coverage','captured_at','text','tables','locations','start','end','consistency'):
        assert retained[field]==old[field],field
    assert not cloud.k.search('changedheadunique',local=True)['results']
    for query,kind,expected in [('new_sheetendunique','sheets','刷新后的 new_sheetendunique'),('new_bitableendunique','bitable','刷新后的 new_bitableendunique')]:
        hit=cloud.k.search(query,local=True)['results'][0];assert hit['type']==kind
        assert cloud.k.read(hit['reference'])['text'].startswith(expected)
    states={r['type']:r for r in cloud.k.materials()['resources']}
    assert states['docx']['status']=='failed' and states['sheets']['status']==states['bitable']['status']=='ready'


def test_changed_source_controls_and_repeated_pages_reject(cloud):
    stale=controls(cloud);cloud.k.set_policy(cloud.source['id'],True,**stale)
    with pytest.raises(FeishuError):cloud.k.set_policy(cloud.source['id'],False,**stale)
    good=controls(cloud)
    for key in ('account_key','configuration_revision','source_generation','policy_revision'):
        wrong={**good,key:'0'*64 if key=='account_key' else good[key]+1}
        before=cloud.k.materials();calls=len(cloud.calls)
        for action in ('set','materials','organize'):
            with pytest.raises(FeishuError) as error:
                if action=='set':cloud.k.set_policy(cloud.source['id'],False,**wrong)
                else:cloud.k.start(action,cloud.source['id'],**wrong)
            assert error.value.code=='conflict'
        assert cloud.k.materials()==before and len(cloud.calls)==calls
    cloud.cloud['repeat_pages']=True
    with pytest.raises(FeishuError,match='无进展'):Capture(cloud.manager._client()).docx('documentOne')


def test_mid_read_version_change_never_publishes(cloud):
    cloud.k.set_policy(cloud.source['id'],True,**controls(cloud))
    def change(command):
        if '/open-apis/docx/v1/documents/documentOne/blocks' in command:cloud.cloud['doc_revision']+=1
    cloud.after=change
    assert refresh(cloud)['status']=='failed'
    for query in ('docxheadunique','docxcellunique','docxtailunique'):
        assert cloud.k.search(query,local=True)['results']==[]
    state={r['type']:r for r in cloud.k.materials()['resources']}
    assert state['docx']['version']==0 and state['docx']['status']=='failed'
    for query,kind,expected in [('sheetendunique','sheets','末页末列 sheetendunique\n第二行'),('bitableendunique','bitable','多维表末页 bitableendunique')]:
        hits=cloud.k.search(query,local=True)['results'];assert len(hits)==1 and hits[0]['type']==kind
        assert cloud.k.read(hits[0]['reference'])['text'].startswith(expected)
        assert state[kind]['status']=='ready' and state[kind]['version']==1
