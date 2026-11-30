"""Master rectangles are exclusive, including empty real master cells."""
from copy import deepcopy
import pytest
from smm_local.document_results import validate
from document_formats_sync_observer import install
from test_document_formats_received_validation import Receiver
from test_document_formats_received_headers import stage_response, preserve_packet
from test_hub_documents_contracts import w


@pytest.mark.parametrize('kind', ['horizontal', 'vertical', 'cross', 'empty-master'])
def test_receiver_rejects_overlapping_masters_and_keeps_both_originals(w, monkeypatch, kind):
    # @case-id: TC-008-master-overlap
    receiver = Receiver(w)
    for item in [*receiver.items, *receiver.next]: preserve_packet(item)
    processing = install(monkeypatch)
    for old, candidate in zip(receiver.items, receiver.next):
        result = deepcopy(candidate['result'])
        table = result['tables'][0]
        a, b = table['cells']
        if kind in ('horizontal', 'empty-master'):
            a['column_span'] = 2
            if kind == 'empty-master': b['text'] = ''
        elif kind == 'vertical':
            table['rows'] = 2
            a['row_span'] = 2
            b.update(row=2, column=1)
        else:
            table.update(rows=3, columns=3)
            a.update(row=1, column=2, row_span=3)
            b.update(row=2, column=1, column_span=3)
        item = receiver.packet(candidate['raw'], result, old['label'], previous=old)
        before = w.snapshot()
        response = stage_response(receiver, item)
        assert 400 <= response.status_code < 500, response.text
        receiver.unchanged(before)
    for item in receiver.next:
        assert stage_response(receiver, item).status_code == 200
    w.publish(receiver.manifest(receiver.next, sequence=2))
    for item in receiver.next: receiver.read(item)
    assert processing == []


def test_sparse_adjacent_and_continuation_rectangles_are_valid(w):
    receiver = Receiver(w)
    result = deepcopy(receiver.next[0]['result'])
    table = result['tables'][0]
    a, b = table['cells']
    table.update(rows=10**12, columns=10**12)
    a.update(row_span=10**12, column_span=2)
    b.update(row=10**12, column=3, column_span=10**12-2)
    table['cells'].append({'row':2, 'column':2, 'merged_into':{'row':1,'column':1},
                          'text':'', 'location':deepcopy(a['location'])})
    assert validate(result) == result
