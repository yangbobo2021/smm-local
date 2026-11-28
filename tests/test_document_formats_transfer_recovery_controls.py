"""Recovery fences: only real TTL permits one fresh authorized transmission."""
from copy import deepcopy
from io import BytesIO
import json
import time
from urllib.error import HTTPError
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from document_helpers import observe
from document_formats_fixtures import docx_fixture
from smm_local import federation
from smm_local.core import Archive
from smm_local.document_snapshots import Snapshots
from smm_local.document_transfers import BlobTransfers, TransferExpired
from smm_local.document_sync import DocumentSync
from smm_local.managed_document_uploads import ManagedDocumentUploads
from smm_hub.hub import create_hub
from test_hub_documents_contracts import w


@pytest.mark.parametrize('marker', ['ttl', 'rejected', 'retired', 'unknown', 'numeric', 'extra', 'broken'])
def test_transfer_recovery_distinguishes_ttl_from_other_retirement(tmp_path, marker):
    snapshots = Snapshots(Archive(tmp_path / 'archive.sqlite3'))
    transfers = BlobTransfers(snapshots, raw_only=True)
    started = transfers.begin({'submission_id': uuid4().hex},
        {'raw': {'bytes': 1, 'sha256': 'a' * 64}})
    ident = started['transfer_id']
    if marker == 'ttl':
        path = snapshots.root / 'transfers' / ident / 'state.json'
        state = json.loads(path.read_bytes());state['created_at'] = time.time() - 25 * 3600
        path.write_text(json.dumps(state), encoding='utf-8')
    else:
        values = {'rejected': {'rejected': True}, 'retired': {'retired': True},
                  'unknown': {}, 'numeric': {'expired': 1}, 'extra': {'expired': True, 'other': True}}
        path = snapshots._directory('expired-transfers') / ident
        path.write_text('not-json' if marker == 'broken' else json.dumps(values[marker]), encoding='utf-8')
    with pytest.raises(ValueError) as error: transfers.binding(ident)
    assert (type(error.value) is TransferExpired) is (marker == 'ttl')
    observe('transfer-retirement-kind', {'marker': marker, 'exception': type(error.value).__name__, 'message': str(error.value)})


@pytest.mark.parametrize('variant', ['ttl', 'generic', '401', '403', '409', 'wrong-route',
    'unknown-code', 'numeric-detail', 'empty-detail', 'bad-json', 'oversized', 'read-error'])
def test_only_bounded_exact_processed_expiry_response_is_retryable(variant):
    body = {'code': 'document_transfer_expired', 'detail': '传输已过期，请重新传输'}
    status = int(variant) if variant in {'401', '403', '409'} else 400
    route = '/documents/uploads' if variant == 'wrong-route' else '/documents/processed/begin'
    if variant == 'generic': body.pop('code')
    if variant == 'unknown-code': body['code'] = 'another_error'
    if variant == 'numeric-detail': body['detail'] = 123
    if variant == 'empty-detail': body['detail'] = ''
    if variant == 'oversized': body['detail'] = 'x' * 5000
    raw = b'not-json' if variant == 'bad-json' else json.dumps(body).encode()
    class Watched(BytesIO):
        reads = []
        def read(self, count=-1):
            self.reads.append(count)
            if variant == 'read-error': raise OSError('task controlled truncated error body')
            assert 0 < count <= 4097
            return super().read(count)
    stream = Watched(raw)
    error = HTTPError('http://synthetic.invalid/v1' + route, status, 'test', {}, stream)
    actual = federation._processed_transfer_expiry(error, route)
    if variant == 'ttl':
        assert actual.status == 400 and actual.code == 'document_transfer_expired'
        assert str(actual) == body['detail']
    else: assert actual is None
    assert not stream.reads or stream.reads == [4097]
    observe('processed-expiry-response-control', {'variant': variant, 'status': status,
        'route': route, 'retryable': actual is not None, 'bounded_reads': stream.reads})


def test_expired_original_commit_does_not_enqueue_processing(tmp_path, monkeypatch):
    db = Archive(tmp_path / 'smm-hub.sqlite3');token = 'synthetic-expiry-no-queue-' + 'a' * 32
    # No lifespan is started: this tests request/background control flow, not a
    # service worker. There is no unrelated startup drain to race the probe.
    client = TestClient(create_hub(db, token), headers={'Authorization': 'Bearer ' + token})
    try:
        info = client.get('/v1/info').json();context = {k: info[k] for k in ('hub_id', 'document_epoch')}
        project = client.post('/v1/projects', json={**context, 'name': 'expiry queue', 'kind': 'ordinary'}).json()
        begin = client.post('/v1/documents/uploads', json={**context, 'project_id': project['id'],
            'project_key': project['source_key'], 'submission_id': uuid4().hex, 'name': 'expired.docx',
            'bytes': 1, 'sha256': 'a' * 64})
        assert begin.status_code == 200
        ident = begin.json()['upload_id'];path = Snapshots(db).root / 'transfers' / ident / 'state.json'
        state = json.loads(path.read_bytes());state['created_at'] = time.time() - 25 * 3600
        path.write_text(json.dumps(state), encoding='utf-8')
        calls = []
        def forbidden(self):
            calls.append(True)
            raise AssertionError('expired request unexpectedly enqueued processing')
        monkeypatch.setattr(ManagedDocumentUploads, 'run_pending', forbidden)
        result = client.post('/v1/documents/uploads/' + ident + '/commit', json=context)
        assert result.status_code == 400 and result.json()['code'] == 'document_transfer_expired'
        assert isinstance(result.json()['detail'], str) and '过期' in result.json()['detail']
        assert calls == []
        observe('expired-upload-no-background', {'status': result.status_code, 'response': result.json(), 'calls': calls})
    finally: client.close()


@pytest.mark.parametrize('change', ['none', 'submission', 'sequence', 'signature', 'published',
                                    'generation', 'control', 'dirty', 'config'])
def test_expired_manifest_renewal_requires_current_source_and_authority(w, monkeypatch, change):
    project = w.project('renewal CAS');w.policy(project, True)
    sync = DocumentSync(w.pair.local);config = federation.hub_config(w.pair.local);info = w.remote('GET', '/info')
    status = sync.status();p, = [p for p in status['projects'] if p['project_id'] == project]
    key = p['project_key'];row = sync._rows(config, info['hub_id'])[key]
    sid = uuid4().hex;signature = 'current-frozen-signature'
    row['sources'][sid] = {'signature': signature, 'submission_id': uuid4().hex, 'sequence': 7, 'published': None}
    with sync.guard.hold(): sync._save(config, info['hub_id'], key, row)
    manifest = {'source_id': sid, 'submission_id': row['sources'][sid]['submission_id'], 'sequence': 7}
    control = {'generation': row['generation'], 'sequence': row['sequence']}
    dirty = row.get('dirty_generation', 0)
    if change in {'submission', 'sequence', 'signature', 'published'}:
        entry = row['sources'][sid]
        if change == 'submission': entry['submission_id'] = uuid4().hex
        elif change == 'sequence': entry['sequence'] += 1
        elif change == 'signature': entry['signature'] = 'new-content-signature'
        else: entry['published'] = signature
    elif change == 'generation': row['generation'] += 1
    elif change == 'control': row['sequence'] += 1
    elif change == 'dirty': row['dirty_generation'] = dirty + 1
    with sync.guard.hold(): sync._save(config, info['hub_id'], key, row)
    if change == 'config':
        path = w.pair.local.db_path.with_suffix(w.pair.local.db_path.suffix + '.hub.json')
        path.write_text(json.dumps({**config, 'token': 'different-synthetic-token'}), encoding='utf-8')
    before = deepcopy(sync._rows(config, info['hub_id']))
    def network(*args, **kwargs): raise AssertionError('renewal held a network operation')
    monkeypatch.setattr(federation, '_request', network)
    monkeypatch.setattr(federation, '_request_binary', network)
    try: accepted = sync._renew_expired_manifest(config, info, key, control, manifest, signature, dirty)
    except federation.HubUnavailable:
        assert change == 'config';accepted = False
    after = sync._rows(config, info['hub_id'])
    if change == 'none':
        assert accepted
        actual = after[key]['sources'][sid]
        assert actual['signature'] == signature and actual['published'] is None
        assert actual['sequence'] == 8 and actual['submission_id'] != manifest['submission_id']
        assert after[key]['generation'] == before[key]['generation']
        assert after[key]['sequence'] == before[key]['sequence']
        stable = deepcopy(after)
        assert not sync._renew_expired_manifest(config, info, key, control, manifest, signature, dirty)
        assert sync._rows(config, info['hub_id']) == stable
    else:
        assert not accepted and after == before
    observe('expired-manifest-renewal-CAS', {'change': change, 'accepted': accepted,
        'before': before, 'after': after})


@pytest.mark.parametrize('status,code,expected', [(400, None, 1), (401, None, 1),
    (403, None, 1), (409, None, 1), (401, 'document_transfer_expired', 1),
    (400, 'document_transfer_expired', 2)])
def test_each_source_attempt_has_at_most_one_expiry_renewal(w, monkeypatch, status, code, expected):
    project = w.project('bounded expiry');raw, _ = docx_fixture('boundedexpiry')
    path = w.local.file('bounded.docx', raw=raw);source = w.local.add(path, [project]);w.local.refresh(source)
    calls = []
    def blocked(self, config, info, key, control, manifest, *args):
        calls.append(deepcopy(manifest))
        raise federation.HubUnavailable('controlled protocol rejection', status=status, code=code)
    monkeypatch.setattr(DocumentSync, '_stage_processed', blocked)
    answer = w.policy(project, True)
    assert answer['pending'] and len(calls) == expected
    row, = [p for p in answer['projects'] if p['project_id'] == project]
    entry = row['sources'][source['id']]
    assert entry['published'] is None and entry['submission_id'] == calls[-1]['submission_id']
    assert entry['sequence'] == calls[-1]['sequence']
    if expected == 2:
        assert calls[1]['submission_id'] != calls[0]['submission_id']
        assert calls[1]['sequence'] == calls[0]['sequence'] + 1
    observe('bounded-expiry-retry', {'status': status, 'code': code, 'stage_calls': calls, 'pending': answer['pending']})


def test_late_same_signature_publish_ack_cannot_clear_a_new_manifest(w, monkeypatch):
    project = w.project('late same-signature ACK')
    path, source = w.source('legacy.txt', 'old publication text', [project]);w.policy(project, True)
    path.write_text('new publication text', encoding='utf-8');w.local.refresh(source)
    original = federation._request;renewed = []
    def request(config, route, payload=None):
        if route == '/documents/publish' and payload['source_id'] == source['id'] and not renewed:
            sync = DocumentSync(w.pair.local)
            row = sync._rows(config, payload['hub_id'])[payload['project_key']]
            entry = row['sources'][source['id']]
            assert sync._renew_expired_manifest(config, {'hub_id': payload['hub_id']}, payload['project_key'],
                {'generation': row['generation'], 'sequence': row['sequence']}, payload,
                entry['signature'], row.get('dirty_generation', 0))
            renewed.append(deepcopy(sync._rows(config, payload['hub_id'])[payload['project_key']]['sources'][source['id']]))
        return original(config, route, payload)
    monkeypatch.setattr(federation, '_request', request)
    answer = w.sync();assert answer['pending'] and len(renewed) == 1
    row, = [p for p in w.status()['projects'] if p['project_id'] == project]
    assert row['sources'][source['id']] == renewed[0] and renewed[0]['published'] is None
    monkeypatch.setattr(federation, '_request', original)
    assert not w.sync()['pending']
    results = w.search_hub('publication', limit=50)['results']
    assert len(results) == 1 and results[0]['origin']['document_id'] == w.local.files(source)[0]['id']
    value = w.read_hub(results[0], start=0, end=len('new publication text'))
    assert value['text'] == 'new publication text'
    observe('late-same-signature-ACK-fenced', {'new_pending': renewed[0], 'after_resume': value})
