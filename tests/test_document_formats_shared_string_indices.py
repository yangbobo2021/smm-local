"""B2: shared-string references are zero-based, never Python negative indices."""
from io import BytesIO
from zipfile import ZipFile, ZIP_DEFLATED
from xml.etree import ElementTree as ET
import hashlib

import pytest

from document_formats_xlsx_fixture import S
from document_helpers import observe
from test_document_formats_missing_typed_formula_cache import typed_missing_input
from test_document_formats_management import Creator
from test_document_formats_retry import keep
from test_hub_documents_contracts import w


def shared_index_input(key, value, formula):
    raw, _ = typed_missing_input(key, 'n')
    with ZipFile(BytesIO(raw)) as z:
        parts = {name: z.read(name) for name in z.namelist()}
    # Independent two-value truth; no parser result supplies an expectation.
    values = [key + 'FirstValue', key + 'LastValue']
    shared = ET.Element('{' + S + '}sst', {'count': '2', 'uniqueCount': '2'})
    for text in values:
        ET.SubElement(ET.SubElement(shared, '{' + S + '}si'), '{' + S + '}t').text = text
    parts['xl/sharedStrings.xml'] = ET.tostring(shared, encoding='utf-8')
    # Keep all unrelated shared references valid against this smaller table.
    for name in list(parts):
        if name.startswith('xl/worksheets/') and name.endswith('.xml'):
            sheet = ET.fromstring(parts[name])
            for existing in sheet.iter('{' + S + '}c'):
                if existing.get('t') == 's':
                    existing.find('{' + S + '}v').text = '0'
            parts[name] = ET.tostring(sheet, encoding='utf-8')
    root = ET.fromstring(parts['xl/worksheets/sheet1.xml'])
    cell = root.find('.//{' + S + '}c[@r="E2"]')
    cell.set('t', 's')
    for child in list(cell):
        cell.remove(child)
    if formula:
        ET.SubElement(cell, '{' + S + '}f').text = '"not evaluated"'
    ET.SubElement(cell, '{' + S + '}v').text = value
    parts['xl/worksheets/sheet1.xml'] = ET.tostring(root, encoding='utf-8')
    output = BytesIO()
    with ZipFile(output, 'w', ZIP_DEFLATED) as z:
        for name, data in parts.items():
            z.writestr(name, data)
    return output.getvalue(), values


@pytest.mark.parametrize('owner', ['local', 'hub'])
@pytest.mark.parametrize('formula', [False, True])
@pytest.mark.parametrize('value', ['-1', '-2', '2', '1.0', '0', '1'])
def test_shared_string_reference_rejects_invalid_indices_and_preserves_valid_values(w, owner, formula, value):
    # TC-008-xlsx: ordinary values and cached formulas through both creators.
    creator = Creator(w, owner)
    project = creator.projects[int(formula)]
    key = owner + ('formula' if formula else 'cell') + value.replace('-', 'minus').replace('.', 'dot')
    raw, values = shared_index_input(key, value, formula)
    valid = value in {'0', '1'}
    item = {'name': key + '.xlsx', 'format': 'xlsx', 'project': project,
            'raw': raw, 'status': 'ready' if valid else 'failed', 'truth': {}}
    keep('shared-index-inputs/' + item['name'], raw)
    _, receipt, entry = creator.upload(item, raw)
    observe('shared-index-publication', {'owner': owner, 'formula': formula, 'value': value,
            'entry': entry, 'receipt': receipt, 'sha256': hashlib.sha256(raw).hexdigest()})
    assert entry['latest_attempt']['status'] == item['status'], entry
    query = values[int(value)] if valid else values[-1]
    hits = creator.request('POST', '/documents/search', {**creator.context, 'query': query,
        'scope': 'project', 'project_id': project['id'], 'limit': 50,
        **({'local': True} if owner == 'local' else {})}).json()['results']
    if not valid:
        assert entry['latest_attempt']['error']
        assert entry['version'] == entry['processing_version'] == 0
        assert entry['published_snapshot'] is None
        assert entry['retry_target']['sha256'] == hashlib.sha256(raw).hexdigest()
        assert hits == []
        return
    assert len(hits) == 1 and hits[0]['id'] == entry['id']
    hit = hits[0]
    body = {**creator.context, 'reference': hit['reference']}
    full = creator.request('POST', '/documents/read', {**body, 'start': 0, 'end': hit['text_length']}).json()
    table = next(t for t in full['tables'] if t['location']['sheet'] == 'Main')
    view = creator.request('POST', '/documents/read', {**body, 'view': 'table',
        'table_id': table['table_id'], 'row_start': 2, 'row_end': 3,
        'column_start': 5, 'column_end': 6}).json()
    assert len(view['cells']) == 1
    cell = view['cells'][0]
    assert cell['location']['coordinate'] == 'E2' and cell['location']['sheet'] == 'Main'
    assert (cell['row'], cell['column']) == (2, 5)
    expected = '="not evaluated" [cached: ' + query + ']' if formula else query
    assert cell['text'] == expected and expected in full['text']
    if formula:
        assert cell['formula'] == '"not evaluated"'
        assert cell['cache'] == {'status': 'present', 'value': value, 'type': 'string', 'freshness': 'unknown'}
    else:
        assert cell['type'] == 'string'
    for response in [hit, full, view]:
        assert response['id'] == entry['id'] and response['origin'] == hit['origin']
        assert response['sha256'] == hashlib.sha256(raw).hexdigest()
        assert response['version'] == response['processing_version'] == 1
    assert creator.request('POST', '/documents/original', body).content == raw
    observe('shared-index-read', {'owner': owner, 'formula': formula, 'value': value,
            'read': full, 'table': view})
