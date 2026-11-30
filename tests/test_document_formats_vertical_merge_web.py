"""B2/B8 merged cells preserve physical columns in the real Local and Hub UI."""
import hashlib,json,os,time,sqlite3
from pathlib import Path
from xml.sax.saxutils import escape
import pytest
from document_formats_fixtures import W,R,REL,CT,package
from document_formats_web_helpers import Browser
from document_helpers import observe
from test_document_formats_retry import keep
from test_document_formats_upload_restart import Server

BROWSER=pytest.mark.skipif(not os.environ.get('PLAYWRIGHT_BROWSERS_PATH'),reason='requires actual prepared Chromium; skipped is not merged-table acceptance')


def merge_document(key):
    def cell(text,*,span=1,merge=None):
        props=('<w:gridSpan w:val="'+str(span)+'"/>' if span!=1 else '')+('<w:vMerge'+(' w:val="restart"' if merge=='restart' else '')+'/>' if merge else '')
        return '<w:tc><w:tcPr>'+props+'</w:tcPr><w:p><w:r><w:t>'+escape(text)+'</w:t></w:r></w:p></w:tc>'
    def table(rows):return '<w:tbl>'+''.join('<w:tr>'+r+'</w:tr>' for r in rows)+'</w:tbl>'
    vertical=[(1,1,key+'Vertical',2,1),(1,2,key+'TopRight',1,1),(2,2,key+'BottomRight',1,1)]
    rectangle=[(1,1,key+'Rectangle',2,2),(1,3,key+'TopThird',1,1),(2,3,key+'BottomThird',1,1)]
    horizontal=[(1,1,key+'Horizontal',1,2),(2,1,key+'LowerLeft',1,1),(2,2,key+'LowerRight',1,1)]
    gaps=[(1,2,key+'Middle',1,1),(2,1,key+'GapLeft',1,1),(2,2,key+'GapMiddle',1,1),(2,3,key+'GapRight',1,1)]
    body='<w:p><w:r><w:t>'+key+'Title</w:t></w:r></w:p>'
    body+=table([cell(vertical[0][2],merge='restart')+cell(vertical[1][2]),cell('',merge='continue')+cell(vertical[2][2])])
    body+=table([cell(rectangle[0][2],span=2,merge='restart')+cell(rectangle[1][2]),cell('',span=2,merge='continue')+cell(rectangle[2][2])])
    body+=table([cell(horizontal[0][2],span=2),cell(horizontal[1][2])+cell(horizontal[2][2])])
    body+=table(['<w:trPr><w:gridBefore w:val="1"/></w:trPr>'+cell(gaps[0][2]),''.join(cell(c[2]) for c in gaps[1:])])
    files={'[Content_Types].xml':'<Types xmlns="'+CT+'"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/></Types>','_rels/.rels':'<Relationships xmlns="'+REL+'"><Relationship Id="main" Type="'+R+'/officeDocument" Target="word/document.xml"/></Relationships>','word/document.xml':'<w:document xmlns:w="'+W+'"><w:body>'+body+'<w:sectPr/></w:body></w:document>'}
    return package(files),{'key':key,'title':key+'Title','query':key+'BottomRight','tables':[{'columns':2,'cells':vertical},{'columns':3,'cells':rectangle},{'columns':2,'cells':horizontal},{'columns':3,'cells':gaps}]}


def upload(server,raw,name,project):
    binding={**server.context,'project_id':project['id'],'project_key':project['stable_key'] if server.owner=='local' else project['source_key'],'name':name,'submission_id':name,'sha256':hashlib.sha256(raw).hexdigest(),'bytes':len(raw)}
    begun=server.call('POST','/documents/uploads',binding).json();uid=begun['upload_id']
    for i,start in enumerate(range(0,len(raw),begun['block_bytes'])):
        part=raw[start:start+begun['block_bytes']];server.call('PUT','/documents/uploads/'+uid+'/parts/'+str(i),raw=part,headers={'X-Chunk-SHA256':hashlib.sha256(part).hexdigest()})
    receipt=server.call('POST','/documents/uploads/'+uid+'/commit',server.context).json();deadline=time.monotonic()+35
    while True:
        entry=next(e for e in server.call('GET','/documents/library').json() if e['id']==receipt['document_id'])
        assert entry['latest_attempt']['status']!='failed',entry
        if entry['published_snapshot'] and not entry['publication_pending']:break
        assert time.monotonic()<deadline,entry;time.sleep(.03)
    assert entry['latest_attempt']['status']==entry['published_snapshot']['status']=='ready'
    assert entry['version']==entry['processing_version']==1
    return entry


@BROWSER
@pytest.mark.parametrize('owner',['local','hub'])
def test_vertical_merged_tables_keep_real_column_geometry(tmp_path,owner,monkeypatch):
    # TC-008-reference-web / web-table-view: actual production renderer, not a copied drawCells.
    from playwright.sync_api import expect
    monkeypatch.delenv('SMM_008_WEB_READ_ONLY',raising=False)
    server=Server(tmp_path/owner,owner);evidence=Path(os.environ.get('ACCEPTANCE_EVIDENCE_DIR',tmp_path/'evidence'));evidence.mkdir(parents=True,exist_ok=True);errors=[]
    try:
        server.start();ordinary=server.call('POST','/projects',{'name':'merge ordinary'} if owner=='local' else {**server.context,'name':'merge ordinary','kind':'ordinary'}).json()
        global_project=server.call('POST','/projects/global').json() if owner=='local' else server.call('POST','/projects',{**server.context,'name':'merge global','kind':'global'}).json()
        items=[]
        for num,project in enumerate([ordinary,global_project]):
            key=owner+'Merge'+str(num);raw,truth=merge_document(key);name=key+'.docx';keep('inputs/'+name,raw);keep('truth/'+name+'.json',json.dumps(truth,ensure_ascii=False).encode())
            entry=upload(server,raw,name,project);items.append({'raw':raw,'truth':truth,'entry':entry,'project':project})
        with Browser(server,evidence) as browser:
            for item in items:
                truth=item['truth'];entry=item['entry'];hits=browser.search(item['project'],truth['query'])['results'];assert len(hits)==1 and hits[0]['id']==entry['id']
                assert hits[0]['sha256']==hashlib.sha256(item['raw']).hexdigest();text=browser.read();assert text['id']==entry['id'] and truth['title'] in text['text'];assert len(text['tables'])==4
                for index,wanted in enumerate(truth['tables']):
                    table_id=text['tables'][index]['table_id'];view=browser.table(table_id)
                    actual=[(c['row'],c['column'],c['text'],c['row_span'],c['column_span']) for c in view['cells']]
                    assert actual==wanted['cells'] and view['rows']==2 and view['columns']==wanted['columns']
                    assert view['id']==entry['id'] and view['origin']==hits[0]['origin'] and view['sha256']==hashlib.sha256(item['raw']).hexdigest()
                    root=browser.page.locator('#'+browser.prefix+'-table-cells')
                    expect(root.locator('[data-row][data-column]')).to_have_count(len(wanted['cells']))
                    boxes={}
                    for row,column,value,rs,cs in wanted['cells']:
                        node=root.locator('[data-row="'+str(row)+'"][data-column="'+str(column)+'"]');expect(node).to_have_count(1);assert node.locator('button').text_content()==value
                        assert node.evaluate('(e)=>[e.rowSpan,e.colSpan]')==[rs,cs]
                        boxes[(row,column)]=node.bounding_box();assert boxes[(row,column)] and boxes[(row,column)]['width']>0
                        wanted_location={'part':'word/document.xml','path':'body/table['+str(index+1)+']/row['+str(row)+']/cell['+str(column)+']'}
                        saved=next(c for c in view['cells'] if c['row']==row and c['column']==column)
                        assert all(saved['location'].get(k)==v for k,v in wanted_location.items())
                        node.locator('button').click();details=json.loads(browser.page.locator('#'+browser.prefix+'-cell-details').text_content());assert details['row']==row and details['column']==column and details['row_span']==rs and details['column_span']==cs
                        assert all(details['location'].get(k)==v for k,v in wanted_location.items())
                    geometry=[]
                    if index in (0,1,3):
                        column=2 if index!=1 else 3;a=boxes[(1,column)];z=boxes[(2,column)];geometry.extend([('same-column-left',abs(a['x']-z['x'])),('same-column-right',abs(a['x']+a['width']-z['x']-z['width']))])
                    else:
                        a=boxes[(1,1)];z=boxes[(2,2)];geometry.append(('horizontal-end',abs(a['x']+a['width']-z['x']-z['width'])))
                    axes=root.locator('tr').evaluate_all('''rows=>rows.map(r=>({tag:r.firstElementChild.tagName,index:r.firstElementChild.cellIndex,scope:r.firstElementChild.scope,rect:{x:r.firstElementChild.getBoundingClientRect().x,width:r.firstElementChild.getBoundingClientRect().width}}))''')
                    assert len(axes)==2 and all(a['tag']=='TH' and a['index']==0 and a['scope']=='row' for a in axes)
                    geometry.extend([('axis-left',abs(axes[0]['rect']['x']-axes[1]['rect']['x'])),('axis-width',abs(axes[0]['rect']['width']-axes[1]['rect']['width']))])
                    header=browser.page.locator('#'+browser.prefix+'-table-header')
                    for row,column,value,rs,cs in [c for c in wanted['cells'] if c[0]==1]:
                        h=header.locator('[data-row="1"][data-column="'+str(column)+'"]');expect(h).to_have_count(1);hb=h.bounding_box();bb=boxes[(row,column)]
                        geometry.extend([('header-body-left-'+str(column),abs(hb['x']-bb['x'])),('header-body-right-'+str(column),abs(hb['x']+hb['width']-bb['x']-bb['width']))])
                    if any(delta>1 for _,delta in geometry):errors.append({'owner':owner,'document_id':entry['id'],'table':index,'geometry':geometry,'boxes':{str(k):v for k,v in boxes.items()}})
                    observe('merged-table-visible-geometry',{'owner':owner,'document_id':entry['id'],'index':index,'view':view,'truth':wanted,'boxes':{str(k):v for k,v in boxes.items()},'geometry':geometry})
                    browser.screenshot(truth['key']+'-table-'+str(index))
                    # Window membership and original span metadata remain authoritative;
                    # clipped rendering must not shift another visible source column.
                    if index in (0,1):
                        clipped=browser.table_range((2,2,2,wanted['columns']));assert clipped['window']=={'row_start':2,'row_end':3,'column_start':2,'column_end':wanted['columns']+1}
                        assert clipped['id']==entry['id'] and clipped['origin']==hits[0]['origin'];expect(root.locator('[data-row][data-column]')).to_have_count(1)
                        kept=wanted['cells'][-1];node=root.locator('[data-row="2"][data-column="'+str(kept[1])+'"]');assert node.locator('button').text_content()==kept[2]
                        actual=clipped['cells'][0];expected_location={'part':'word/document.xml','path':'body/table['+str(index+1)+']/row[2]/cell['+str(kept[1])+']'}
                        assert (actual['row'],actual['column'],actual['text'],actual['row_span'],actual['column_span'])==kept and all(actual['location'].get(k)==v for k,v in expected_location.items())
                        box=node.bounding_box();axis=root.locator('tr > th').first.bounding_box();head=browser.page.locator('#'+browser.prefix+'-table-header [data-column="'+str(kept[1])+'"]').bounding_box();assert box and axis and head
                        deltas=[('clipped-header-body-left',abs(box['x']-head['x'])),('clipped-header-body-right',abs(box['x']+box['width']-head['x']-head['width']))]
                        if any(delta>1 for _,delta in deltas):errors.append({'owner':owner,'document_id':entry['id'],'table':index,'geometry':deltas,'clipped':True})
                        observe('merged-table-clipped-window',{'owner':owner,'document_id':entry['id'],'index':index,'view':clipped,'kept_box':box,'axis_box':axis,'header_box':head,'geometry':deltas})
                        browser.screenshot(truth['key']+'-clipped-'+str(index))
                original=browser.info();assert original['id']==entry['id'] and original['sha256']==hashlib.sha256(item['raw']).hexdigest()
        assert not errors,errors
    finally:
        server.stop()
