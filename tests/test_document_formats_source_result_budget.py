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


def exact_result_material(key):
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
        remainder = 16*MIB-len(result)
        if remainder % 2: continue
        raw, text = material(MIB+remainder//2, excluded)
        canonical = encode(parse(raw, sha(raw), profile))
        assert len(canonical) == 16*MIB and len(text.encode()) < 8*MIB and len(raw) < 20*MIB
        return raw, text, canonical
    raise AssertionError('source fixture cannot fit literal16MiB result without changing the budget')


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
