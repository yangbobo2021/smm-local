"""Canonical multi-table/field-directory coverage for DOCX and BITABLE TCs."""
import copy
import json
import subprocess
from smm_local.core import Archive
from smm_local.feishu_cloud import Capture
from feishu_knowledge_fixture import KnowledgeRig


class CompleteRig(KnowledgeRig):
    def __init__(self,db,directory):
        super().__init__(db,directory)
        self.cloud['blocks'][0]['children'].insert(-1,'table-two')
        self.cloud['blocks'].extend([
            {'block_id':'table-two','table':{'property':{'row_size':2,'column_size':1},'cells':['cell-c','cell-d']}},
            {'block_id':'cell-c','table_cell':{},'children':['text-c']},
            {'block_id':'text-c','text':{'elements':[{'text_run':{'content':'第二表首格 secondtablehead'}}]}},
            {'block_id':'cell-d','table_cell':{},'children':['text-d']},
            {'block_id':'text-d','text':{'elements':[{'text_run':{'content':'第二表末格 secondtabletail'}}]}}
        ])
        self.cloud['tables']=[{'table_id':tid,'name':'同名表'} for tid in ('tbl-first','tbl-middle','tbl-last')]
        self.fields={};self.cloud['records']={}
        for table in self.cloud['tables']:
            tid=table['table_id']
            self.fields[tid]=[{'field_id':tid+'-text','field_name':'正文','type':1},
                              {'field_id':tid+'-number','field_name':'数值','type':2},
                              {'field_id':tid+'-boolean','field_name':'标记','type':7}]
            self.cloud['records'][tid]=[{'record_id':tid+'-r'+str(i),
                'fields':{'正文':tid+' 独立内容 '+str(i),'数值':i,'标记':i%2==0}} for i in range(3)]
        self.cloud['records']['tbl-last'][-1]['fields']['正文']='多维表末页 completebitableend'

    def cloud_response(self,path,params):
        if path.endswith('/fields'):
            tid=path.split('/')[-2];offset=int(params.get('page_token') or 0)
            return {'items':copy.deepcopy(self.fields[tid][offset:offset+2]),
                    'has_more':offset+2<len(self.fields[tid]),'page_token':str(offset+2) if offset+2<len(self.fields[tid]) else ''}
        return super().cloud_response(path,params)

    def runner(self,command,**kwargs):
        args=list(command[1:]);args=args[2:] if args[:1]==['--profile'] else args
        if args[:2]!=['base','+record-list']:
            return super().runner(command,**kwargs)
        assert not self.forbid
        self.calls.append(list(command))
        if self.before:self.before(command)
        def flag(name):return args[args.index(name)+1]
        assert not {'--view-id','--field-id','--filter-json'}&set(args)
        tid=flag('--table-id');offset=int(flag('--offset'));fields=self.fields[tid];all_rows=self.cloud['records'][tid]
        records=all_rows[offset:offset+2]
        data={'field_id_list':[f['field_id'] for f in fields],'field_type_list':['text','number','checkbox'],
              'record_id_list':[r['record_id'] for r in records],
              'data':[[r['fields'][f['field_name']] for f in fields] for r in records],
              'has_more':offset+2<len(all_rows),'rev':1,'query_context':{'field_scope':'all_fields','record_scope':'all_records'}}
        result=subprocess.CompletedProcess(command,0,json.dumps({'ok':True,'identity':'user','data':data},ensure_ascii=False).encode(),b'')
        if self.after:self.after(command)
        return result


def prepared(tmp_path):
    rig=CompleteRig(Archive(tmp_path/'complete.sqlite3'),tmp_path/'profile');rig.configure();return rig


def test_docx_complete_blocks_tables_and_locations(tmp_path):
    rig=prepared(tmp_path);result=Capture(rig.manager._client()).docx('documentOne')
    expected={'intro':('文档开头 docxheadunique',{}),'cell-a':('表内原文 docxcellunique',{'table_id':'table','row':1,'column':1}),
              'cell-b':('零点发布约定',{'table_id':'table','row':1,'column':2}),
              'cell-c':('第二表首格 secondtablehead',{'table_id':'table-two','row':1,'column':1}),
              'cell-d':('第二表末格 secondtabletail',{'table_id':'table-two','row':2,'column':1}),
              'tail':('文档末尾 docxtailunique',{})}
    assert result['title']=='文档名称' and result['consistency']=='version_verified'
    assert {u['location']['block_id']:(u['text'],{k:v for k,v in u['location'].items() if k!='block_id'}) for u in result['units']}==expected
    for unit in result['units']:assert result['text'][unit['start']:unit['end']]==expected[unit['location']['block_id']][0]
    assert {t['id']:(t['rows'],t['columns'],[(c['row'],c['column'],c['value']) for c in t['cells']]) for t in result['tables']}=={
        'table':(1,2,[(1,1,'表内原文 docxcellunique'),(1,2,'零点发布约定')]),
        'table-two':(2,1,[(1,1,'第二表首格 secondtablehead'),(2,1,'第二表末格 secondtabletail')])}
    assert [u['location']['block_id'] for u in result['units']]==['intro','cell-a','cell-b','cell-c','cell-d','tail']


def test_bitable_all_tables_fields_records_and_stable_locations(tmp_path):
    rig=prepared(tmp_path);result=Capture(rig.manager._client()).bitable('baseOne')
    assert {t['id'] for t in result['tables']}=={'tbl-first','tbl-middle','tbl-last'}
    for table in result['tables']:
        tid=table['id'];fields=rig.fields[tid];records=rig.cloud['records'][tid]
        assert (table['rows'],table['columns'])==(3,3)
        assert table['fields']==fields
        assert table['record_ids']==[r['record_id'] for r in records]
        assert table['record_field_types']=={fields[0]['field_id']:'text',fields[1]['field_id']:'number',fields[2]['field_id']:'checkbox'}
        expected={(ri,ci):(r['record_id'],f['field_id'],f['field_name'],f['type'],r['fields'][f['field_name']]) for ri,r in enumerate(records,1) for ci,f in enumerate(fields,1)}
        actual={(c['row'],c['column']):(c['record_id'],c['field_id'],c['field_name'],c['field_type'],c['value']) for c in table['cells']}
        assert actual==expected
        assert all(type(actual[k][-1]) is type(value[-1]) for k,value in expected.items())
    unit=next(u for u in result['units'] if u['text']=='多维表末页 completebitableend')
    assert unit['location']=={'table_id':'tbl-last','record_id':'tbl-last-r2','field_id':'tbl-last-text','row':3,'column':1}
    paths=[args[args.index('GET')+1] for args in rig.calls if 'GET' in args]
    assert paths.count('/open-apis/bitable/v1/apps/baseOne/tables')==2
    for tid in ('tbl-first','tbl-middle','tbl-last'):
        assert paths.count('/open-apis/bitable/v1/apps/baseOne/tables/'+tid+'/fields')==2


def test_unknown_field_keeps_raw_value_and_marks_coverage(tmp_path):
    rig=prepared(tmp_path);rig.fields['tbl-last'][-1]['type']=999
    rig.cloud['records']['tbl-last'][-1]['fields']['标记']={'unknown':'preservedvalueunique'}
    result=Capture(rig.manager._client()).bitable('baseOne')
    table=next(t for t in result['tables'] if t['id']=='tbl-last')
    cell=next(c for c in table['cells'] if c['record_id']=='tbl-last-r2' and c['field_id']=='tbl-last-boolean')
    assert cell['value']=={'unknown':'preservedvalueunique'} and cell['field_type']==999
    assert result['coverage']['status']=='partial'
    assert any(g.get('field_id')=='tbl-last-boolean' and g['reason']=='field_type_not_interpreted' for g in result['coverage']['gaps'])
