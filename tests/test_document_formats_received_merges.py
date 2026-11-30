"""Reject text-bearing merge continuations without rejecting legal empty ones."""
from copy import deepcopy

import pytest

from document_formats_fixtures import docx_fixture
from document_formats_sync_observer import install as receiver_observer
from smm_local.document_formats.word import parse
from test_document_formats_received_headers import preserve_packet, stage_response
from test_document_formats_received_validation import Receiver, sha
from test_hub_documents_contracts import w


def test_nonempty_received_continuation_cannot_replace_either_publication(w, monkeypatch):
    receiver = Receiver(w)
    for original in [*receiver.items, *receiver.next]:
        preserve_packet(original)
    processing = receiver_observer(monkeypatch)
    for old, candidate in zip(receiver.items, receiver.next):
        result = deepcopy(candidate['result'])
        cell = result['tables'][0]['cells'][0]
        assert cell['text'] and cell['row'] == 1 and cell['column'] == 1
        cell['merged_into'] = {'row': 1, 'column': 2}
        del cell['row_span'], cell['column_span']
        item = receiver.packet(candidate['raw'], result, old['label'], previous=old)
        before = w.snapshot()
        response = stage_response(receiver, item)
        assert 400 <= response.status_code < 500, response.text
        receiver.unchanged(before)
    for candidate in receiver.next:
        response = stage_response(receiver, candidate)
        assert response.status_code == 200 and response.json()['staged'] is True
    w.publish(receiver.manifest(receiver.next, sequence=2))
    for candidate in receiver.next:
        receiver.read(candidate)
    assert processing == []


@pytest.mark.parametrize('empty', [None, ''], ids=['null-continuation', 'empty-continuation'])
def test_empty_received_continuations_may_omit_spans(w, monkeypatch, empty):
    receiver = Receiver(w)
    candidates = []
    for old in receiver.items:
        raw, truth = docx_fixture('LegalMerge' + old['label'])
        result = parse(raw, sha(raw), {'fixture': 'native-word-v1'})
        assert all(word in result['text'] for word in truth['words'])
        table = result['tables'][0]
        master = next(c for c in table['cells'] if (c['row'], c['column']) == (2, 1))
        assert master['column_span'] == 2
        table['cells'].append({'row': 2, 'column': 2, 'text': empty, 'type': 'empty',
            'merged_into': {'row': 2, 'column': 1}, 'location': {**master['location'], 'path': table['location']['path'] + '/row[2]/cell[2]'}})
        candidates.append(receiver.packet(raw, result, old['label'], previous=old))
    for original in [*receiver.items, *candidates]:
        preserve_packet(original)
    processing = receiver_observer(monkeypatch)
    for item in candidates:
        response = stage_response(receiver, item)
        assert response.status_code == 200 and response.json()['staged'] is True
    w.publish(receiver.manifest(candidates, sequence=2))
    for item in candidates:
        receiver.read(item)
        # The source master remains searchable with its real merge spans.
        needle = 'LegalMerge' + item['label'] + 'MergedWide'
        response = w.search_hub(needle, limit=50)
        own = [hit for hit in response['results'] if hit['origin']['document_id'] == item['meta']['document_id']]
        assert len(own) == 1
        context = own[0]['table_context']['matched_cells']
        assert [(c['row'], c['column'], c['row_span'], c['column_span']) for c in context] == [(2, 1, 1, 2)]
    assert processing == []
