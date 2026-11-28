"""Visible CID glyphs with an unreliable Unicode map must not be masked."""
from io import BytesIO
from pathlib import Path

import pdfplumber
import pytest
import reportlab
from reportlab.pdfbase.ttfonts import TTFont
from document_formats_pdf_security_fixture import pdf_objects,stream

from document_helpers import Fixture,observe,fingerprint
from test_document_formats_retry import ENGINE,DATA,FONT,cli,keep


def cid_grid(key):
    font_path=Path(reportlab.__file__).parent/'fonts/Vera.ttf'
    face=TTFont('sourceCID'+key,str(font_path)).face
    words=['ITEM CODE','TOTAL USD',key+' 73428','TOTAL 128.50']
    widths={face.charToGlyph[ord(ch)]:face.charWidths[ord(ch)] for word in words for ch in word}
    width_text=' '.join(str(gid)+' ['+str(width)+']' for gid,width in sorted(widths.items()))
    heading=key+' heading'
    content=['BT /Fgood 12 Tf 20 250 Td ('+heading+') Tj ET','0.6 w']
    for y in (60,120,180):content.append(f'20 {y} m 380 {y} l S')
    for x in (20,200,380):content.append(f'{x} 60 m {x} 180 l S')
    for index,word in enumerate(words):
        encoded=''.join(f'{face.charToGlyph[ord(ch)]:04x}' for ch in word)
        text=f'<{encoded}>'
        font='Fbad'
        if key=='BETA' and index<2:font='Fgood';text='('+word+')'
        content.append(f'BT /{font} 12 Tf {28+index%2*180} {150-index//2*60} Td {text} Tj ET')
    font_bytes=font_path.read_bytes()
    descriptor=('<< /Type /FontDescriptor /FontName /BitstreamVeraSans /Flags 4 /FontBBox ['+' '.join(str(v) for v in face.bbox)+'] /ItalicAngle 0 /Ascent '+str(face.ascent)+' /Descent '+str(face.descent)+' /CapHeight '+str(face.capHeight)+' /StemV 80 /FontFile2 9 0 R >>').encode()
    cid=('<< /Type /Font /Subtype /CIDFontType2 /BaseFont /BitstreamVeraSans /CIDSystemInfo << /Registry (Adobe) /Ordering (Identity) /Supplement 0 >> /FontDescriptor 8 0 R /CIDToGIDMap /Identity /DW 1000 /W ['+width_text+'] >>').encode()
    cmap=('/CIDInit /ProcSet findresource begin 12 dict begin begincmap /CIDSystemInfo << /Registry (Adobe) /Ordering (UCS) /Supplement 0 >> def /CMapName /UnreliableUnicode def /CMapType 2 def 1 begincodespacerange <0000> <FFFF> endcodespacerange '+str(len(widths))+' beginbfchar '+' '.join(f'<{gid:04x}> <FFFD>' for gid in sorted(widths))+' endbfchar endcmap CMapName currentdict /CMap defineresource pop end end').encode()
    objects=[b'<< /Type /Catalog /Pages 2 0 R >>',b'<< /Type /Pages /Count 1 /Kids [3 0 R] >>',
        b'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 400 300] /Resources << /Font << /Fgood 5 0 R /Fbad 6 0 R >> >> /Contents 4 0 R >>',
        stream(b'', '\n'.join(content).encode('ascii')),
        b'<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>',
        b'<< /Type /Font /Subtype /Type0 /BaseFont /BitstreamVeraSans /Encoding /Identity-H /DescendantFonts [7 0 R] /ToUnicode 10 0 R >>',cid,descriptor,
        stream(b'/Length1 '+str(len(font_bytes)).encode(),font_bytes),stream(b'',cmap)]
    raw=pdf_objects(objects)
    keep('unreliable-cid/source-'+key+'.pdf',raw)
    with pdfplumber.open(BytesIO(raw)) as pdf:
        table,=pdf.pages[0].find_tables();values=table.extract()
        assert all(('\ufffd' in text) == (key!='BETA' or ri==1) for ri,row in enumerate(values) for text in row),values
        assert heading in pdf.pages[0].extract_text()
    return raw,heading,words


@pytest.mark.skipif(not all((ENGINE,DATA,FONT)),reason='requires prepared actual local OCR')
@pytest.mark.parametrize('key',['ALPHA','BETA'])
@pytest.mark.parametrize('configured',[False,True])
def test_unreliable_native_table_mapping_recovers_visible_cells_with_ocr(tmp_path,key,configured):
    raw,heading,words=cid_grid(key);keep('unreliable-cid/'+key+'.pdf',raw)
    f=Fixture(tmp_path);project=f.project(key)
    if configured:
        current=cli(f,'processing-status')['config']['revision']
        cli(f,'processing-configure','--expected-revision',current,'--ocr-executable',ENGINE,'--ocr-data-dir',DATA,'--languages','chi_sim+eng')
    path=f.file(key+'.pdf',raw=raw);before=fingerprint(path);source=f.add(path,[project]);f.refresh(source)
    row,=f.files(source);hit,=f.search(heading,scope='project',project_id=project,local=True,limit=50)['results']
    value=f.read(hit,start=0,end=hit['text_length']);summary,=value['tables'];table=f.read(hit,view='table',table_id=summary['table_id'])
    original=f.client.post('/api/documents/original',json={'reference':hit['reference']})
    assert original.status_code==200 and original.content==raw and fingerprint(path)==before
    observe('unreliable-grid-result',{'key':key,'row':row,'read':value,'table':table,'source_heading':heading,'source_words':words})
    assert (table['rows'],table['columns'])==(2,2)
    assert table['location']['bbox']==pytest.approx([.05,.4,.95,.8])
    for loc in [*value['locations'],table['location'],*[c['location'] for c in table['cells']]]:
        assert loc['page']==1 and loc['page_width']==400 and loc['page_height']==300
    for cell in table['cells']:
        r,c=cell['row'],cell['column']
        assert cell['location']['bbox']==pytest.approx([.05+(c-1)*.45,.4+(r-1)*.2,.05+c*.45,.4+r*.2])
    expected=[(i//2+1,i%2+1,text if configured or key=='BETA' and i<2 else None) for i,text in enumerate(words)]
    assert [(c['row'],c['column'],c['text']) for c in table['cells']]==expected
    assert value['text']=='\n'.join([heading,*[v for _,__,v in expected if v is not None]])
    for (r,c,text),anchor in zip(expected,['ITEM','USD','73428','128.50'],strict=True):
        if text is None:continue
        found,=f.search(anchor,scope='project',project_id=project,local=True,limit=50)['results']
        assert found['id']==row['id'] and found['table_context']['table_id']==summary['table_id']
        assert [(cell['row'],cell['column']) for cell in found['table_context']['matched_cells']]==[(r,c)]
    if configured:
        assert row['latest_attempt']['status']=='ready' and value['coverage']['errors']==[]
        assert all(c['location']['method']==('native' if key=='BETA' and c['row']==1 else 'ocr') and c['location']['page']==1 for c in table['cells'])
    else:
        assert row['latest_attempt']['status']=='partial' and row['published_snapshot']['status']=='partial' and value['coverage']['errors']
        assert all(c['type']=='unrecognized' and c.get('reason') for c in table['cells'] if c['text'] is None)
        assert f.search('73428',scope='project',project_id=project,local=True)['results']==[]
