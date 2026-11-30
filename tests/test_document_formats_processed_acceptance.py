"""Pending acceptance TTL never downgrades an accepted or raw-only nonce."""
import json
import time
from uuid import uuid4

import pytest

from document_helpers import observe
from smm_local.archive_protocol import atomic_json, control_lock
from smm_local.core import Archive
from smm_local.document_results import sha
from smm_local.document_snapshots import Snapshots
from smm_local.document_transfers import BlobTransfers, TransferExpired, reclaim_expired


@pytest.mark.parametrize('kind', ['pending', 'accepted', 'raw-only'])
def test_pending_acceptance_and_permanent_acceptance_have_distinct_ttl(tmp_path, kind):
    snapshots = Snapshots(Archive(tmp_path / 'archive.sqlite3'))
    transfers = BlobTransfers(snapshots, raw_only=kind == 'raw-only')
    bodies = {'raw': b'actual raw'}
    if kind != 'raw-only': bodies['results'] = b'actual serialized test payload'
    binding = {'submission_id': uuid4().hex}
    blobs = {key: {'bytes': len(body), 'sha256': sha(body)} for key, body in bodies.items()}
    ident = transfers.begin(binding, blobs)['transfer_id']
    for key, body in bodies.items(): transfers.part(ident, key, 0, body, sha(body))
    validate = lambda bound, raw, results: (bound, raw, results)
    transfers.commit(ident, validate, pending_acceptance=kind != 'raw-only')
    if kind == 'accepted':
        transfers.accept(ident)
        transfers.commit(ident, validate, pending_acceptance=True)
    path = snapshots.root / 'transfers' / ident / 'state.json'
    state = json.loads(path.read_bytes())
    assert state['committed'] is True
    if kind == 'accepted': assert state['accepted'] is True and state['pending_acceptance'] is False
    if kind == 'raw-only': assert 'pending_acceptance' not in state and 'accepted' not in state
    state['created_at'] = time.time() - 25 * 3600
    atomic_json(path, state)
    with control_lock(snapshots.root / 'capacity.lock'):
        reclaim_expired(snapshots);snapshots.reclaim_candidates()
    if kind == 'pending':
        with pytest.raises(TransferExpired): transfers.binding(ident)
        with pytest.raises(TransferExpired): transfers.accept(ident)
        assert all(not snapshots.blob(key, sha(body)).exists() for key, body in bodies.items())
    else:
        assert transfers.binding(ident) == binding
        transfers.commit(ident, validate, pending_acceptance=kind != 'raw-only')
        assert all(snapshots.blob(key, sha(body)).read_bytes() == body for key, body in bodies.items())
    observe('processed-acceptance-ttl', {'kind': kind, 'transfer_id': ident,
        'state': json.loads(path.read_bytes()), 'marker': (snapshots.root / 'expired-transfers' / ident).exists()})


@pytest.mark.parametrize('marker', ['incomplete', 'expired', 'rejected', 'retired'])
def test_accept_cannot_resurrect_an_invalid_or_incomplete_transfer(tmp_path, marker):
    snapshots = Snapshots(Archive(tmp_path / 'archive.sqlite3'))
    transfers = BlobTransfers(snapshots)
    started = transfers.begin({'submission_id': uuid4().hex},
        {key: {'bytes': 1, 'sha256': sha(key.encode())} for key in ('raw', 'results')})
    ident = started['transfer_id'];path = snapshots.root / 'transfers' / ident / 'state.json'
    before = path.read_bytes()
    flag = snapshots._directory('expired-transfers') / ident
    if marker != 'incomplete': atomic_json(flag, {marker: True})
    with pytest.raises(ValueError): transfers.accept(ident)
    assert path.read_bytes() == before
    if marker != 'incomplete': assert json.loads(flag.read_bytes()) == {marker: True}
    observe('processed-acceptance-invalid', {'marker': marker, 'transfer_id': ident})
