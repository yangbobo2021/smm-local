"""B2: missing formula caches do not validate a nonexistent typed value."""
from io import BytesIO
from zipfile import ZipFile,ZIP_DEFLATED
from xml.etree import ElementTree as ET
import hashlib,json
import pytest
from document_formats_xlsx_fixture import S
from test_document_formats_empty_formula_cache import empty_numeric_cache_input
from document_helpers import observe
from test_document_formats_management import Creator
from test_document_formats_retry import keep
from test_hub_documents_contracts import w


def typed_missing_input(key,kind):
    raw,truth=empty_numeric_cache_input(key,False)
    with ZipFile(BytesIO(raw)) as z:parts={n:z.read(n) for n in z.namelist()}
    root=ET.fromstring(parts['xl/worksheets/sheet1.xml']);cell=root.find('.//{'+S+'}c[@r="E2"]')
    cell.set('t',kind);formula={'n':'SUM(0,0)','b':'FALSE()','e':'1/0','s':'"uncached"','d':'DATE(2024,1,1)'}[kind]
    cell.find('{'+S+'}f').text=formula
    for node in list(cell):
        if node.tag=='{'+S+'}v':cell.remove(node)
    expected={'type':'formula','formula':formula,'text':'='+formula+' [cache: missing]','cache':{'status':'missing','value':None,'freshness':'unknown'}}
    truth['sheets']['Main']['E2']=expected
    row=root.find('.//{'+S+'}row[@r="2"]')
    for coordinate,kind_,formula_,value,text,cache_type in [
        ('Q2','s','"cached"','0',truth['sheets']['Main']['A1']['text'],'string'),
        ('R2','d','DATE(2024,1,1)','2024-01-01T00:00:00','2024-01-01T00:00:00','date')]:
        control=ET.SubElement(row,'{'+S+'}c',{'r':coordinate,'t':kind_});ET.SubElement(control,'{'+S+'}f').text=formula_;ET.SubElement(control,'{'+S+'}v').text=value
        truth['sheets']['Main'][coordinate]={'type':'formula','formula':formula_,'text':'='+formula_+' [cached: '+text+']','cache':{'status':'present','value':value,'type':cache_type,'freshness':'unknown'}}
    parts['xl/worksheets/sheet1.xml']=ET.tostring(root,encoding='utf-8',xml_declaration=True)
    out=BytesIO()
    with ZipFile(out,'w',ZIP_DEFLATED) as z:
        for name,value in parts.items():z.writestr(name,value)
    return out.getvalue(),truth


@pytest.mark.parametrize('owner',['local','hub'])
def test_formula_without_typed_cache_preserves_formula_and_searchable_workbook(w,owner):
    # TC-008-xlsx / xlsx-formulas. Values are never calculated by the test/product.
    creator=Creator(w,owner);errors=[]
    for kind in ['n','b','e','s','d']:
        for project_number,project in enumerate(creator.projects):
            key=owner+'typedcache'+kind+str(project_number);raw,truth=typed_missing_input(key,kind)
            item={'name':key+'.xlsx','format':'xlsx','project':project,'raw':raw,'status':'ready','truth':truth}
            keep('inputs/'+item['name'],raw);keep('truth/'+key+'.json',json.dumps(truth,ensure_ascii=False).encode())
            uid,receipt,entry=creator.upload(item,raw)
            observe('typed-cache-publication',{'owner':owner,'kind':kind,'project_number':project_number,'project':project,'receipt':receipt,'entry':entry})
            if entry['latest_attempt']['status']!='ready':
                errors.append({'kind':kind,'project_number':project_number,'id':entry['id'],'attempt':entry['latest_attempt']});continue
            title=truth['sheets']['Main']['A1']['text']
            hits=creator.request('POST','/documents/search',{**creator.context,'query':title,'scope':'project','project_id':project['id'],'limit':50,**({'local':True} if owner=='local' else {})}).json()['results']
            assert len(hits)==1 and hits[0]['id']==entry['id'];hit=hits[0];body={**creator.context,'reference':hit['reference']}
            value=creator.request('POST','/documents/read',{**body,'start':0,'end':hit['text_length']}).json()
            table=next(t for t in value['tables'] if t['location']['sheet']=='Main')
            view=creator.request('POST','/documents/read',{**body,'view':'table','table_id':table['table_id'],'row_start':1,'row_end':4,'column_start':1,'column_end':19}).json()
            cells={c['location']['coordinate']:c for c in view['cells']};assert len(cells)==len(view['cells'])
            assert value['origin']==hit['origin']==view['origin'] and value['origin']['document_id']==entry['id']
            for response in [hit,value,view]:
                assert response['id']==entry['id'] and response['sha256']==hashlib.sha256(raw).hexdigest() and response['format']=='xlsx'
                assert response['version']==response['processing_version']==1
            for coordinate in ['D2','E2','F2','C3','K2','L2','M2','N2','O2','Q2','R2']:
                actual=cells[coordinate];expected=truth['sheets']['Main'][coordinate]
                if any(actual[k]!=expected[k] for k in ['formula','cache','text']):errors.append({'kind':kind,'project_number':project_number,'coordinate':coordinate,'actual':actual,'expected':expected})
                assert actual['location']['sheet']=='Main' and actual['text'] in value['text']
            assert creator.request('POST','/documents/original',body).content==raw
            observe('typed-cache-result',{'owner':owner,'kind':kind,'project_number':project_number,'id':entry['id'],'read':value,'table':view,'raw_sha256':hashlib.sha256(raw).hexdigest()})
    assert not errors,errors


@pytest.mark.parametrize('owner',['local','hub'])
@pytest.mark.parametrize('kind,value',[('n','invalid-number'),('b','2'),('s','invalid-index'),('d','invalid-date'),('unknown','1'),('b',''),('s',''),('d','')])
def test_present_invalid_typed_formula_cache_is_rejected(w,owner,kind,value):
    # TC-008-xlsx / xlsx-formulas: absent v is distinct from an invalid present cache.
    creator=Creator(w,owner);project=creator.projects[0];key=owner+'invalidcache'+kind+('empty' if not value else 'value')
    raw,truth=typed_missing_input(key,'n')
    with ZipFile(BytesIO(raw)) as z:parts={n:z.read(n) for n in z.namelist()}
    root=ET.fromstring(parts['xl/worksheets/sheet1.xml']);cell=root.find('.//{'+S+'}c[@r="E2"]');cell.set('t',kind);ET.SubElement(cell,'{'+S+'}v').text=value
    parts['xl/worksheets/sheet1.xml']=ET.tostring(root,encoding='utf-8',xml_declaration=True);out=BytesIO()
    with ZipFile(out,'w',ZIP_DEFLATED) as z:
        for name,part in parts.items():z.writestr(name,part)
    raw=out.getvalue();item={'name':key+'.xlsx','format':'xlsx','project':project,'raw':raw,'status':'failed','truth':truth}
    keep('invalid-inputs/'+item['name'],raw)
    uid,receipt,entry=creator.upload(item,raw)
    assert entry['latest_attempt']['status']=='failed' and entry['latest_attempt']['error']
    assert entry['version']==entry['processing_version']==0 and entry['published_snapshot'] is None
    assert entry['retry_target']['sha256']==hashlib.sha256(raw).hexdigest()
    hits=creator.request('POST','/documents/search',{**creator.context,'query':truth['sheets']['Main']['A1']['text'],'scope':'project','project_id':project['id'],'limit':50,**({'local':True} if owner=='local' else {})}).json()['results']
    assert hits==[]
    observe('invalid-typed-cache-rejected',{'owner':owner,'kind':kind,'value':value,'receipt':receipt,'entry':entry,'search':hits,'raw_sha256':hashlib.sha256(raw).hexdigest()})
