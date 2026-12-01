"""Independent cloud shapes transported through the same controlled official CLI."""
import copy
import json
import re
import subprocess
from urllib.parse import unquote
from feishu_fixture import Rig, respond, message


def cloud_data():
    blocks = [
        {'block_id':'page','page':{},'children':['intro','table','tail']},
        {'block_id':'intro','text':{'elements':[{'text_run':{'content':'文档开头 docxheadunique'}}]}},
        {'block_id':'table','table':{'property':{'row_size':1,'column_size':2},'cells':['cell-a','cell-b']}},
        {'block_id':'cell-a','table_cell':{},'children':['text-a']},
        {'block_id':'cell-b','table_cell':{},'children':['text-b']},
        {'block_id':'text-a','text':{'elements':[{'text_run':{'content':'表内原文 docxcellunique'}}]}},
        {'block_id':'text-b','text':{'elements':[{'text_run':{'content':'零点发布约定'}}]}},
        {'block_id':'tail','text':{'elements':[{'text_run':{'content':'文档末尾 docxtailunique'}}]}},
    ]
    sheets = [{'sheet_id':'sheet-first','title':'同名表','grid_properties':{'row_count':3,'column_count':3},'hidden':False,'merges':[{'range':'B1:C1'}], 'hidden_rows':['2:2'],'hidden_columns':['B:B']},
              {'sheet_id':'sheet-last','title':'同名表','grid_properties':{'row_count':205,'column_count':105},'hidden':True,'merges':[]}]
    cells = {('sheet-first',1,1):'sheetheadunique',('sheet-first',1,2):'mergedheaderunique',('sheet-first',2,1):0,('sheet-first',2,2):False,('sheet-first',3,3):'=SUM(A1:A2)',
             ('sheet-last',1,1):'长编号 001234567890123456789',('sheet-last',205,105):'末页末列 sheetendunique\n第二行'}
    tables = [{'table_id':'tbl-first','name':'同名数据表'},{'table_id':'tbl-last','name':'同名数据表'}]
    fields = [{'field_id':'fld-text','field_name':'正文','type':1},{'field_id':'fld-value','field_name':'计算','type':20}]
    records = {t['table_id']:[{'record_id':t['table_id']+'-r'+str(i),'fields':{'正文':t['table_id']+' 内容 '+str(i),'计算':i}} for i in range(3)] for t in tables}
    records['tbl-last'][-1]['fields']['正文']='多维表末页 bitableendunique'
    return {'blocks':blocks,'doc_revision':1,'sheet_revision':1,'sheets':sheets,'cells':cells,'tables':tables,'fields':fields,'records':records,'fail_paths':set(),'fail_pages':set(),'repeat_pages':False}


class KnowledgeRig(Rig):
    def __init__(self,db,directory):
        super().__init__(db,directory)
        self.cloud=cloud_data()
        self.state['chat']['group-a'].append(message('cloud-links','group-a','资料 https://tenant.feishu.cn/docx/documentOne https://tenant.feishu.cn/sheets/spreadsheetOne https://tenant.feishu.cn/base/baseOne',7000))

    def runner(self,command,**kwargs):
        assert not self.forbid,'Unexpected CLI/network while reading snapshot'
        self.calls.append(list(command))
        if self.before:self.before(command)
        args=list(command[1:])
        if args[:1]==['--profile']:args=args[2:]
        path=args[2] if args[:2]==['api','GET'] else ''
        if args[:2] in (['sheets','+workbook-info'],['sheets','+sheet-info']):
            if args[1]=='+workbook-info':
                data={'token':'spreadsheetOne','title':'普通表格','revision':self.cloud['sheet_revision'],
                      'sheets':[{'sheet_id':s['sheet_id'],'sheet_name':s['title'],'row_count':s['grid_properties']['row_count'],
                                 'column_count':s['grid_properties']['column_count'],'is_hidden':s['hidden']} for s in self.cloud['sheets']]}
            else:
                sid=args[args.index('--sheet-id')+1];sheet=next(s for s in self.cloud['sheets'] if s['sheet_id']==sid)
                data={'sheet_id':sid,'revision':self.cloud['sheet_revision'],'hidden_rows':sheet.get('hidden_rows',[]),
                      'hidden_columns':sheet.get('hidden_columns',[]),'merged_cells':sheet['merges']}
            result=subprocess.CompletedProcess(command,0,json.dumps({'ok':True,'identity':'user','data':data},ensure_ascii=False).encode(),b'')
            if self.after:self.after(command)
            return result
        if args[:2]==['base','+record-list']:
            def flag(name):return args[args.index(name)+1]
            assert '--view-id' not in args and '--field-id' not in args and '--filter-json' not in args
            tid=flag('--table-id');offset=int(flag('--offset'));all_rows=self.cloud['records'][tid];page=all_rows[offset:offset+2]
            fields=self.cloud['fields'];data={'record_id_list':[r['record_id'] for r in page],
              'field_id_list':[f['field_id'] for f in fields],'field_type_list':[str(f['type']) for f in fields],
              'data':[[r['fields'].get(f['field_name']) for f in fields] for r in page],
              'has_more':offset+2<len(all_rows),'rev':1,'query_context':{'field_scope':'all_fields','record_scope':'all_records'}}
            return subprocess.CompletedProcess(command,0,json.dumps({'ok':True,'identity':'user','data':data},ensure_ascii=False).encode(),b'')
        if any(path.startswith(prefix) for prefix in ('/open-apis/docx/','/open-apis/sheets/','/open-apis/bitable/','/open-apis/wiki/')):
            request_params=json.loads(args[args.index('--params')+1]) if '--params' in args else {}
            if path in self.cloud['fail_paths'] or (path,request_params.get('page_token')) in self.cloud['fail_pages']:
                result=subprocess.CompletedProcess(command,1,b'',b'{"error":{"code":99991672}}')
            else:
                params=json.loads(args[args.index('--params')+1]) if '--params' in args else {}
                data=self.cloud_response(path,params)
                result=subprocess.CompletedProcess(command,0,json.dumps({'ok':True,'identity':'user','data':data},ensure_ascii=False).encode(),b'')
        else:
            code,out,err=respond(self.state,command[1:]);result=subprocess.CompletedProcess(command,code,out,err)
        if self.after:self.after(command)
        return result

    def cloud_response(self,path,params):
        cloud=self.cloud
        def page(rows):
            offset=int(params.get('page_token') or 0)
            if cloud['repeat_pages']:offset=0
            rows=copy.deepcopy(rows);more=offset+2<len(rows)
            return {'items':rows[offset:offset+2],'has_more':more,'page_token':str(offset+2) if more else ''}
        if path.startswith('/open-apis/docx/'):
            if path.endswith('/blocks'):return page(cloud['blocks'])
            return {'document':{'document_id':unquote(path.rsplit('/',1)[-1]),'title':cloud.get('doc_title','文档名称'),'revision_id':cloud['doc_revision']}}
        if path.startswith('/open-apis/sheets/'):
            if path.endswith('/sheets/query'):return {'sheets':copy.deepcopy(cloud['sheets'])}
            if '/values/' in path:
                cell_range=unquote(path.rsplit('/',1)[-1]);sid,region=cell_range.split('!')
                left,r0,right,r1=re.fullmatch(r'([A-Z]+)(\d+):([A-Z]+)(\d+)',region).groups()
                def number(letters):
                    n=0
                    for letter in letters:n=n*26+ord(letter)-64
                    return n
                c0,c1=number(left),number(right);r0,r1=int(r0),int(r1)
                values=[]
                for r in range(r0,r1+1):
                    row=[]
                    for c in range(c0,c1+1):
                        value=cloud['cells'].get((sid,r,c))
                        if value=='=SUM(A1:A2)' and params['valueRenderOption']=='UnformattedValue':value=7
                        row.append(value)
                    values.append(row)
                return {'valueRange':{'range':cell_range,'values':values},'revision':cloud['sheet_revision']}
            return {'spreadsheet':{'spreadsheet_token':'spreadsheetOne','title':'普通表格','revision':cloud['sheet_revision']}}
        if path.startswith('/open-apis/bitable/'):
            assert 'view_id' not in params and 'filter' not in params and 'field_names' not in params
            if path.endswith('/tables'):return page(cloud['tables'])
            if path.endswith('/fields'):return page(cloud['fields'])
            if path.endswith('/records'):return page(cloud['records'][path.split('/')[-2]])
            return {'app':{'app_token':'baseOne','name':'多维表格','revision':1}}
        if path.startswith('/open-apis/wiki/'):
            return {'node':{'obj_type':'docx','obj_token':'documentOne'}}
        raise AssertionError(path)
