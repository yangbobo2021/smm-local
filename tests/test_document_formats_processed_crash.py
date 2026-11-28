"""Hard Hub exit cannot permanently protect an unaccepted processed body."""
from copy import deepcopy
import gzip
import json
from pathlib import Path
import threading
import pytest
import time
from types import SimpleNamespace

from document_helpers import Fixture, observe
from document_formats_processed_transport import TransportReceiver
from document_formats_platform import matching_process
from hub_document_helpers import World
from smm_local.core import Archive
from smm_local import federation, references
from smm_local.document_snapshots import Snapshots
from test_document_formats_management import Creator
from test_document_formats_processed_manifest import state as domain_state
from test_document_formats_received_validation import sha
from test_document_formats_retry import keep
from test_document_formats_transfer_expiry import CORPUS
from test_document_formats_upload_restart import Server

MIB = 1024 ** 2
LIMIT = 256 * MIB


class NetworkWorld(World):
    def __init__(self, server, root):
        root.mkdir();local = Archive(root / 'sender.sqlite3')
        local.create_project('Synthetic crash sender')
        token = root / 'synthetic-token';token.write_text(server.token, encoding='ascii')
        self.pair = SimpleNamespace(local=local, remote=Archive(server.db), client=server.client,
                                    token_file=token, calls=[])
        self.root = root;self.local = Fixture(root / 'client', db=local)
        assert federation.configure_hub(local, 'http://127.0.0.1:' + str(server.port),
            'Synthetic crash sender', str(token))['connected']
        self.config = federation.hub_config(local);self.hub = server.client;self.calls = []
        self.device = self.config['device_id'];self.archive = references.material(local)[0]
        self.counter = 0;self.controls = {}


def test_hard_exit_before_domain_acceptance_reclaims_only_unqualified_result(tmp_path, monkeypatch):
    # TC-008-processed-hard-exit-before-domain; targeted first-mode diagnostic.
    for name in ('SMM_008_PUBLICATION_GATE', 'SMM_008_WEB_PROCESSING_GATE',
                 'SMM_008_WEB_READ_ONLY', 'SMM_008_REMOTE_QUERY', 'SMM_008_RESTART_PAUSE'):
        monkeypatch.delenv(name, raising=False)
    server = Server(tmp_path / 'hub', 'hub');server.db = server.root / 'smm-hub.sqlite3'
    gate = server.root / 'crash-gate';gate.mkdir()
    monkeypatch.setenv('SMM_008_PROCESSED_CRASH_GATE', str(gate))
    base_hook = 'from document_formats_restart_server import install_audit\ninstall_audit()\n'
    crash_hook = 'from document_formats_processed_crash_hook import install\ninstall()\n'
    (server.hooks / 'sitecustomize.py').write_text(base_hook + crash_hook, encoding='utf-8')
    readonly = server.root / 'processing-observer.jsonl';network = server.root / 'network-observer.jsonl'
    receiver_root = tmp_path / 'receiver';receiver_root.mkdir()
    paths = [receiver_root / 'synthetic-sender' / (label + '.docx') for label in ('alpha', 'beta', 'gamma')]
    request_thread = None;world = None
    def enroll():
        a = server.client.post('/__test_processing_probe');b = server.client.post('/__test_remote_query_probe')
        assert a.status_code == b.status_code == 200
        assert set(a.json()['blocked']) == {'processing', 'subprocess'}
        assert set(b.json()['blocked']) == {'source', 'resolve', 'connect'}
        assert set(b.json()['positive']) == {'internal_socketpair', 'allowed_file'}
        assert a.json()['pid'] == b.json()['pid'] == server.serving_stamp['pid']
        value = {'processing_path': str(readonly), 'processing': readonly.read_bytes(),
            'network_path': str(network), 'network': network.read_bytes(),
            'source_path': str(server.log), 'source': server.log.read_bytes()}
        observe('processed-hard-exit-enrolled', {'identity': server.serving_stamp,
            'processing_probe': a.json(), 'source_network_probe': b.json()})
        return value
    def unchanged(baseline):
        for name in ('processing', 'network', 'source'):
            assert Path(baseline[name + '_path']).read_bytes() == baseline[name]
    try:
        server.start();world = NetworkWorld(server, tmp_path / 'sender-side')
        actor = Creator(world, 'hub')
        candidate_raw = (CORPUS / 'globalbodydocx.docx').read_bytes()
        candidate = {'project': actor.projects[0], 'name': 'current-failed.docx'}
        uid, receipt, entry = actor.upload(candidate, candidate_raw)
        assert entry['latest_attempt']['status'] == 'failed' and entry['published_snapshot'] is None
        keep('processed-hard-exit/current-candidate.docx', candidate_raw)
        candidate_path = Path(entry['path'])
        server.stop()
        monkeypatch.setenv('SMM_008_WEB_READ_ONLY', str(readonly))
        monkeypatch.setenv('SMM_008_REMOTE_QUERY', '1')
        monkeypatch.setenv('SMM_008_REMOTE_QUERY_LOG', str(network))
        (server.root / 'query-allowed').write_bytes(b'allowed query control')
        (server.hooks / 'sitecustomize.py').write_text(base_hook +
            'from document_formats_remote_observer import install\ninstall()\n' + crash_hook, encoding='utf-8')
        alias_path = receiver_root / 'live-alias.docx'
        server.start(deny=[candidate_path, *paths, alias_path])
        world.hub = actor.client = server.client;actor.context = world.context()
        before_identity = world.context();baseline = enroll()
        receiver = TransportReceiver(world, receiver_root, 'first')
        extra, = [r for r in world.remote('GET', '/documents/files') if r['id'] == entry['id']]
        receiver.expected_extra_files = {entry['id']: extra}
        snapshots = Snapshots(world.pair.remote)
        for item in receiver.next: receiver.stage(item)
        conflicts = []
        for item in receiver.next:
            result = deepcopy(item['result']);result['profile']['fixture'] += '-crash-alternate'
            bad = receiver.packet(item['raw'], result, item['label'], previous=item)
            for key in ('document_id', 'version', 'processing_version', 'capture_sequence', 'path'):
                bad['meta'][key] = item['meta'][key]
            keep('processed-hard-exit/conflicts/' + sha(bad['results']) + '.json', bad['results'])
            conflicts.append(bad)
        # A genuine recent unfinished alias owns the first conflicting result.
        alias = receiver.packet(conflicts[0]['raw'], conflicts[0]['result'], 'live-alias')
        alias_path.write_bytes(alias['raw']);alias['meta']['path'] = str(alias_path)
        live = receiver.begin(alias)
        for kind, body in (('raw', alias['raw']), ('results', alias['results'])):
            for offset in range(live['received'][kind], len(body), live['block_bytes']):
                receiver.part(live['transfer_id'], kind, offset, body[offset:offset + live['block_bytes']])
        receiver.stage(conflicts[0], reject=True)
        live = receiver.begin(alias)
        bad = conflicts[1];started = receiver.begin(bad)
        for kind in ('raw', 'results'):
            for offset in range(started['received'][kind], len(bad[kind]), started['block_bytes']):
                receiver.part(started['transfer_id'], kind, offset, bad[kind][offset:offset + started['block_bytes']])
        old_domain = domain_state(world)
        keep('processed-hard-exit/domain-before.json', json.dumps(old_domain, default=str).encode())
        (gate / 'armed').write_text(bad['submission'], encoding='ascii')
        outcome = {}
        def committing():
            outcome['started_at'] = time.monotonic()
            try:
                response = world.hub.post('/v1/documents/processed/commit', json={'transfer_id': started['transfer_id']})
                outcome.update(status=response.status_code, response=response.json())
            except Exception as error: outcome.update(error=type(error).__name__, message=str(error))
            finally: outcome['finished_at'] = time.monotonic()
        request_thread = threading.Thread(target=committing);request_thread.start()
        deadline = time.monotonic() + 15
        while not (gate / 'checkpoint.json').exists():
            assert time.monotonic() < deadline and request_thread.is_alive(), outcome
            time.sleep(.01)
        checkpoint = json.loads((gate / 'checkpoint.json').read_bytes())
        assert all(checkpoint[key] == server.serving_stamp[key] for key in ('pid', 'created', 'argv'))
        assert checkpoint['binding']['document'] == bad['meta']
        transfer_path = snapshots.root / 'transfers' / started['transfer_id'] / 'state.json'
        persisted = json.loads(transfer_path.read_bytes())
        assert persisted['committed'] is True
        assert domain_state(world) == old_domain  # The old valid same-key stage remains; no bad binding accepted.
        for kind in ('raw', 'results'):
            assert snapshots.blob(kind, sha(bad[kind])).read_bytes() == bad[kind]
        keep('processed-hard-exit/inner-committed-state.json', transfer_path.read_bytes())
        keep('processed-hard-exit/checkpoint.json', (gate / 'checkpoint.json').read_bytes())
        unchanged(baseline)
        process = matching_process(server.serving_stamp);assert process is not None
        kill_at = time.monotonic();process.kill();server.process.wait(timeout=10)
        request_thread.join(timeout=10);assert not request_thread.is_alive()
        assert outcome.get('error') and outcome['finished_at'] >= kill_at
        observe('processed-actual-hard-exit', {'identity': server.serving_stamp, 'kill_at': kill_at,
            'process_exit': server.process.returncode, 'request': outcome})
        server.stop();(gate / 'armed').unlink()
        server.start(deny=[candidate_path, *paths, alias_path])
        world.hub = actor.client = server.client;actor.context = world.context()
        assert world.context() == before_identity
        baseline = enroll()
        assert domain_state(world) == old_domain
        receiver.unpublished('after-real-hard-exit-and-restart')
        gamma = receiver.gamma;gamma_saved = receiver.saved[0]
        info = world.read_hub(gamma_saved, view='original-info')
        assert info['available'] and info['bytes'] == len(gamma['raw']) and info['sha256'] == sha(gamma['raw'])
        assert info['version'] == info['processing_version'] == 1
        promises = []
        def physical():
            with actor.db.connect() as c:
                published = {(r[0], r[1]) for r in c.execute('SELECT kind,sha256 FROM document_published_blobs')}
            return sum(p.stat().st_size for kind in ('raw', 'results')
                for p in (snapshots.root / kind).iterdir() if (kind, p.name) not in published)
        def accounted():
            value = physical() + sum(p['bytes'] for p in promises)
            assert value == snapshots._unpublished_bytes()
            return value
        index = 0
        while accounted() < LIMIT:
            size = min(20 * MIB, LIMIT - accounted());assert size > 1
            label = 'crash-fill-' + str(index);prefix = label.encode() + b'\0'
            raw = (prefix + b'\0' * size)[:size]
            keep('processed-hard-exit/promises/' + label + '.gz', gzip.compress(raw))
            body = {**actor.project(actor.projects[1]), 'name': label + '.docx', 'submission_id': __import__('uuid').uuid4().hex,
                'bytes': size, 'sha256': sha(raw)}
            result = actor.request('POST', '/documents/uploads', body).json()
            assert result['received_parts'] == [];promises.append(body);index += 1;assert index < 20
        assert accounted() == LIMIT
        probe = {**actor.project(actor.projects[1]), 'name': 'crash-plus-one.docx',
            'submission_id': __import__('uuid').uuid4().hex, 'bytes': 1, 'sha256': sha(b'Z')}
        full = actor.request('POST', '/documents/uploads', probe, reject=True)
        assert '256MiB' in full.text
        persisted = json.loads(transfer_path.read_bytes());was = persisted['created_at']
        persisted['created_at'] = time.time() - 25 * 3600
        transfer_path.write_text(json.dumps(persisted), encoding='utf-8')
        keep('processed-hard-exit/aged-state.json', transfer_path.read_bytes())
        observe('processed-hard-exit-capacity-before', {'physical': physical(), 'promises': promises,
            'total': accounted(), 'owned_clock_before': was, 'after': persisted['created_at'],
            'exclusive_result': bad['meta']['result_sha256'], 'exclusive_bytes': len(bad['results'])})
        probe['submission_id'] = __import__('uuid').uuid4().hex
        accepted = actor.request('POST', '/documents/uploads', probe).json()
        assert accepted['received_parts'] == []
        assert not snapshots.blob('results', bad['meta']['result_sha256']).exists()
        assert domain_state(world) == old_domain
        frozen = domain_state(world)
        world.reject_remote('POST', '/documents/processed/begin',
            {**receiver.binding, 'submission_id': bad['submission'], 'document': bad['meta']})
        receiver.part(started['transfer_id'], 'results', 0, bad['results'][:MIB], reject=True)
        world.reject_remote('POST', '/documents/processed/commit', {'transfer_id': started['transfer_id']})
        assert domain_state(world) == frozen
        assert not snapshots.blob('results', bad['meta']['result_sha256']).exists()
        assert not (snapshots.root / 'results' / ('.incoming-' + bad['meta']['result_sha256'])).exists()
        assert receiver.begin(alias) == live
        for kind in ('raw', 'results'):
            path = snapshots.blob(kind, sha(alias[kind]))
            if not path.exists(): path = snapshots.root / kind / ('.incoming-' + sha(alias[kind]))
            assert path.read_bytes() == alias[kind]
        assert snapshots.blob('raw', sha(candidate_raw)).read_bytes() == candidate_raw
        candidate_after, = [r for r in world.remote('GET', '/documents/library') if r['id'] == entry['id']]
        assert candidate_after == entry
        replay = actor.request('POST', '/documents/uploads/' + uid + '/commit', actor.context).json()
        assert replay == {**receipt, 'status': 'failed', 'version': 0, 'processing_version': 0}
        receiver.unpublished('after-hard-exit-exclusive-reclamation')
        for item in receiver.next: receiver.stage(item)
        receiver.processing = [json.loads(line) for line in readonly.read_bytes()[len(baseline['processing']):].splitlines()]
        receiver.source_reads = [json.loads(line)['path'] for line in server.log.read_bytes().splitlines()]
        receiver.known_source_controls = len(baseline['source'].splitlines())
        # Derive the existing helper counters from the actual enrolled server
        # logs. The exact byte fences also cover any later query-time event.
        unchanged(baseline);receiver.finish();unchanged(baseline)
        observe('processed-hard-exit-complete', {'same_hub_epoch': before_identity,
            'candidate': entry['id'], 'live_alias': live, 'physical': physical(), 'promised': sum(p['bytes'] for p in promises) + 1})
    finally:
        (gate / 'abort').touch()
        if request_thread is not None and request_thread.is_alive(): request_thread.join(timeout=10)
        server.stop()
        if world is not None: world.local.client.close()


@pytest.mark.parametrize('mode', ['first', 'replacement'])
@pytest.mark.parametrize('window', ['before-domain', 'after-domain', 'accepted-replay'])
def test_legitimate_processed_bundle_survives_actual_hard_exit(tmp_path, monkeypatch, mode, window):
    # TC-008-processed-legitimate-hard-exit. No synthetic success/DB stage write.
    for key in ('SMM_008_PUBLICATION_GATE', 'SMM_008_WEB_PROCESSING_GATE',
                'SMM_008_RESTART_PAUSE'):
        monkeypatch.delenv(key, raising=False)
    server = Server(tmp_path / 'hub', 'hub');server.db = server.root / 'smm-hub.sqlite3'
    gate = server.root / 'crash-gate';gate.mkdir()
    readonly = server.root / 'processing-observer.jsonl';network = server.root / 'network-observer.jsonl'
    monkeypatch.setenv('SMM_008_PROCESSED_CRASH_GATE', str(gate))
    monkeypatch.setenv('SMM_008_WEB_READ_ONLY', str(readonly))
    monkeypatch.setenv('SMM_008_REMOTE_QUERY', '1')
    monkeypatch.setenv('SMM_008_REMOTE_QUERY_LOG', str(network))
    (server.root / 'query-allowed').write_bytes(b'allowed query control')
    (server.hooks / 'sitecustomize.py').write_text(
        'from document_formats_restart_server import install_audit\ninstall_audit()\n'
        'from document_formats_remote_observer import install\ninstall()\n'
        'from document_formats_processed_crash_hook import install\ninstall()\n', encoding='utf-8')
    receiver_root = tmp_path / 'receiver';receiver_root.mkdir()
    paths = [receiver_root / 'synthetic-sender' / (x + '.docx') for x in ('alpha', 'beta', 'gamma')]
    world = None;request_thread = None
    def enroll():
        p = server.client.post('/__test_processing_probe');n = server.client.post('/__test_remote_query_probe')
        assert p.status_code == n.status_code == 200
        assert set(p.json()['blocked']) == {'processing', 'subprocess'}
        assert set(n.json()['blocked']) == {'source', 'resolve', 'connect'}
        assert set(n.json()['positive']) == {'internal_socketpair', 'allowed_file'}
        assert p.json()['pid'] == n.json()['pid'] == server.serving_stamp['pid']
        logs = {'processing': readonly.read_bytes(), 'network': network.read_bytes(), 'source': server.log.read_bytes()}
        observe('legitimate-hard-exit-enrolled', {'identity': server.serving_stamp, 'processing': p.json(), 'network': n.json()})
        return logs
    def unchanged(logs):
        assert readonly.read_bytes() == logs['processing'] and network.read_bytes() == logs['network']
        assert server.log.read_bytes() == logs['source']
    try:
        server.start(deny=paths);world = NetworkWorld(server, tmp_path / 'sender-side')
        identity = world.context();logs = enroll()
        receiver = TransportReceiver(world, receiver_root, mode)
        snapshots = Snapshots(world.pair.remote)
        receiver.stage(receiver.next[0]);item = receiver.next[1]
        if window == 'accepted-replay': receiver.stage(item)
        begun = receiver.begin(item)
        for kind in ('raw', 'results'):
            for offset in range(begun['received'][kind], len(item[kind]), begun['block_bytes']):
                receiver.part(begun['transfer_id'], kind, offset, item[kind][offset:offset + begun['block_bytes']])
        before = domain_state(world)
        if window == 'after-domain': (gate / 'phase').write_text('after-domain', encoding='ascii')
        (gate / 'armed').write_text(item['submission'], encoding='ascii')
        outcome = {}
        def committing():
            outcome['started_at'] = time.monotonic()
            try:
                response = world.hub.post('/v1/documents/processed/commit', json={'transfer_id': begun['transfer_id']})
                outcome.update(status=response.status_code, response=response.json())
            except Exception as error: outcome.update(error=type(error).__name__, message=str(error))
            finally: outcome['finished_at'] = time.monotonic()
        request_thread = threading.Thread(target=committing);request_thread.start()
        deadline = time.monotonic() + 15
        while not (gate / 'checkpoint.json').exists():
            assert time.monotonic() < deadline and request_thread.is_alive(), outcome
            time.sleep(.01)
        checkpoint = json.loads((gate / 'checkpoint.json').read_bytes())
        assert all(checkpoint[k] == server.serving_stamp[k] for k in ('pid', 'created', 'argv'))
        assert checkpoint['binding']['document'] == item['meta']
        state_path = snapshots.root / 'transfers' / begun['transfer_id'] / 'state.json'
        persisted = json.loads(state_path.read_bytes())
        assert persisted['committed'] is True
        if window == 'accepted-replay':
            assert persisted['accepted'] is True and persisted['pending_acceptance'] is False
        else: assert persisted['pending_acceptance'] is True and persisted.get('accepted') is not True
        accepted_domain = domain_state(world)
        if window != 'after-domain': assert accepted_domain == before
        else:
            stages = accepted_domain['processed_stages']
            own, = [r for r in stages if r['document_id'] == item['meta']['document_id']
                    and r['version'] == item['meta']['version'] and r['processing_version'] == item['meta']['processing_version']]
            assert json.loads(own['payload']) == item['meta']
            assert accepted_domain['business'] == before['business']
            assert len(stages) == len(before['processed_stages']) + 1
        keep('legitimate-hard-exit/checkpoint.json', (gate / 'checkpoint.json').read_bytes())
        keep('legitimate-hard-exit/inner-state.json', state_path.read_bytes())
        keep('legitimate-hard-exit/domain.json', json.dumps(accepted_domain, default=str).encode())
        unchanged(logs)
        process = matching_process(server.serving_stamp);assert process is not None
        kill_at = time.monotonic();process.kill();server.process.wait(timeout=10)
        request_thread.join(timeout=10);assert not request_thread.is_alive()
        assert outcome.get('error') and outcome['finished_at'] >= kill_at
        observe('legitimate-actual-hard-exit', {'mode': mode, 'window': window,
            'identity': server.serving_stamp, 'kill_at': kill_at, 'exit': server.process.returncode, 'request': outcome})
        server.stop();(gate / 'armed').unlink()
        server.start(deny=paths);world.hub = server.client
        assert world.context() == identity;logs = enroll()
        assert domain_state(world) == accepted_domain
        if window != 'before-domain':
            state = json.loads(state_path.read_bytes());state['created_at'] = time.time() - 25 * 3600
            state_path.write_text(json.dumps(state), encoding='utf-8')
            keep('legitimate-hard-exit/aged-state.json', state_path.read_bytes())
        fresh = {**item, 'submission': __import__('uuid').uuid4().hex}
        # Real public admission runs TTL/GC. Accepted domain stage must protect
        # canonical bytes even if its bookkeeping never ran before the kill.
        receiver.begin(fresh)
        assert domain_state(world) == accepted_domain
        for kind in ('raw', 'results'):
            assert snapshots.blob(kind, sha(item[kind])).read_bytes() == item[kind]
        receiver.unpublished('legitimate-restart-' + window)
        if window == 'after-domain':
            world.reject_remote('POST', '/documents/processed/begin',
                {**receiver.binding, 'submission_id': item['submission'], 'document': item['meta']})
            receiver.part(begun['transfer_id'], 'results', 0, item['results'][:MIB], reject=True)
            world.reject_remote('POST', '/documents/processed/commit', {'transfer_id': begun['transfer_id']})
            assert domain_state(world) == accepted_domain
            receiver.stage(fresh)
        else:
            assert receiver.begin(item)['transfer_id'] == begun['transfer_id']
            receiver.stage(item)
        receiver.processing = [json.loads(line) for line in readonly.read_bytes()[len(logs['processing']):].splitlines()]
        receiver.source_reads = [json.loads(line)['path'] for line in server.log.read_bytes().splitlines()]
        receiver.known_source_controls = len(logs['source'].splitlines())
        unchanged(logs);receiver.finish();unchanged(logs)
        observe('legitimate-hard-exit-complete', {'mode': mode, 'window': window,
            'same_hub_epoch': identity, 'transfer_id': begun['transfer_id']})
    finally:
        (gate / 'abort').touch()
        if request_thread is not None and request_thread.is_alive(): request_thread.join(timeout=10)
        server.stop()
        if world is not None: world.local.client.close()
