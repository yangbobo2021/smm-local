"""B2/A3: formula copy shifts references, not sheet or table-header names."""
import hashlib

import pytest

from document_formats_shared_formula_fixture import FORMULAS, shared_formula_input
from document_helpers import observe
from test_document_formats_management import Creator
from test_document_formats_retry import keep
from test_hub_documents_contracts import w


@pytest.mark.parametrize('owner', ['local', 'hub'])
@pytest.mark.parametrize('label,formula,followers', FORMULAS, ids=[x[0] for x in FORMULAS])
def test_shared_formulas_preserve_tokens_and_translate_all_reference_forms(w, owner, label, formula, followers):
    creator = Creator(w, owner)
    project = creator.projects[0]
    key = owner + label + 'FormulaAnchor'
    raw, truth = shared_formula_input(key, formula, followers)
    item = {'name': key + '.xlsx', 'format': 'xlsx', 'project': project, 'raw': raw,
            'status': 'ready', 'truth': {}}
    keep('shared-formula-inputs/' + item['name'], raw)
    observe('shared-formula-independent-truth', {'owner': owner, 'label': label,
            'expected': truth, 'sha256': hashlib.sha256(raw).hexdigest()})
    _, receipt, entry = creator.upload(item, raw)
    assert entry['latest_attempt']['status'] == 'ready', entry
    assert entry['version'] == entry['processing_version'] == 1
    hits = creator.request('POST', '/documents/search', {**creator.context, 'query': key + 'Title',
        'scope': 'project', 'project_id': project['id'], 'limit': 50,
        **({'local': True} if owner == 'local' else {})}).json()['results']
    assert len(hits) == 1 and hits[0]['id'] == entry['id']
    hit = hits[0]
    body = {**creator.context, 'reference': hit['reference']}
    full = creator.request('POST', '/documents/read', {**body, 'start': 0, 'end': hit['text_length']}).json()
    table = next(t for t in full['tables'] if t['location']['sheet'] == 'Main')
    view = creator.request('POST', '/documents/read', {**body, 'view': 'table',
        'table_id': table['table_id'], 'row_start': 1, 'row_end': 3,
        'column_start': 2, 'column_end': 4}).json()
    actual = {cell['location']['coordinate']: cell for cell in view['cells']}
    assert len(view['cells']) == len(actual) == 4 and set(actual) == set(truth)
    # The raw original, full text, table metadata and all four stored caches are
    # checked independently; first-correct/other-wrong followers cannot pass.
    assert creator.request('POST', '/documents/original', body).content == raw
    observe('shared-formula-complete-read', {'owner': owner, 'label': label,
            'receipt': receipt, 'read': full, 'view': view})
    for response in (hit, full, view):
        assert response['id'] == entry['id'] and response['origin'] == hit['origin']
        assert response['sha256'] == hashlib.sha256(raw).hexdigest()
        assert response['version'] == response['processing_version'] == 1
    for ordinal, (coordinate, expected) in enumerate(truth.items(), 101):
        cell = actual[coordinate]
        assert cell['location']['sheet'] == 'Main'
        assert cell['formula'] == expected, (owner, label, coordinate, cell)
        assert cell['cache'] == {'status': 'present', 'value': str(ordinal), 'type': 'number', 'freshness': 'unknown'}
        text = '=' + expected + ' [cached: ' + str(ordinal) + ']'
        assert cell['text'] == text and text in full['text']
        if coordinate != 'B1':
            assert cell['formula_source'] == {'coordinate': 'B1', 'text': formula}
