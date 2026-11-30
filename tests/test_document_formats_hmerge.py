"""DOCX hMerge is an alternative representation of the same logical grid."""
from io import BytesIO
from zipfile import ZipFile
from xml.etree import ElementTree as ET

import pytest
from document_formats_fixtures import docx_fixture, package, W
from smm_local.document_formats.word import parse
from smm_local.document_results import sha, hit_context
from test_hub_documents_contracts import w
from test_document_formats_retry import keep

NS = {'w': W}


def hmerge_material(key, explicit=False, continued_text=False):
    raw, truth = docx_fixture(key)
    with ZipFile(BytesIO(raw)) as source:
        files = {name: source.read(name) for name in source.namelist()}
    root = ET.fromstring(files['word/document.xml'])
    row = root.find('./w:body/w:tbl/w:tr[2]', NS)
    first = row.find('w:tc', NS)
    props = first.find('w:tcPr', NS)
    props.remove(props.find('w:gridSpan', NS))
    ET.SubElement(props, '{'+W+'}hMerge', {'{'+W+'}val':'restart'})
    second = ET.SubElement(row, '{'+W+'}tc')
    second_props = ET.SubElement(second, '{'+W+'}tcPr')
    ET.SubElement(second_props, '{'+W+'}hMerge', {'{'+W+'}val':'continue'} if explicit else {})
    paragraph = ET.SubElement(second, '{'+W+'}p')
    extra = key+'ContinuedCell'
    if continued_text:
        ET.SubElement(ET.SubElement(paragraph, '{'+W+'}r'), '{'+W+'}t').text = extra
    files['word/document.xml'] = ET.tostring(root)
    raw = package(files)
    keep('inputs/'+key+'-'+str(explicit)+'-'+str(continued_text)+'.docx',raw)
    return raw, truth, extra


@pytest.mark.parametrize('explicit', [False, True], ids=['implicit-continue', 'explicit-continue'])
@pytest.mark.parametrize('continued_text', [False, True], ids=['empty', 'text'])
def test_hmerge_preserves_grid_text_and_actual_source_locations(explicit, continued_text):
    # @case-id: TC-008-word-hmerge
    for key in ('HMergeAlpha', 'HMergeBeta'):
        raw, truth, extra = hmerge_material(key, explicit, continued_text)
        result = parse(raw, sha(raw), {'fixture':'hmerge'})
        assert all(word in result['text'] for word in truth['words'])
        outer = next(t for t in result['tables'] if t['location']['path']=='body/table[1]')
        assert (outer['rows'], outer['columns']) == (2, 2)
        master = next(c for c in outer['cells'] if c['row']==2)
        assert (master['column'],master['row_span'],master['column_span']) == (1,1,2)
        assert len([c for c in outer['cells'] if c['row']==2]) == 1
        expected = key+'MergedWide'+ ('\n'+extra if continued_text else '')
        assert master['text'] == expected
        for token in ([key+'MergedWide', extra] if continued_text else [key+'MergedWide']):
            assert result['text'].count(token) == 1
            context, _, _ = hit_context(result, result['text'].index(token))
            assert context['table_id']==outer['table_id']
            assert [(c['row'],c['column'],c['column_span']) for c in context['matched_cells']]==[(2,1,2)]
        if continued_text:
            actual = [loc for loc in result['locations'] if result['text'][loc['start']:loc['end']]==extra]
            assert len(actual)==1 and actual[0]['path']=='body/table[1]/row[2]/cell[2]/paragraph[1]'
        # Existing nested table and vertical merge remain independently correct.
        for path, expected in zip(truth['table_paths'][1:], truth['tables'][1:]):
            table = next(t for t in result['tables'] if t['location']['path']==path)
            assert [(c['row'],c['column'],c['text'],c['row_span'],c['column_span']) for c in table['cells']]==expected


def test_horizontal_groups_with_gridspan_vertical_merge_and_nested_table():
    for key in ('CombinedAlpha', 'CombinedBeta'):
        base, _ = docx_fixture(key)
        with ZipFile(BytesIO(base)) as source:
            files = {name:source.read(name) for name in source.namelist()}
        p = lambda word: '<w:p><w:r><w:t>'+word+'</w:t></w:r></w:p>'
        cell = lambda text, props: '<w:tc><w:tcPr>'+props+'</w:tcPr>'+text+'</w:tc>'
        restart = '<w:hMerge w:val="restart"/>'
        continuation = '<w:hMerge/>'
        vstart = '<w:vMerge w:val="restart"/>'
        vcont = '<w:vMerge/>'
        gridspan = '<w:gridSpan w:val="2"/>'
        nested = '<w:tbl><w:tr>'+cell(p(key+'Nested'), '')+'</w:tr></w:tbl>'
        first = cell(p(key+'A'), restart+gridspan+vstart)+cell(p(key+'B')+nested, continuation+vstart)+cell(p(key+'C'), '')
        second = cell(p(''), restart+gridspan+vcont)+cell(p(''), continuation+vcont)+cell(p(key+'D'), '')
        body = '<w:tbl><w:tr>'+first+'</w:tr><w:tr>'+second+'</w:tr></w:tbl>'
        files['word/document.xml'] = '<w:document xmlns:w="'+W+'"><w:body>'+body+'</w:body></w:document>'
        raw = package(files)
        keep('inputs/'+key+'.docx',raw)
        result = parse(raw, sha(raw), {})
        assert result['text']=='\n'.join(key+x for x in ('A','B','Nested','C','D','Header','Footer','Footnote','Endnote'))
        outer = next(t for t in result['tables'] if t['location']['path']=='body/table[1]')
        assert (outer['rows'],outer['columns'])==(2,4)
        assert [(c['row'],c['column'],c['row_span'],c['column_span'],c['text']) for c in outer['cells']]==[
            (1,1,2,3,key+'A\n'+key+'B'),(1,4,1,1,key+'C'),(2,4,1,1,key+'D')]
        nested_table = next(t for t in result['tables'] if t['location']['path'].endswith('/cell[3]/table[1]'))
        assert [(c['row'],c['column'],c['text']) for c in nested_table['cells']]==[(1,1,key+'Nested')]
        for token, target, coord in [(key+'B',outer,(1,1)),(key+'Nested',nested_table,(1,1))]:
            context,_,_=hit_context(result,result['text'].index(token))
            assert context['table_id']==target['table_id']
            assert [(c['row'],c['column']) for c in context['matched_cells']]==[coord]


@pytest.mark.parametrize('owner', ['local', 'hub'])
def test_hmerge_creator_public_search_table_and_original(w, owner):
    from test_document_formats_recovery_identity import hub_cli
    for label in ('Alpha', 'Beta'):
        raw, truth, extra = hmerge_material(owner+'Public'+label, continued_text=True)
        if owner=='hub':
            project=w.hub_project(label)
            path=w.root/(owner+label+'.docx');path.write_bytes(raw)
            source=hub_cli(w,'add',str(path),'--project-id',str(project['id']))
            hub_cli(w,'refresh','--source-id',source['id'])
            search=lambda q:w.search_hub(q,limit=50)['results']
            read=lambda hit,**kw:w.read_hub(hit,**kw)
        else:
            project=w.project(label)
            path=w.local.file(owner+label+'.docx',raw=raw)
            source=w.local.add(path,[project]);w.local.refresh(source)
            search=lambda q:w.local.search(q,local=True,limit=50)['results']
            read=lambda hit,**kw:w.local.read(hit,**kw)
        hits=search(extra);assert len(hits)==1
        hit=hits[0];assert hit['sha256']==sha(raw)
        context=hit['table_context'];assert [(c['row'],c['column'],c['column_span']) for c in context['matched_cells']]==[(2,1,2)]
        text=read(hit,start=0,end=hit['text_length'])
        assert extra in text['text'] and all(word in text['text'] for word in truth['words'])
        table=read(hit,view='table',table_id=context['table_id'])
        master=next(c for c in table['cells'] if c['row']==2)
        assert master['column_span']==2 and master['text']==owner+'Public'+label+'MergedWide\n'+extra
        client=w.hub if owner=='hub' else w.local.client
        prefix='/v1' if owner=='hub' else '/api'
        body={'reference':hit['reference'],**(w.context() if owner=='hub' else {})}
        original=client.post(prefix+'/documents/original',json=body)
        assert original.status_code==200 and original.content==raw
        keep('downloads/'+sha(raw)+'.docx',original.content)
