"""Complex native layouts disclose unsupported table scope, without fake grids."""
from io import BytesIO
import hashlib
import json

import pdfplumber
import pypdfium2
import pytest

from document_helpers import Fixture, fingerprint, observe
from document_formats_complex_pdf_fixture import complex_pdf
from test_document_formats_pdf_native import prepare_audit, assert_bbox
from test_document_formats_retry import keep


@pytest.mark.parametrize('key', ['LA', 'LB'])
def test_complex_pdf_retains_text_and_discloses_the_table_detection_boundary(tmp_path, monkeypatch, key):
    log = prepare_audit(tmp_path, monkeypatch)
    f = Fixture(tmp_path / 'archive');project = f.project(key);items = []
    for kind in ('borderless', 'cross-merged', 'prose'):
        raw, truth = complex_pdf(key + kind.replace('-', ''), kind)
        path = f.file(kind + '.pdf', raw=raw);before = fingerprint(path)
        keep('complex-pdf/' + key + '/inputs/' + kind + '.pdf', raw)
        keep('complex-pdf/' + key + '/truth/' + kind + '.json', json.dumps(truth).encode())
        # Independent renderer and actual untouched geometric detector outputs.
        with pypdfium2.PdfDocument(raw) as independent:
            assert len(independent) == len(truth['pages'])
            for number in range(len(independent)):
                page = independent[number];bitmap = page.render(scale=1)
                image = bitmap.to_pil();out = BytesIO();image.save(out, format='PNG')
                keep('complex-pdf/' + key + '/render/' + kind + '-' + str(number+1) + '.png', out.getvalue())
                bitmap.close();page.close()
        detector = []
        with pdfplumber.open(BytesIO(raw)) as source:
            for number, page in enumerate(source.pages, 1):
                assert all(a['text'] in page.extract_text() for a in truth['pages'][number-1]['anchors'])
                detector.append({'page': number, 'lines': page.lines,
                    'tables': [{'bbox': t.bbox, 'cells': [r.cells for r in t.rows], 'text': t.extract()} for t in page.find_tables()]})
        if kind == 'borderless': assert detector[0]['lines'] == [] and detector[0]['tables'] == []
        if kind == 'cross-merged':
            assert len(detector[0]['tables']) == 1 and len(detector[1]['tables']) == 2
            assert all(any(cell is None for row in page['tables'][0]['cells'] for cell in row) for page in detector)
        observe('complex-pdf-independent-detector-' + kind, detector)
        source = f.add(path, projects=[project]);f.refresh(source);entry, = f.files(source)
        assert entry['latest_attempt']['status'] == ('partial' if kind == 'cross-merged' else 'ready')
        hit, = f.search(truth['anchors'][0]['text'], scope='project', project_id=project, local=True)['results']
        value = f.read(hit, start=0, end=entry['text_length'])
        raw_result = (f.db.db_path.parent / '.document-snapshots/results' / hit['result_sha256']).read_bytes()
        keep('complex-pdf/' + key + '/results/' + kind + '.json', raw_result)
        assert hashlib.sha256(raw_result).hexdigest() == hit['result_sha256']
        assert json.loads(raw_result)['coverage'] == value['coverage']
        for anchor in truth['anchors']:
            assert value['text'].count(anchor['text']) == 1
            at = value['text'].index(anchor['text'])
            locations = [loc for loc in value['locations'] if loc['start'] <= at and at + len(anchor['text']) <= loc['end']]
            assert len(locations) == 1 and locations[0]['page'] == anchor['page'] and locations[0]['method'] == 'native'
            assert locations[0]['page_width'] == 360 and locations[0]['page_height'] == 720
            cells = [cell for table in truth['tables'] if table['page'] == anchor['page']
                     for cell in table['cells'] if cell['text'] == anchor['text']]
            if cells:
                assert len(cells) == 1;expected_box = cells[0]['bbox']
            else:
                line = [a['bbox'] for a in truth['anchors'] if a['page'] == anchor['page'] and a['y'] == anchor['y']]
                expected_box = [min(b[0] for b in line), min(b[1] for b in line), max(b[2] for b in line), max(b[3] for b in line)]
            assert_bbox(locations[0]['bbox'], expected_box)
        positions = [value['text'].index(a['text']) for a in truth['anchors']]
        assert positions == sorted(positions)
        assert len(value['tables']) == len(truth['tables'])
        for table, expected in zip(value['tables'], truth['tables'], strict=True):
            assert (table['rows'], table['columns'], table['location']['page']) == (2, 2, expected['page'])
            assert_bbox(table['location']['bbox'], expected['bbox'])
            view = f.read(hit, view='table', table_id=table['table_id'], row_start=1, row_end=3, column_start=1, column_end=3)
            assert len(view['cells']) == 4
            for actual, expected_cell in zip(view['cells'], expected['cells'], strict=True):
                assert all(actual[k] == expected_cell[k] for k in ('row', 'column', 'text'))
                assert actual['row_span'] == actual['column_span'] == 1
                assert_bbox(actual['location']['bbox'], expected_cell['bbox'])
        unsupported = [unit for unit in value['coverage']['units'] if unit.get('kind') == 'table' and unit['status'] == 'unsupported']
        if kind == 'cross-merged':
            assert {u['page'] for u in unsupported} == {1, 2} and len(unsupported) == 2
            assert all('完整单页矩形网格' in u['reason'] and len(u['bbox']) == 4 for u in unsupported)
            for unit in unsupported:
                expected, = [u for u in truth['unsupported'] if u['page'] == unit['page']]
                assert_bbox(unit['bbox'], expected['bbox'])
        else: assert unsupported == []
        info = f.read(hit, view='original-info');assert info['available'] and info['bytes'] == len(raw)
        original = f.client.post('/api/documents/original', json={'reference': hit['reference']})
        assert original.status_code == 200 and original.content == raw;keep('complex-pdf/' + key + '/downloads/' + kind + '.pdf', original.content)
        assert fingerprint(path) == before
        items.append({'kind': kind, 'hit': hit, 'read': value, 'info': info})
        # An empty detected-table set is not evidence that all possible table
        # layouts were found. This is capability disclosure, not a made-up bbox.
        table_scope = value['coverage']['table_structure']
        assert table_scope['supported_scope'] == 'single_page_horizontal_complete_rectangular_grid_without_merges'
        assert table_scope['outside_scope_status'] == 'unsupported'
        assert table_scope['detection'] == 'geometric_candidates_only_not_exhaustive'
        assert set(table_scope['unsupported_structures']) == {'borderless', 'nested', 'cross_page', 'merged', 'diagonal', 'handwritten', 'unreliable_segmentation'}
    assert not log.exists() or not log.read_bytes()
    observe('complex-pdf-layouts-complete', {'key': key, 'items': items})
