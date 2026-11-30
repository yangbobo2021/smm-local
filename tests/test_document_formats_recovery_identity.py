"""Recovery must not lend a deleted projection's original to a reused rowid."""
import json
import subprocess
import sys

import pytest

from document_helpers import observe
from test_hub_documents_contracts import w
from test_document_formats_received_validation import Receiver, sha
from smm_hub.documents import HubDocuments
from test_document_formats_update_replay import material
from test_document_formats_received_headers import preserve_packet
from test_document_formats_retry import keep


def hub_cli(world, *args):
    argv = [sys.executable, '-m', 'smm_hub.cli', 'hub', '--state-dir',
            str(world.pair.remote.db_path.parent), 'documents', *args]
    run = subprocess.run(argv, capture_output=True, text=True, encoding='utf-8', timeout=30)
    observe('recovery-identity-cli', {'argv': argv, 'exit': run.returncode,
        'stdout': run.stdout, 'stderr': run.stderr})
    assert run.returncode == 0, run.stderr
    return json.loads(run.stdout)


def test_recovery_clears_only_deleted_projection_snapshot_identity(w):
    # @case-id: TC-008-recovery-original-identity
    project = w.hub_project('Retained own project')
    own = w.upload(project, 'retained.txt', 'retained own plain text', hub=True)
    own_raw, own_truth = material('own', 'control', 1)
    own_path = w.root / 'owned-control.docx'
    own_path.write_bytes(own_raw)
    keep('inputs/own-control.docx',own_raw)
    own_source = hub_cli(w, 'add', str(own_path), '--project-id', str(project['id']))
    hub_cli(w, 'refresh', '--source-id', own_source['id'])
    own_hit = w.search_hub(own_truth['anchor'])['results'][0]
    receiver = Receiver(w)
    for item in [*receiver.items, *receiver.next]: preserve_packet(item)
    with w.pair.remote.connect() as c:
        own_pk = c.execute('SELECT pk FROM documents WHERE id=?', (own_hit['id'],)).fetchone()[0]
        own_state = dict(c.execute('SELECT * FROM document_snapshot_state WHERE document_pk=?', (own_pk,)).fetchone())
        old_pks = {r[0] for r in c.execute('SELECT document_pk FROM document_snapshot_state WHERE document_pk!=?', (own_pk,))}
        own_id = own['id']
    snapshots = HubDocuments(w.pair.remote).documents.snapshots
    saved_raw = {item['meta']['sha256']: snapshots.blob('raw', item['meta']['sha256']).read_bytes()
                 for item in receiver.items}
    old_context = w.context()
    status = hub_cli(w, 'recovery-status')
    hub_cli(w, 'recover', '--expected-state', status['state'])
    assert w.context()['document_epoch'] != old_context['document_epoch']
    assert snapshots.blob('raw', sha(own_raw)).read_bytes() == own_raw
    hub_cli(w, 'refresh', '--source-id', own_source['id'])
    current_own = w.search_hub(own_truth['anchor'])['results'][0]
    assert w.read_hub(current_own, start=0, end=len(own_truth['text']))['text'] == own_truth['text']
    own_original = w.hub.post('/v1/documents/original', json={**w.context(), 'reference':current_own['reference']})
    assert own_original.status_code == 200 and own_original.content == own_raw
    keep('downloads/own-control.docx',own_original.content)
    for digest, raw in saved_raw.items():
        assert snapshots.blob('raw', digest).read_bytes() == raw
    for saved in receiver.saved:
        w.reject_remote('POST', '/documents/read', {**w.context(), 'reference': saved['reference']})
    reused = set()
    for label in ('alpha', 'beta'):
        body = 'new recovery ' + label + ' text only'
        uploaded = w.upload(project, label + '.txt', body, hub=True)
        with w.pair.remote.connect() as c:
            pk = c.execute('SELECT pk FROM documents WHERE id=?', (uploaded['id'],)).fetchone()[0]
            reused.add(pk)
        hits = w.search_hub(label, limit=50)['results']
        hit = next(h for h in hits if h['id'] == uploaded['id'])
        value = w.read_hub(hit, start=0, end=len(body))
        assert value['text'] == body and value['sha256'] == sha(body.encode())
        info = w.read_hub(hit, view='original-info')
        assert info['available'] is False and info['reason'] == 'legacy_original_not_captured'
        w.reject_remote('POST', '/documents/original', {**w.context(), 'reference': hit['reference']})
    assert reused & old_pks, 'test must exercise a genuinely reused deleted rowid'
    with w.pair.remote.connect() as c:
        assert c.execute('SELECT id FROM documents WHERE id=?', (own_id,)).fetchone()
        for table in ('document_captures', 'document_snapshot_state', 'document_processing_attempts',
                      'document_capture_authorizations'):
            assert c.execute('SELECT COUNT(*) FROM ' + table).fetchone()[0] == 1, table
        assert dict(c.execute('SELECT * FROM document_snapshot_state WHERE document_pk=?', (own_pk,)).fetchone()) == own_state
        assert c.execute('SELECT COUNT(*) FROM document_captures WHERE document_pk IN (?,?)', tuple(old_pks)).fetchone()[0] == 0
    receiver.binding = w.protocol(generation=2)
    w.control(receiver.binding, sequence=2)
    for item in receiver.next: receiver.stage(item)
    w.publish(receiver.manifest(receiver.next, sequence=2))
    for item in receiver.next: receiver.read(item)



@pytest.mark.parametrize('corruption', ['other-capture', 'raw-sha'])
def test_snapshot_result_rejects_document_capture_mismatch(w, corruption):
    receiver = Receiver(w)
    for item in [*receiver.items, *receiver.next]: preserve_packet(item)
    snapshots = HubDocuments(w.pair.remote).documents.snapshots
    with w.pair.remote.connect() as c:
        rows = list(c.execute('SELECT * FROM document_snapshot_state ORDER BY document_pk'))
        first, second = rows
        if corruption == 'other-capture':
            c.execute('UPDATE document_snapshot_state SET published_capture=? WHERE document_pk=?',
                      (second['published_capture'], first['document_pk']))
        else:
            c.execute('UPDATE documents SET sha256=? WHERE pk=?', ('f' * 64, first['document_pk']))
        with pytest.raises(ValueError, match='绑定|不匹配'):
            snapshots.result(c, first['document_pk'])


def test_insert_does_not_inherit_orphan_from_pre_fix_archive(w):
    """An old archive can already contain orphan state before the upgrade."""
    receiver = Receiver(w)
    for item in [*receiver.items, *receiver.next]: preserve_packet(item)
    with HubDocuments(w.pair.remote).guard.hold():
        with w.pair.remote.connect() as c:
            pk = c.execute('SELECT MAX(document_pk) FROM document_snapshot_state').fetchone()[0]
            # Reproduce the pre-fix deletion, preserving metadata. This is fixture
            # preparation, not an assertion that a new recover still leaves orphans.
            c.execute('DROP TRIGGER document_snapshot_on_delete')
            c.execute('DELETE FROM document_fts WHERE rowid=?', (pk,))
            c.execute('DELETE FROM document_memberships WHERE document_pk=?', (pk,))
            c.execute('DELETE FROM documents WHERE pk=?', (pk,))
            assert c.execute('SELECT 1 FROM document_snapshot_state WHERE document_pk=?', (pk,)).fetchone()
    project = w.hub_project('Upgrade input')
    item = w.upload(project, 'upgrade.txt', 'upgraded orphan independent text', hub=True)
    with w.pair.remote.connect() as c:
        assert c.execute('SELECT pk FROM documents WHERE id=?', (item['id'],)).fetchone()[0] == pk
        assert c.execute('SELECT 1 FROM document_snapshot_state WHERE document_pk=?', (pk,)).fetchone() is None
    hit = next(h for h in w.search_hub('upgraded')['results'] if h['id']==item['id'])
    info = w.read_hub(hit, view='original-info')
    assert info['available'] is False and info['reason']=='legacy_original_not_captured'
    # The other independent publication remains fully readable.
    receiver.read(receiver.items[0], reference=receiver.saved[0]['reference'])
