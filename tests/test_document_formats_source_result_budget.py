"""The source result quota counts all complete bundles, including deduplicated bytes."""
from importlib.metadata import version
from io import BytesIO
import gzip
import json
import shutil

import pytest

from document_helpers import Fixture, observe, fingerprint
from document_formats_fixtures import package, W, REL, R, CT, docx_fixture
from test_document_formats_source_budget import read_complete
from test_document_formats_ocr_page_limit import sha
from test_document_formats_retry import keep

MIB = 1024**2


def single_cell(text, excluded):
    body = '<w:tbl><w:tr><w:tc><w:p><w:r><w:t xml:space="preserve">' + text + '</w:t></w:r></w:p></w:tc></w:tr></w:tbl>'
    if excluded: body += '<w:p><w:r><w:drawing/></w:r></w:p>'
    return package({'word/document.xml': '<w:document xmlns:w="' + W + '"><w:body>' + body + '</w:body></w:document>',
        '_rels/.rels': '<Relationships xmlns="' + REL + '"><Relationship Id="main" Type="' + R + '/officeDocument" Target="word/document.xml"/></Relationships>',
        '[Content_Types].xml': '<Types xmlns="' + CT + '"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/></Types>'})


def exact_result_material(key, result_bytes=16*MIB):
    # Calibrate serialized overhead only. The complete source text and one-cell
    # structure remain independent truth, later checked against every real
    # worker result. No product budget, return value, parser or clock is patched.
    from smm_local.document_formats.word import parse
    from smm_local.document_results import encode
    profile = {'rendering': 'smm-document-text-v1', 'format': 'docx', 'config_revision': 0,
        'components': {name: version(name) for name in ('defusedxml', 'psutil')}}
    prefix = key + 'START ';suffix = ' ' + key + 'END'
    def material(size, excluded):
        text = prefix + ' ' * (size-len(prefix)-len(suffix)) + suffix
        return single_cell(text, excluded), text
    for excluded in (False, True):
        raw, _ = material(MIB, excluded);result = encode(parse(raw, sha(raw), profile))
        remainder = result_bytes-len(result)
        if remainder % 2: continue
        raw, text = material(MIB+remainder//2, excluded)
        canonical = encode(parse(raw, sha(raw), profile))
        assert len(canonical) == result_bytes and len(text.encode()) < 8*MIB and len(raw) < 20*MIB
        return raw, text, canonical
    raise AssertionError('source fixture cannot fit the requested result bytes without changing the budget')


@pytest.mark.parametrize('key', ['RESULTALPHA', 'RESULTBETA'])
def test_source_complete_results_accept_128mib_then_reject_the_entire_144mib_source(tmp_path, key):
    if shutil.disk_usage(tmp_path).free < 700*MIB: pytest.skip('needs700MiB task-only disk headroom')
    raw, truth, expected = exact_result_material(key)
    keep('source-result-budget/source.docx', raw)
    keep('source-result-budget/exact16MiB-canonical.json.gz', gzip.compress(expected, mtime=0))
    keep('source-result-budget/text-truth.txt.gz', gzip.compress(truth.encode(), mtime=0))
    f = Fixture(tmp_path);project = f.project(key);control_project = f.project(key + 'control')
    control_raw, _ = docx_fixture(key + 'CONTROL')
    control_source = f.add(f.file('control/control.docx', raw=control_raw), projects=[control_project]);f.refresh(control_source)
    control, = f.files(control_source);control_saved = read_complete(f, control, control_raw)
    paths = [f.file('source/item' + str(index) + '.docx', raw=raw) for index in range(8)]
    before_files = {str(p): fingerprint(p) for p in paths}
    source = f.add(f.root / 'docs/source', projects=[project]);f.refresh(source)
    state = f.source(source);rows = f.files(source)
    assert state['status'] == 'ready' and state['counts']['candidates'] == len(rows) == 8
    assert state['counts']['processed_result_bytes'] == 128*MIB
    assert state['counts']['new_raw_bytes'] == 8*len(raw) < 128*MIB
    assert len({r['id'] for r in rows}) == 8 and {r['path'] for r in rows} == set(before_files)
    hits = f.search(key + 'START', scope='project', project_id=project, local=True, limit=50)['results']
    assert len(hits) == 8 and {h['id'] for h in hits} == {r['id'] for r in rows}
    for row in rows:
        assert row['version'] == row['processing_version'] == 1 and row['latest_attempt']['status'] == 'ready'
        digest = row['published_snapshot']['result_sha256']
        actual = (f.db.db_path.parent / '.document-snapshots/results' / digest).read_bytes()
        assert len(actual) == 16*MIB and actual == expected and sha(actual) == digest
        value = json.loads(actual)
        assert value['text'] == truth and value['text_length'] == len(truth)
        table, = value['tables'];cell, = table['cells']
        assert (table['rows'], table['columns']) == (1, 1)
        assert (cell['row'], cell['column'], cell['row_span'], cell['column_span']) == (1, 1, 1, 1)
        assert cell['text'] == truth and cell['location'] == {'part': 'word/document.xml',
            'path': 'body/table[1]/row[1]/cell[1]'}
        assert value['locations'] == [{'part': 'word/document.xml',
            'path': 'body/table[1]/row[1]/cell[1]/paragraph[1]', 'start': 0, 'end': len(truth)}]
        for start, end in ((0, 64), (len(truth)-64, len(truth))):
            read = f.read(row['original_reference'], start=start, end=end)
            assert read['id'] == row['id'] and read['text'] == truth[start:end]
            assert read['sha256'] == sha(raw) and read['result_sha256'] == sha(expected)
        # A single huge cell cannot be truncated to satisfy the separate read
        # window quota. Complete canonical bytes above prove no source prefix.
        denied = f.client.post('/api/documents/read', json={'reference': row['original_reference'],
            'view': 'table', 'table_id': table['table_id'], 'row_start': 1, 'row_end': 2, 'column_start': 1, 'column_end': 2})
        assert denied.status_code == 400 and '16000' in denied.text
        observe('source-result-window-budget', {'id': row['id'], 'status': denied.status_code, 'response': denied.json()})
        info = f.read(row['original_reference'], view='original-info')
        assert info['available'] and info['bytes'] == len(raw) and info['sha256'] == sha(raw)
        downloaded = f.client.post('/api/documents/original', json={'reference': row['original_reference']})
        assert downloaded.status_code == 200 and downloaded.content == raw
        keep('source-result-budget/downloads/' + row['id'] + '.docx', downloaded.content)
        row['table_id'] = table['table_id']
    observe('source-result-exact128MiB', {'source': state, 'files': rows, 'physical_result_unique_digests': sorted({r['published_snapshot']['result_sha256'] for r in rows}),
        'actual_each_result_bytes': 16*MIB, 'counts_each_complete_logical_bundle': True})
    ninth = f.file('source/item8.docx', raw=raw)
    f.refresh(source);failed = f.source(source)
    assert failed['status'] == 'failed' and '128MiB' in failed['error']
    assert failed['counts']['candidates'] == 9 and failed['counts']['processed_result_bytes'] == 144*MIB
    assert failed['counts']['new_raw_bytes'] == 9*len(raw) < 128*MIB
    assert f.search(key + 'START', scope='project', project_id=project, local=True, limit=50)['results'] == []
    for row in rows:
        for fields in ({'view': 'text'}, {'view': 'original-info'}, {'view': 'table', 'table_id': row['table_id']}):
            denied = f.client.post('/api/documents/read', json={'reference': row['original_reference'], **fields})
            assert denied.status_code == 400 and '采集版本已失效' in denied.text and '16000' not in denied.text
            observe('result-budget-old-ref', {'id': row['id'], 'fields': fields, 'status': denied.status_code, 'response': denied.json()})
        denied = f.client.post('/api/documents/original', json={'reference': row['original_reference']})
        assert denied.status_code == 400;observe('result-budget-old-raw', {'id': row['id'], 'status': denied.status_code, 'response': denied.json()})
    with f.db.connect() as db:
        new = dict(db.execute('SELECT d.id,d.version,d.text,s.published_capture,s.processing_version FROM documents d '
            'JOIN document_snapshot_state s ON s.document_pk=d.pk WHERE d.path=?', (str(ninth),)).fetchone())
    assert new['published_capture'] is None and new['version'] == new['processing_version'] == 0 and new['text'] is None
    assert all(r['id'] != new['id'] or not r.get('original_available') for r in f.files(source))
    assert read_complete(f, control, control_raw) == control_saved
    assert {str(p): fingerprint(p) for p in paths} == before_files
    observe('source-result-complete', {'key': key, 'source': failed, 'files': f.files(source), 'ninth_unpublished': new, 'control': control})


@pytest.mark.parametrize('key', ['TIGHTALPHA', 'TIGHTBETA'])
def test_source_result_128mib_plus_one_rejects_whole_refresh_without_publishing_new_tail(tmp_path, key):
    if shutil.disk_usage(tmp_path).free < 700*MIB: pytest.skip('needs700MiB task-only disk headroom')
    head = exact_result_material(key+'HEAD', 15*MIB)
    tail = exact_result_material(key+'TAIL', 8*MIB)
    next_tail = exact_result_material(key+'TAILNEXT', 8*MIB+1)
    assert 8*len(head[2])+len(tail[2]) == 128*MIB
    assert 8*len(head[2])+len(next_tail[2]) == 128*MIB+1
    for name, material in [('head', head), ('tail', tail), ('tail-plus-one', next_tail)]:
        keep('source-result-tight/'+name+'.docx', material[0])
        keep('source-result-tight/'+name+'-canonical.json.gz', gzip.compress(material[2], mtime=0))
        keep('source-result-tight/'+name+'-text-truth.txt.gz', gzip.compress(material[1].encode(), mtime=0))
    f = Fixture(tmp_path);p = f.project(key);q = f.project(key+'control')
    control_raw, _ = docx_fixture(key+'CONTROL')
    cs = f.add(f.file('control/control.docx', raw=control_raw), projects=[q]);f.refresh(cs)
    control, = f.files(cs);control_saved = read_complete(f, control, control_raw)
    paths = [f.file('source/item'+str(i)+'.docx', raw=head[0] if i<8 else tail[0]) for i in range(9)]
    source = f.add(f.root/'docs/source', projects=[p]);f.refresh(source)
    exact = f.source(source);rows = f.files(source)
    assert exact['status']=='ready' and exact['counts']['candidates']==len(rows)==9
    assert exact['counts']['processed_result_bytes']==128*MIB
    assert len({r['id'] for r in rows})==9 and {r['path'] for r in rows}==set(map(str,paths))
    for row in rows:
        raw, text, expected = tail if row['path']==str(paths[-1]) else head
        assert row['version']==row['processing_version']==1 and row['latest_attempt']['status']=='ready'
        actual=(f.db.db_path.parent/'.document-snapshots/results'/row['published_snapshot']['result_sha256']).read_bytes()
        assert actual==expected and sha(actual)==row['published_snapshot']['result_sha256']
        result=json.loads(actual);table,=result['tables'];cell,=table['cells']
        assert result['text']==cell['text']==text and (table['rows'],table['columns'])==(1,1)
        assert (cell['row'],cell['column'],cell['row_span'],cell['column_span'])==(1,1,1,1)
        assert cell['location']=={'part':'word/document.xml','path':'body/table[1]/row[1]/cell[1]'}
        assert result['locations']==[{'part':'word/document.xml','path':'body/table[1]/row[1]/cell[1]/paragraph[1]','start':0,'end':len(text)}]
        for start,end in ((0,64),(len(text)-64,len(text))):
            value=f.read(row['original_reference'],start=start,end=end)
            assert value['id']==row['id'] and value['text']==text[start:end]
            assert value['sha256']==sha(raw) and value['result_sha256']==sha(expected)
        info=f.read(row['original_reference'],view='original-info')
        assert info['available'] and info['bytes']==len(raw) and info['sha256']==sha(raw)
        download=f.client.post('/api/documents/original',json={'reference':row['original_reference']})
        assert download.status_code==200 and download.content==raw
        keep('source-result-tight/downloads/'+row['id']+'.docx',download.content)
        row['table_id']=table['table_id']
    head_hits=f.search(key+'HEADSTART',scope='project',project_id=p,local=True,limit=50)['results']
    tail_hits=f.search(key+'TAILSTART',scope='project',project_id=p,local=True,limit=50)['results']
    assert {h['id'] for h in head_hits}=={r['id'] for r in rows if r['path']!=str(paths[-1])} and len(head_hits)==8
    original_tail,=[r for r in rows if r['path']==str(paths[-1])]
    assert len(tail_hits)==1 and tail_hits[0]['id']==original_tail['id']
    paths[-1].write_bytes(next_tail[0]);f.refresh(source);failed=f.source(source)
    assert failed['status']=='failed' and '128MiB' in failed['error']
    assert failed['counts']['candidates']==9 and failed['counts']['processed_result_bytes']==128*MIB+1
    assert failed['counts']['new_raw_bytes']==8*len(head[0])+len(next_tail[0])<128*MIB
    with f.db.connect() as db:
        state=dict(db.execute('SELECT d.version,d.text,d.sha256,s.current_capture,s.published_capture,s.result_sha256,s.processing_version '
            'FROM documents d JOIN document_snapshot_state s ON s.document_pk=d.pk WHERE d.id=?',(original_tail['id'],)).fetchone())
        produced=dict(db.execute('SELECT a.id AS attempt_id,a.capture_id,a.state,a.result_sha256,c.raw_sha256,c.raw_bytes '
            'FROM document_snapshot_state s JOIN document_processing_attempts a ON a.id=s.latest_attempt '
            'JOIN document_captures c ON c.id=a.capture_id JOIN documents d ON d.pk=s.document_pk WHERE d.id=?',
            (original_tail['id'],)).fetchone())
    assert produced['capture_id']==state['current_capture'] and produced['capture_id']!=state['published_capture']
    assert produced['raw_sha256']==sha(next_tail[0]) and produced['raw_bytes']==len(next_tail[0])
    actual_tail=(f.db.db_path.parent/'.document-snapshots/results'/produced['result_sha256']).read_bytes()
    assert actual_tail==next_tail[2] and len(actual_tail)==8*MIB+1 and sha(actual_tail)==produced['result_sha256']
    actual_tail_result=json.loads(actual_tail);actual_tail_table,=actual_tail_result['tables'];actual_tail_cell,=actual_tail_table['cells']
    assert actual_tail_result['text']==actual_tail_cell['text']==next_tail[1]
    assert (actual_tail_table['rows'],actual_tail_table['columns'],actual_tail_cell['row'],actual_tail_cell['column'],actual_tail_cell['row_span'],actual_tail_cell['column_span'])==(1,1,1,1,1,1)
    assert actual_tail_cell['location']=={'part':'word/document.xml','path':'body/table[1]/row[1]/cell[1]'}
    assert actual_tail_result['locations']==[{'part':'word/document.xml','path':'body/table[1]/row[1]/cell[1]/paragraph[1]','start':0,'end':len(next_tail[1])}]
    keep('source-result-tight/actual-unpublished-tail-canonical.json.gz',gzip.compress(actual_tail,mtime=0))
    assert state['version']==state['processing_version']==1 and state['text'] is None
    assert state['current_capture']!=state['published_capture']==original_tail['published_snapshot']['capture_id']
    assert state['sha256']==sha(tail[0]) and state['result_sha256']==sha(tail[2])
    for query in (key+'HEADSTART',key+'TAILSTART',key+'TAILNEXTSTART'):
        assert f.search(query,scope='project',project_id=p,local=True,limit=50)['results']==[]
    for row in rows:
        for fields in ({'view':'text'},{'view':'original-info'},{'view':'table','table_id':row['table_id']}):
            response=f.client.post('/api/documents/read',json={'reference':row['original_reference'],**fields})
            assert response.status_code==400 and '采集版本已失效' in response.text and '16000' not in response.text
            observe('source-result-tight-old-ref',{'id':row['id'],'fields':fields,'status':response.status_code,'response':response.json()})
        response=f.client.post('/api/documents/original',json={'reference':row['original_reference']})
        assert response.status_code==400
        observe('source-result-tight-old-original',{'id':row['id'],'status':response.status_code,'response':response.json()})
    assert read_complete(f,control,control_raw)==control_saved
    observe('source-result-tight-complete',{'key':key,'exact':exact,'failed':failed,'old_tail':original_tail,
        'unpublished_new_tail_state':state,'actual_new_tail_attempt':produced,'all_ids':[r['id'] for r in rows],
        'actual_canonical_sizes':{'head':len(head[2]),'tail':len(tail[2]),'next_tail':len(next_tail[2])},'control':control})
