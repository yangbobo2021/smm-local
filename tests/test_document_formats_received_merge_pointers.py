"""A merge pointer must have one meaning at receive, search, and both Webs."""
from copy import deepcopy
from io import BytesIO
from zipfile import ZipFile

import pytest

from document_formats_fixtures import docx_fixture, package
from document_formats_sync_observer import install as receiver_observer
from document_helpers import observe
from smm_local.document_formats.word import parse
from test_document_formats_received_headers import preserve_packet, stage_response
from test_document_formats_received_validation import Receiver, sha
from test_hub_documents_contracts import w


def continuation(receiver, old, marker, text=None, *, empty_master=False):
    key = 'Pointer'+old['label']
    raw, truth = docx_fixture(key)
    if empty_master:
        with ZipFile(BytesIO(raw)) as source:files = {name:source.read(name) for name in source.namelist()}
        token = (key+'MergedWide').encode()
        assert files['word/document.xml'].count(token) == 1
        files['word/document.xml'] = files['word/document.xml'].replace(token,b'')
        raw = package(files)
    result = parse(raw, sha(raw), {'fixture': 'native-word-v1'})
    assert all(word in result['text'] for word in truth['words'] if not empty_master or word != key+'MergedWide')
    table = result['tables'][0]
    master = next(c for c in table['cells'] if (c['row'],c['column']) == (2,1))
    assert (table['rows'],table['columns'],master['row_span'],master['column_span']) == (2,2,1,2)
    assert master['text'] == ('' if empty_master else key+'MergedWide')
    if marker == 'missing-master':
        table['cells'].remove(master);marker = {'row':2,'column':1}
    table['cells'].append({'row':2,'column':2,'text':text,'type':'empty',
        'merged_into':deepcopy(marker),'location':deepcopy(master['location'])})
    return receiver.packet(raw,result,old['label'],previous=old)


def prepared(receiver, items):
    for item in [*receiver.items,*receiver.next,*items]:preserve_packet(item)
    for item in items:
        observe('received-merge-pointer-declaration',{'document':item['meta'],
            'cells':item['result']['tables'][0]['cells']})


def rejected_both_then_legitimate(receiver, items):
    for item in items:
        before = receiver.w.snapshot()
        response = stage_response(receiver,item)
        assert 400 <= response.status_code < 500, response.text
        receiver.unchanged(before)
    for item in receiver.next:
        response = stage_response(receiver,item)
        assert response.status_code == 200 and response.json()['staged'] is True
    receiver.w.publish(receiver.manifest(receiver.next,sequence=2))
    for item in receiver.next:receiver.read(item)


@pytest.mark.parametrize('marker',[{},[]],ids=['empty-object','empty-array'])
def test_empty_merge_containers_cannot_publish_and_hide_nonempty_source_cells(w,monkeypatch,marker):
    receiver = Receiver(w);items = []
    for old,candidate in zip(receiver.items,receiver.next):
        result = deepcopy(candidate['result']);cell = result['tables'][0]['cells'][0]
        assert cell['text'] and cell['row_span'] == cell['column_span'] == 1
        cell['merged_into'] = deepcopy(marker)
        items.append(receiver.packet(candidate['raw'],result,old['label'],previous=old))
    prepared(receiver,items);processing = receiver_observer(monkeypatch)
    rejected_both_then_legitimate(receiver,items)
    assert processing == []


INVALID_POINTERS = [True,'anchor',[1],{'row':2},{'row':True,'column':1},
    {'row':2.0,'column':1},{'row':0,'column':1},{'row':3,'column':1},
    {'row':2,'column':3},{'row':2,'column':2},{'row':1,'column':2},'missing-master']


@pytest.mark.parametrize('marker',INVALID_POINTERS,ids=['boolean','string','array','missing-column',
    'boolean-row','float-row','zero-row','past-row','past-column','self-pointer','noncovering-master','missing-master'])
def test_received_merge_pointers_must_identify_a_real_covering_master(w,monkeypatch,marker):
    receiver = Receiver(w)
    items = [continuation(receiver,old,marker) for old in receiver.items]
    prepared(receiver,items);processing = receiver_observer(monkeypatch)
    rejected_both_then_legitimate(receiver,items)
    assert processing == []


@pytest.mark.parametrize('marker',['absent',None,'',False,0,0.0],
    ids=['absent','null','empty-string','false','zero','zero-float'])
def test_ordinary_absence_markers_keep_both_complete_document_versions(w,monkeypatch,marker):
    receiver = Receiver(w);items = []
    for old,candidate in zip(receiver.items,receiver.next):
        result = deepcopy(candidate['result'])
        if marker != 'absent':result['tables'][0]['cells'][0]['merged_into'] = marker
        items.append(receiver.packet(candidate['raw'],result,old['label'],previous=old))
    prepared(receiver,items);processing = receiver_observer(monkeypatch)
    for item in items:
        response = stage_response(receiver,item)
        assert response.status_code == 200 and response.json()['staged'] is True
    w.publish(receiver.manifest(items,sequence=2))
    for item in items:receiver.read(item)
    assert processing == []


@pytest.mark.parametrize('text',[None,''],ids=['null-continuation','empty-continuation'])
@pytest.mark.parametrize('empty_master',[False,True],ids=['text-master','empty-master'])
def test_valid_empty_merge_continuations_without_spans_still_publish(w,monkeypatch,text,empty_master):
    receiver = Receiver(w)
    items = [continuation(receiver,old,{'row':2,'column':1},text,empty_master=empty_master) for old in receiver.items]
    prepared(receiver,items);processing = receiver_observer(monkeypatch)
    for item in items:
        response = stage_response(receiver,item)
        assert response.status_code == 200 and response.json()['staged'] is True
    w.publish(receiver.manifest(items,sequence=2))
    for item in items:
        receiver.read(item)
        if empty_master:
            master = next(c for c in item['result']['tables'][0]['cells'] if (c['row'],c['column']) == (2,1))
            assert master['text'] == '' and master['column_span'] == 2
            continue
        query = 'Pointer'+item['label']+'MergedWide'
        hits = w.search_hub(query,limit=50)['results']
        own = [h for h in hits if h['origin']['document_id'] == item['meta']['document_id']]
        assert len(own) == 1
        assert [(c['row'],c['column'],c['row_span'],c['column_span']) for c in own[0]['table_context']['matched_cells']] == [(2,1,1,2)]
    assert processing == []
