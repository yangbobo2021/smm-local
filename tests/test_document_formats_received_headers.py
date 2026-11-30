"""Reject malformed known table metadata before replacing valid publications."""
from copy import deepcopy
import json

import pytest

from document_helpers import observe
from document_formats_fixtures import docx_fixture
from smm_local.document_formats.word import parse
from test_document_formats_received_validation import sha
from document_formats_sync_observer import install as receiver_observer
from test_document_formats_received_validation import Receiver
from test_hub_documents_contracts import w
from test_document_formats_retry import keep

INVALID_HEADERS = ['invalid-header-rows', 7, False, {}, None, [True], [1.0], [0], [2], ['1']]


def preserve_packet(item):
    base = 'received-headers/packets/' + item['submission']
    keep(base + '.docx', item['raw'])
    keep(base + '.result.json', item['results'])
    keep(base + '.declared.json', json.dumps({'label': item['label'], 'document': item['meta'],
        'header_rows': item['result']['tables'][0].get('header_rows'),
        'has_header_rows': 'header_rows' in item['result']['tables'][0]}, ensure_ascii=False).encode())


def stage_response(receiver, item):
    preserve_packet(item)
    started = receiver.begin(item)
    for kind in ('raw', 'results'):
        raw = item[kind]
        for start in range(0, len(raw), started['block_bytes']):
            receiver.part(started['transfer_id'], kind, start, raw[start:start + started['block_bytes']])
    body = {'transfer_id': started['transfer_id']}
    response = receiver.w.hub.post('/v1/documents/processed/commit', json=body)
    observe('received-header-commit', {'document': item['meta'], 'header_rows': item['result']['tables'][0].get('header_rows'),
        'request': body, 'status': response.status_code, 'response': response.json()})
    return response


@pytest.mark.parametrize('headers', INVALID_HEADERS,
    ids=['string', 'number', 'boolean', 'object', 'null', 'boolean-row', 'float-row', 'zero-row', 'past-end-row', 'string-row'])
def test_invalid_received_header_rows_preserve_both_published_documents(w, monkeypatch, headers):
    receiver = Receiver(w)
    for original in [*receiver.items, *receiver.next]:
        preserve_packet(original)
    processing = receiver_observer(monkeypatch)
    for old, candidate in zip(receiver.items, receiver.next):
        result = deepcopy(candidate['result'])
        assert result['tables'][0]['rows'] == 1
        result['tables'][0]['header_rows'] = deepcopy(headers)
        item = receiver.packet(candidate['raw'], result, old['label'], previous=old)
        before = w.snapshot()
        response = stage_response(receiver, item)
        assert 400 <= response.status_code < 500, response.text
        receiver.unchanged(before)
    # Under exactly the same receive-only guard, legitimate processing output
    # can still stage and publish both next versions; blanket rejection fails.
    for candidate in receiver.next:
        response = stage_response(receiver, candidate)
        assert response.status_code == 200 and response.json()['staged'] is True
    w.publish(receiver.manifest(receiver.next, sequence=2))
    for candidate in receiver.next:
        receiver.read(candidate)
    assert processing == []


@pytest.mark.parametrize('headers', ['absent', [], [1], [2]], ids=['absent', 'no-explicit-header', 'first-header', 'later-header'])
def test_valid_received_header_rows_keep_complete_read_and_search(w, monkeypatch, headers):
    receiver = Receiver(w)
    for original in [*receiver.items, *receiver.next]:
        preserve_packet(original)
    candidates = []
    for old, candidate in zip(receiver.items, receiver.next):
        raw = candidate['raw']
        if headers == [2]:
            key = 'HeaderLater' + old['label']
            raw, truth = docx_fixture(key)
            result = parse(raw, sha(raw), {'fixture': 'native-word-v1'})
            assert all(word in result['text'] for word in truth['words'])
            assert result['tables'][0]['rows'] == 2
            assert [(cell['row'], cell['column'], cell['text']) for cell in result['tables'][0]['cells']
                    if cell['row'] == 2] == [(2, 1, key + 'MergedWide')]
        else:
            result = deepcopy(candidate['result'])
        if headers == 'absent':
            del result['tables'][0]['header_rows']
        else:
            result['tables'][0]['header_rows'] = deepcopy(headers)
        candidates.append(receiver.packet(raw, result, old['label'], previous=old))
    processing = receiver_observer(monkeypatch)
    for item in candidates:
        response = stage_response(receiver, item)
        assert response.status_code == 200 and response.json()['staged'] is True
    w.publish(receiver.manifest(candidates, sequence=2))
    for candidate in candidates:
        actual = receiver.read(candidate)
        view = actual['tables'][0]
        assert view['header_context']['role'] == ('explicit_header' if headers in ([1], [2]) else 'first_content_row')
        expected = [cell for cell in candidate['result']['tables'][0]['cells']
                    if cell['row'] == (2 if headers == [2] else 1)]
        assert view['header_context']['cells'] == expected
    assert processing == []
