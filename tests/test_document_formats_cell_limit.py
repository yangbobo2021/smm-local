"""Literal100k file-wide cells, with the independent serialized-result ceiling."""
from copy import deepcopy
from io import BytesIO
import gzip
import hashlib
import json
import os
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile, ZIP_DEFLATED

from document_helpers import Fixture, ROOT, observe
from document_formats_table_fixture import workbook, S
from test_document_formats_retry import keep


def sha(raw): return hashlib.sha256(raw).hexdigest()


def material(key, count):
    # Two genuine worksheets: the limit is per file, not per worksheet.
    sheets = []
    for number, size in ((1, min(count, 50000)), (2, max(0, count - 50000))):
        if not size: continue
        cells = [{'row': i // 5 + 1, 'column': i % 5 + 1, 'text': key + 'S' + str(number) + 'V' + str(i)} for i in range(size)]
        sheets.append({'name': 'S' + str(number), 'cells': cells})
    raw, _ = workbook(sheets)
    with ZipFile(BytesIO(raw)) as z: files = {name: z.read(name) for name in z.namelist()}
    expected = []
    for index, sheet in enumerate(sheets, 1):
        name = 'xl/worksheets/sheet' + str(index) + '.xml';tree = ET.fromstring(files[name])
        for i, cell in enumerate(tree.iter('{' + S + '}c')):
            coord = cell.attrib['r'];text = sheet['cells'][i]['text']
            if i % 997 == 0:
                cell.attrib.pop('t', None)
                for child in list(cell): cell.remove(child)
                formula = str(index) + '+' + str(i + 1)
                ET.SubElement(cell, '{' + S + '}f').text = formula
                text = '=' + formula + ' [cache: missing]'
            expected.append((index, coord, text))
        files[name] = ET.tostring(tree, encoding='utf-8')
    output = BytesIO()
    with ZipFile(output, 'w', ZIP_DEFLATED) as z:
        for name, body in files.items(): z.writestr(name, body)
    raw = output.getvalue()
    with ZipFile(BytesIO(raw)) as z:
        actual = sum(len(list(ET.fromstring(z.read(name)).iter('{' + S + '}c'))) for name in z.namelist() if name.startswith('xl/worksheets/'))
        assert actual == count and sum(i.file_size for i in z.infolist()) < 100 * 1024**2
    assert len(raw) <= 20 * 1024**2
    return raw, expected


def test_literal_file_wide_cell_limit_does_not_bypass_result_limit(tmp_path, monkeypatch):
    f = Fixture(tmp_path);project = f.project('literal cells');control = tmp_path / 'cell-observer';control.mkdir()
    targets = {};positives = {}
    for key in ('ALPHACELLS', 'BETACELLS'):
        for count in (100000, 100001):
            raw, expected = material(key + str(count), count)
            path = f.file(key + str(count) + '.xlsx', raw=raw)
            targets[sha(raw)] = {'path': path, 'raw': raw, 'expected': expected, 'count': count}
            keep('cell-limit/inputs/' + path.name, raw)
            keep('cell-limit/truth/' + sha(raw) + '.json.gz', gzip.compress(json.dumps(expected).encode(), mtime=0))
        raw, expected = material(key + 'SMALL', 10);path = f.file(key + 'small.xlsx', raw=raw)
        positives[path.name] = {'raw': raw, 'expected': expected, 'path': path}
        keep('cell-limit/inputs/' + path.name, raw)
    (control / 'targets.json').write_text(json.dumps({key: item['count'] for key, item in targets.items()}), encoding='utf-8')
    hooks = tmp_path / 'hooks';hooks.mkdir()
    (hooks / 'sitecustomize.py').write_text('from document_formats_cell_limit_observer import install\ninstall()\n')
    monkeypatch.setenv('SMM_008_CELL_LIMIT_CONTROL', str(control))
    monkeypatch.setenv('PYTHONPATH', os.pathsep.join([str(hooks), str(ROOT / 'tests'), str(ROOT / 'src')]))
    source = f.add(f.root / 'docs', projects=[project]);f.refresh(source)
    rows = {Path(r['path']).name: r for r in f.files(source)}
    assert set(rows) == {i['path'].name for i in targets.values()} | set(positives)
    for digest, item in targets.items():
        row = rows[item['path'].name]
        assert row['latest_attempt']['status'] == 'failed' and row['published_snapshot'] is None
        assert row['version'] == row['processing_version'] == 0 and row['retry_target']
        token = row['latest_attempt']['attempt_id']
        if item['count'] == 100000:
            candidate = json.loads(gzip.decompress((control / (digest + '.candidate.json.gz')).read_bytes()))
            receipt = json.loads((control / (digest + '.candidate-observed.json')).read_bytes())
            assert receipt['cells'] == 100000 and receipt['candidate_bytes'] > 16 * 1024**2
            assert receipt['candidate_sha256'] == sha(__import__('smm_local.document_results', fromlist=['encode']).encode(candidate))
            actual = [(t['location']['sheet_index'], cell['location']['coordinate'], cell['text']) for t in candidate['tables'] for cell in t['cells']]
            assert actual == item['expected']
            assert '16MiB' in row['latest_attempt']['error']
            assert not (control / (digest + '.structural-rejection.json')).exists()
        else:
            receipt = json.loads((control / (digest + '.structural-rejection.json')).read_bytes())
            assert receipt['total'] == receipt['current_sheet_entries'] + receipt['prior_sheet_entries'] == 100001
            assert receipt['prior_sheet_entries'] == 50000 and receipt['current_sheet_entries'] == 50001
            assert '100000' in row['latest_attempt']['error']
            assert not (control / (digest + '.candidate-observed.json')).exists()
        assert receipt['identity']['token'] == token and '--task-token' in receipt['identity']['argv']
        assert receipt['raw_sha256'] == digest
        assert f.search(item['path'].stem, scope='project', project_id=project, local=True)['results'] == []
        assert item['path'].read_bytes() == item['raw']
        observe('literal-cell-limit', {'input_count': item['count'], 'row': row, 'observer': receipt})
    for name, item in positives.items():
        row = rows[name];assert row['latest_attempt']['status'] == 'ready'
        hit, = f.search(item['expected'][1][2], scope='project', project_id=project, local=True, limit=50)['results']
        value = f.read(hit, start=0, end=hit['text_length'])
        assert value['text'] == '\n'.join(x[2] for x in item['expected'])
        table, = value['tables']
        full = f.read(hit, view='table', table_id=table['table_id'], row_start=1, row_end=table['rows']+1, column_start=1, column_end=table['columns']+1)
        assert [(c['location']['sheet_index'], c['location']['coordinate'], c['text']) for c in full['cells']] == item['expected']
        r = f.client.post('/api/documents/original', json={'reference': hit['reference']})
        assert r.status_code == 200 and r.content == item['raw']
    for path in control.iterdir(): keep('cell-limit/observations/' + path.name, path.read_bytes())
