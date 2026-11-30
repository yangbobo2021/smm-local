"""B2 formula caches distinguish absent numeric results from real empty strings."""
from io import BytesIO
from zipfile import ZipFile,ZIP_DEFLATED
from xml.etree import ElementTree as ET
import hashlib,json,re
import pytest
from document_formats_xlsx_fixture import xlsx_fixture,S
from document_helpers import observe
from test_document_formats_management import Creator
from test_document_formats_retry import keep
from test_hub_documents_contracts import w


def empty_numeric_cache_input(key,explicit_numeric):
    raw,truth=xlsx_fixture(key)
    with ZipFile(BytesIO(raw)) as z:parts={n:z.read(n) for n in z.namelist()}
    sheet=ET.fromstring(parts['xl/worksheets/sheet1.xml']);ns={'s':S}
    target=sheet.find('.//s:c[@r="E2"]',ns);assert target is not None and target.find('s:v',ns) is None
    if explicit_numeric:target.set('t','n')
    ET.SubElement(target,'{'+S+'}v')
    row=sheet.find('.//s:row[@r="2"]',ns)
    controls=[('K2','n','SUM(0,0)','0','number','0'),('L2','b','FALSE()','0','boolean','FALSE'),('M2','e','1/0','#DIV/0!','error','#DIV/0!'),('N2','str','"saved"','saved','string','saved'),('O2','n','SUM(2,3)','5','number','5')]
    for coordinate,kind,formula,value,typ,text in controls:
        cell=ET.SubElement(row,'{'+S+'}c',{'r':coordinate,'t':kind});ET.SubElement(cell,'{'+S+'}f').text=formula;ET.SubElement(cell,'{'+S+'}v').text=value
        truth['sheets']['Main'][coordinate]={'type':'formula','formula':formula,'text':'='+formula+' [cached: '+text+']','cache':{'status':'present','value':value,'type':typ,'freshness':'unknown'}}
    parts['xl/worksheets/sheet1.xml']=ET.tostring(sheet,encoding='utf-8',xml_declaration=True)
    out=BytesIO()
    with ZipFile(out,'w',ZIP_DEFLATED) as z:
        for name,value in parts.items():z.writestr(name,value)
    return out.getvalue(),truth


@pytest.mark.parametrize('owner',['local','hub'])
def test_empty_numeric_formula_cache_is_missing_but_string_empty_is_present(w,owner):
    # TC-008-xlsx / xlsx-formulas: two actual creators and two independent projects/files.
    creator=Creator(w,owner);observed=[]
    for number,(project,explicit) in enumerate(zip(creator.projects,[False,True])):
        key=owner+'emptycache'+str(number);raw,truth=empty_numeric_cache_input(key,explicit)
        item={'name':key+'.xlsx','format':'xlsx','project':project,'raw':raw,'status':'ready','truth':truth}
        keep('inputs/'+item['name'],raw);keep('truth/'+key+'.json',json.dumps(truth,ensure_ascii=False).encode())
        uid,receipt,entry=creator.upload(item,raw);assert entry['latest_attempt']['status']=='ready'
        title=truth['sheets']['Main']['A1']['text']
        hits=creator.request('POST','/documents/search',{**creator.context,'query':title,'scope':'project','project_id':project['id'],'limit':50,**({'local':True} if owner=='local' else {})}).json()['results']
        assert len(hits)==1 and hits[0]['id']==entry['id'];hit=hits[0]
        with creator.db.connect() as c:archive=json.loads(c.execute("SELECT value FROM settings WHERE key='archive:identity'").fetchone()[0])
        origin={'device_id':w.device if owner=='local' else creator.context['hub_id'],'archive_id':archive,'document_id':entry['id']}
        body={**creator.context,'reference':hit['reference']}
        value=creator.request('POST','/documents/read',{**body,'start':0,'end':entry['text_length']}).json()
        table=next(t for t in value['tables'] if t['location']['sheet']=='Main')
        view=creator.request('POST','/documents/read',{**body,'view':'table','table_id':table['table_id'],'row_start':1,'row_end':4,'column_start':1,'column_end':16}).json()
        cells={c['location']['coordinate']:c for c in view['cells']};assert len(cells)==len(view['cells'])
        assert cells['A1']['text']==title and value['text'].count(title)==1
        for actual in [hit,value,view]:
            assert actual['id']==entry['id'] and actual['origin']==origin and actual['format']=='xlsx'
            assert actual['sha256']==hashlib.sha256(raw).hexdigest() and actual['version']==actual['processing_version']==1
        download=creator.request('POST','/documents/original',body).content;assert download==raw
        result={'owner':owner,'explicit_numeric':explicit,'document_id':entry['id'],'entry':entry,'read':value,'table':view,'truth':truth,'sha256':hashlib.sha256(raw).hexdigest()};observe('empty-numeric-formula-cache',result);observed.append((cells,truth,value))
    errors=[]
    for cells,truth,value in observed:
        for coordinate in ['D2','E2','F2','C3','K2','L2','M2','N2','O2']:
            actual=cells[coordinate];expected=truth['sheets']['Main'][coordinate]
            if actual['formula']!=expected['formula'] or actual['cache']!=expected['cache'] or actual['text']!=expected['text']:errors.append({'coordinate':coordinate,'actual':actual,'expected':expected})
            assert actual['location']['sheet']=='Main' and actual['location']['coordinate']==coordinate
            letters,row=re.fullmatch(r'([A-Z]+)([1-9][0-9]*)',coordinate).groups();column=0
            for letter in letters:column=column*26+ord(letter)-64
            assert actual['row']==int(row) and actual['column']==column
            assert actual['text'] in value['text']
        assert cells['F2']['cache']=={'status':'present','value':'','type':'string','freshness':'unknown'}
        assert cells['K2']['cache']['value']==cells['L2']['cache']['value']=='0'
    assert not errors,errors
