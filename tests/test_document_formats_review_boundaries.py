"""Independent document structures missed by the first acceptance fixtures."""
from io import BytesIO
import json
import re

import pytest
from PIL import Image,ImageDraw,ImageFont
from reportlab.pdfgen import canvas
from reportlab.lib.utils import ImageReader

from document_helpers import Fixture, observe, fingerprint
from document_formats_table_fixture import workbook
from test_document_formats_retry import keep,cli,ENGINE,DATA,FONT
from test_document_formats_pdf_native import prepare_audit


@pytest.mark.parametrize('key',['NATIVEARTALPHA','NATIVEARTBETA'])
def test_complete_native_pdf_with_uniform_decoration_does_not_need_ocr(tmp_path,monkeypatch,key):
    output=BytesIO();pdf=canvas.Canvas(output,pagesize=(400,300),invariant=1)
    words=[key+' native body',key+' native tail']
    pdf.setFont('Helvetica',12);pdf.drawString(30,250,words[0]);pdf.drawString(30,220,words[1])
    image=Image.new('RGB',(80,40),(30,120,210) if key.endswith('ALPHA') else (180,40,100))
    pdf.drawImage(ImageReader(image),300,240,width=60,height=30)
    cells=[]
    for row in range(3):pdf.line(30,50+row*35,270,50+row*35)
    for col in range(3):pdf.line(30+col*120,50,30+col*120,120)
    for row in (1,2):
        for col in (1,2):
            text=key+'R'+str(row)+'C'+str(col);pdf.setFont('Helvetica',8)
            pdf.drawString(34+(col-1)*120,95-(row-1)*35,text);cells.append((row,col,text))
    pdf.showPage();pdf.save();raw=output.getvalue();keep('native-decoration/'+key+'.pdf',raw)
    f=Fixture(tmp_path);project=f.project(key);path=f.file(key+'.pdf',raw=raw);before=fingerprint(path)
    log=prepare_audit(tmp_path,monkeypatch)
    source=f.add(path,[project]);f.refresh(source);entry,=f.files(source)
    hits=f.search(key,scope='project',project_id=project,local=True,limit=50)['results'];hit,=hits
    value=f.read(hit,start=0,end=hit['text_length']);table,=value['tables']
    view=f.read(hit,view='table',table_id=table['table_id'])
    assert value['text']=='\n'.join(words+[c[2] for c in cells])
    assert (view['rows'],view['columns'])==(2,2)
    assert {(c['row'],c['column'],c['text'],c['row_span'],c['column_span']) for c in view['cells']}=={(r,c,t,1,1) for r,c,t in cells}
    assert all(loc['method']=='native' and loc['page']==1 for loc in value['locations'])
    download=f.client.post('/api/documents/original',json={'reference':hit['reference']})
    assert download.status_code==200 and download.content==raw and fingerprint(path)==before
    observe('native-decoration-complete-observation',{'key':key,'entry':entry,'hit':hit,'text':value,'table':view,'original_sha256':before['sha256']})
    assert entry['latest_attempt']['status']=='ready' and entry['published_snapshot']['status']=='ready'
    assert value['coverage']['errors']==[] and not any(u.get('method')=='ocr' for u in value['coverage']['units'])
    assert not log.exists() or log.read_bytes()==b''


@pytest.mark.parametrize('key',['COVEREDALPHA','COVEREDBETA'])
def test_scanned_body_with_complete_native_text_layer_needs_no_ocr(tmp_path,monkeypatch,key):
    import pypdfium2
    words=[key+' searchable original body',key+' independently known tail']
    def add_text(pdf,invisible=False):
        for index,word in enumerate(words):
            text=pdf.beginText();text.setFont('Helvetica',12);text.setTextOrigin(30,250-index*30)
            if invisible:text.setTextRenderMode(3)
            text.textOut(word);pdf.drawText(text)
    source=BytesIO();pdf=canvas.Canvas(source,pagesize=(400,300),invariant=1);add_text(pdf);pdf.showPage();pdf.save()
    with pypdfium2.PdfDocument(source.getvalue()) as document:
        page=document[0];bitmap=page.render(scale=300/72)
        try:image=bitmap.to_pil().convert('RGB')
        finally:bitmap.close();page.close()
    assert image.getextrema()==((0,255),(0,255),(0,255))
    png=BytesIO();image.save(png,format='PNG');keep('covered-native/'+key+'.png',png.getvalue())
    output=BytesIO();pdf=canvas.Canvas(output,pagesize=(400,300),invariant=1)
    pdf.drawImage(ImageReader(image),0,0,width=400,height=300);add_text(pdf,True);pdf.showPage();pdf.save();image.close()
    raw=output.getvalue();keep('covered-native/'+key+'.pdf',raw)
    f=Fixture(tmp_path);project=f.project(key);path=f.file(key+'.pdf',raw=raw);before=fingerprint(path)
    audit=prepare_audit(tmp_path,monkeypatch)
    source=f.add(path,[project]);f.refresh(source);row,=f.files(source)
    hit,=f.search(key,scope='project',project_id=project,local=True,limit=50)['results']
    value=f.read(hit,start=0,end=hit['text_length'])
    assert value['text']=='\n'.join(words) and value['tables']==[]
    assert all(loc['method']=='native' and loc['page']==1 for loc in value['locations'])
    original=f.client.post('/api/documents/original',json={'reference':hit['reference']})
    assert original.status_code==200 and original.content==raw and fingerprint(path)==before
    observe('complete-native-layer-observation',{'row':row,'read':value,'source_words':words,'fingerprint':before})
    assert row['latest_attempt']['status']=='ready' and value['coverage']['errors']==[]
    assert not audit.exists() or audit.read_bytes()==b''


@pytest.mark.skipif(not all((ENGINE,DATA,FONT)),reason='requires prepared real local OCR and font for mixed cells')
@pytest.mark.parametrize('key',['HYBRIDALPHA','HYBRIDBETA'])
def test_native_grid_preserves_native_headers_and_scanned_cell_values(tmp_path,key):
    source=BytesIO();pdf=canvas.Canvas(source,pagesize=(400,300),invariant=1)
    heading=key+' native heading';pdf.setFont('Helvetica',12);pdf.drawString(20,250,heading)
    for row in range(3):pdf.line(20,60+row*60,380,60+row*60)
    for column in range(3):pdf.line(20+column*180,60,20+column*180,180)
    headers=[key+'H1',key+'H2'];values=['ALPHA 73428','TOTAL 128.50'] if key.endswith('ALPHA') else ['BETA 45679','TOTAL 246.75']
    for column,(header,value) in enumerate(zip(headers,values,strict=True)):
        pdf.drawString(28+column*180,150,header)
        image=Image.new('RGB',(700,160),'white');draw=ImageDraw.Draw(image)
        draw.text((20,35),value,font=ImageFont.truetype(FONT,60),fill='black')
        png=BytesIO();image.save(png,format='PNG');keep('hybrid-grid/'+key+'-'+str(column)+'.png',png.getvalue())
        pdf.drawImage(ImageReader(image),24+column*180,66,width=172,height=42);image.close()
    pdf.showPage();pdf.save();raw=source.getvalue();keep('hybrid-grid/'+key+'.pdf',raw)
    f=Fixture(tmp_path);project=f.project(key)
    current=cli(f,'processing-status')['config']['revision']
    cli(f,'processing-configure','--expected-revision',current,'--ocr-executable',ENGINE,'--ocr-data-dir',DATA,'--languages','chi_sim+eng')
    path=f.file(key+'.pdf',raw=raw);before=fingerprint(path);source=f.add(path,[project]);f.refresh(source)
    row,=f.files(source);hit,=f.search(key,scope='project',project_id=project,local=True,limit=50)['results']
    value=f.read(hit,start=0,end=hit['text_length']);summary,=value['tables'];table=f.read(hit,view='table',table_id=summary['table_id'])
    original=f.client.post('/api/documents/original',json={'reference':hit['reference']})
    assert original.status_code==200 and original.content==raw and fingerprint(path)==before
    observe('native-grid-scanned-cells-observation',{'key':key,'row':row,'read':value,'table':table,'source_headers':headers,'source_values':values})
    assert row['latest_attempt']['status']=='ready' and value['coverage']['errors']==[]
    assert (table['rows'],table['columns'])==(2,2)
    expected={(1,column+1,header) for column,header in enumerate(headers)}|{(2,column+1,text) for column,text in enumerate(values)}
    assert {(c['row'],c['column'],c['text']) for c in table['cells']}==expected and len(table['cells'])==4
    assert value['text']=='\n'.join([heading,*headers,*values])
    assert all(value['text'].count(word)==1 for word in [heading,*headers,*values])
    for word,method in [(heading,'native'),*[(w,'native') for w in headers],*[(w,'ocr') for w in values]]:
        start=value['text'].index(word);end=start+len(word)
        locations=[loc for loc in value['locations'] if loc.get('start',end)<end and loc.get('end',start)>start]
        assert locations and all(loc['method']==method and loc['page']==1 for loc in locations)
    assert all(c['location']['method']==('native' if c['row']==1 else 'ocr') for c in table['cells'])


@pytest.mark.parametrize('key',['BLANKMERGEALPHA','BLANKMERGEBETA'])
def test_explicit_blank_xlsx_merge_preserves_structure_without_filling_rectangle(tmp_path,key):
    raw,text=workbook([{'name':key,'cells':[{'row':5,'column':4,'text':key+' anchor'}],
                        'merges':['A1:C2']}])
    keep('blank-merge/'+key+'.xlsx',raw)
    f=Fixture(tmp_path);project=f.project(key);path=f.file(key+'.xlsx',raw=raw);before=fingerprint(path)
    source=f.add(path,[project]);f.refresh(source);entry,=f.files(source)
    hit,=f.search(key,scope='project',project_id=project,local=True,limit=50)['results']
    value=f.read(hit,start=0,end=hit['text_length']);summary,=value['tables']
    table=f.read(hit,view='table',table_id=summary['table_id'],row_start=1,row_end=6,column_start=1,column_end=5)
    assert value['text']==text and entry['latest_attempt']['status']=='ready' and (table['rows'],table['columns'])==(5,4)
    assert any(c['row']==5 and c['column']==4 and c['text']==key+' anchor' for c in table['cells'])
    assert fingerprint(path)==before
    observe('explicit-blank-merge-observation',{'key':key,'entry':entry,'read':value,'table':table})
    ranges={(c['row'],c['column'],c['row']+c['row_span']-1,c['column']+c['column_span']-1)
            for c in table['cells'] if c['row_span']>1 or c['column_span']>1}
    for name in ('merged_ranges','merges'):
        for merged in table.get(name,[]):
            if isinstance(merged,str):
                match=re.fullmatch(r'([A-Z]+)([1-9][0-9]*):([A-Z]+)([1-9][0-9]*)',merged);assert match
                def column(s):
                    n=0
                    for char in s:n=n*26+ord(char)-64
                    return n
                ranges.add((int(match[2]),column(match[1]),int(match[4]),column(match[3])))
            else:ranges.add(tuple(merged[k] for k in ('row_start','column_start','row_end','column_end')))
    assert (1,1,2,3) in ranges
    assert [c['text'] for c in table['cells'] if c['text']]==[key+' anchor']
    assert len(table['cells'])==len({(c['row'],c['column']) for c in table['cells']})
    for blank in [c for c in table['cells'] if c['row']==c['column']==1]:
        assert blank['text']=='' and blank['type']=='empty'
        assert blank['location']['coordinate']=='A1' and blank['location']['sheet']==key
