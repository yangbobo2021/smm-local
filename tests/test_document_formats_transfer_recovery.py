"""Ordinary fresh sender processes resume saved bytes without policy/refresh."""
import gzip
import hashlib
import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import time

import pytest

from document_helpers import ROOT, observe
from document_formats_cli_observer import HOOK
from document_formats_platform import utf8_environment
from document_formats_processed_transport import large_material
from test_document_formats_update_replay import material
from test_document_formats_retry import keep
from test_document_formats_upload_restart import Server
from smm_local.core import Archive
from smm_local import federation, references
from smm_local.document_sync import DocumentSync
from smm_local.document_results import encode
from smm_local.document_formats.word import parse


def sha(raw): return hashlib.sha256(raw).hexdigest()


@pytest.mark.parametrize('aged', [False, True], ids=['live-prefix', 'expired-prefix'])
def test_fresh_sender_sync_resumes_or_renews_the_saved_processed_transfer(tmp_path, monkeypatch, aged):
    # TC-008-processed-transfer-durable-resume / B6/B9/A7 targeted diagnostic.
    for name in ('SMM_008_PUBLICATION_GATE', 'SMM_008_WEB_PROCESSING_GATE', 'SMM_008_WEB_READ_ONLY',
                 'SMM_008_RESTART_PAUSE', 'SMM_008_REMOTE_QUERY'):
        monkeypatch.delenv(name, raising=False)
    sender = Server(tmp_path / 'sender', 'local');hub = Server(tmp_path / 'hub', 'hub')
    hub.db = hub.root / 'smm-hub.sqlite3'
    inputs = sender.root / 'source';inputs.mkdir()
    packets = {}
    raw, _ = material('resume', 'gamma', 1)
    result = parse(raw, sha(raw), {'fixture': 'native-word-v1'})
    packets['gamma'] = (raw, result)
    for label in ('alpha', 'beta'): packets[label] = large_material(label, 1)
    paths = {label: inputs / (label + '.docx') for label in packets}
    paths['gamma'].write_bytes(packets['gamma'][0])
    for label, (raw, result) in packets.items():
        keep('transfer-recovery/inputs/' + label + '.docx', raw)
        keep('transfer-recovery/truth/' + label + '.json', encode(result))
    readonly = hub.root / 'receive-processing-observer.jsonl'
    try:
        sender.start()
        project = sender.call('POST', '/projects', {'name': 'saved transfer'}).json()
        source = sender.call('POST', '/documents/sources', {'path': str(inputs), 'project_ids': [project['id']]}).json()
        sender.call('POST', '/documents/refresh', {'source_id': source['id']})
        with monkeypatch.context() as environment:
            environment.setenv('SMM_008_WEB_READ_ONLY', str(readonly))
            hub.start(deny=list(paths.values()))
        probe = hub.client.post('/__test_processing_probe')
        assert probe.status_code == 200 and set(probe.json()['blocked']) == {'processing', 'subprocess'}
        readonly_before = readonly.read_bytes()
        local = Archive(sender.db)
        token = tmp_path / 'synthetic-token';token.write_text(hub.token, encoding='ascii')
        configured = federation.configure_hub(local, 'http://127.0.0.1:' + str(hub.port), 'TTL sender', str(token))
        assert configured['connected']
        sync = DocumentSync(local);status = sync.status()
        p, = [p for p in status['projects'] if p['project_id'] == project['id']]
        chosen = sync.choose(p['project_key'], True, status['hub_id'], p['generation'])
        assert not chosen['pending']
        gamma, = hub.call('GET', '/documents/files').json()
        gamma_ref = gamma['original_reference']
        gamma_read = hub.call('POST', '/documents/read', {**hub.context, 'reference': gamma_ref,
            'start': 0, 'end': gamma['text_length']}).json()
        assert gamma_read['text'] == packets['gamma'][1]['text']
        for label in ('alpha', 'beta'): paths[label].write_bytes(packets[label][0])
        sender.call('POST', '/documents/refresh', {'source_id': source['id']})
        entries = sender.call('GET', '/documents/files').json()
        assert len(entries) == len({e['id'] for e in entries}) == 3
        assert all(e['published_snapshot'] and e['latest_attempt']['status'] == 'ready' for e in entries)
        identities = {e['id']: {k: e[k] for k in ('version', 'processing_version', 'sha256',
            'published_snapshot', 'latest_attempt')} for e in entries}
        source_ids = {e['sha256']: e['id'] for e in entries}
        for entry in entries:
            digest = entry['published_snapshot']['result_sha256']
            actual = (sender.root / '.document-snapshots/results' / digest).read_bytes()
            assert sha(actual) == digest
            canonical = json.loads(actual)
            assert canonical['raw_sha256'] == entry['sha256']
            keep('transfer-recovery/producer-results/' + digest + '.json', actual)
        config = federation.hub_config(local)
        source_archive = references.material(local)[0]
        sender.stop()
        for path in paths.values(): path.unlink()
        hook = tmp_path / 'sync-hooks';hook.mkdir()
        shutil.copyfile(ROOT / 'tests/document_formats_platform.py', hook / 'document_formats_platform.py')
        shutil.copyfile(ROOT / 'tests/document_formats_transfer_cut.py', hook / 'document_formats_transfer_cut.py')
        code = HOOK.replace("if event=='socket.getaddrinfo':reason='network'",
            "if event=='socket.getaddrinfo' and not (args[0]=='127.0.0.1' and str(args[1])==os.environ['SMM_008_QUERY_HUB_PORT']):reason='network'")
        code = code.replace("if event=='socket.connect' and not internal_socketpair(sys._getframe(1),args[0],args[1]):reason='network'",
            "if event=='socket.connect' and not internal_socketpair(sys._getframe(1),args[0],args[1]) and not (isinstance(args[1],tuple) and args[1][:2]==('127.0.0.1',int(os.environ['SMM_008_QUERY_HUB_PORT']))):reason='network'")
        (hook / 'sitecustomize.py').write_text(code + '\nfrom document_formats_transfer_cut import install\ninstall()\n', encoding='utf-8')
        observer = hook / 'events.jsonl';wire = hook / 'wire.jsonl';cut = hook / 'cut'
        env = utf8_environment(os.environ, PYTHONPATH=os.pathsep.join([str(hook), str(ROOT / 'src')]),
            SMM_008_CLI_SOURCES=json.dumps(list(map(str, paths.values()))), SMM_008_CLI_OBSERVER=str(observer),
            SMM_008_QUERY_HUB_PORT=str(hub.port), SMM_008_TRANSFER_WIRE=str(wire), SMM_008_TRANSFER_CUT=str(cut))
        allowed = hook / 'allowed';allowed.write_bytes(b'allowed local archive control')
        positive_code = "import sys,socket;from pathlib import Path;assert Path(sys.argv[1]).read_bytes()==b'allowed local archive control';a,b=socket.socketpair();a.sendall(b'pair');assert b.recv(4)==b'pair';a.close();b.close();s=socket.create_connection(('127.0.0.1',int(sys.argv[2])),timeout=2);s.close()"
        positive = subprocess.run([sys.executable, '-B', '-c', positive_code, str(allowed), str(hub.port)],
            env=env, capture_output=True, timeout=10)
        keep('transfer-recovery/controls/positive.stdout', positive.stdout)
        keep('transfer-recovery/controls/positive.stderr', positive.stderr)
        assert positive.returncode == 0, positive.stderr
        negatives = [
            ('source', 'from pathlib import Path;import sys;Path(sys.argv[1]).read_bytes()', [str(paths['gamma'])]),
            ('reader', 'import pdfplumber', []),
            ('spawn', 'import subprocess,sys;subprocess.run([sys.executable,"-c","raise SystemExit(0)"])', []),
            ('resolve', 'import socket;socket.getaddrinfo("192.0.2.1",9)', []),
            ('connect', 'import socket;socket.socket().connect(("192.0.2.1",9))', []),
        ]
        for label, program, arguments in negatives:
            rejected = subprocess.run([sys.executable, '-B', '-c', program, *arguments],
                env=env, capture_output=True, timeout=10)
            keep('transfer-recovery/controls/' + label + '.stdout', rejected.stdout)
            keep('transfer-recovery/controls/' + label + '.stderr', rejected.stderr)
            assert rejected.returncode != 0 and b'CLI read observer forbidden' in rejected.stderr
        observer_before = observer.read_bytes()
        events = [json.loads(line) for line in observer_before.splitlines()]
        assert [event['kind'] for event in events] == ['source-open', 'content-import', 'spawn', 'network', 'network']
        keep('transfer-recovery/controls/events.jsonl', observer_before)
        observe('transfer-recovery-whitelist-controls', {'positive_exit': positive.returncode,
            'negative_actions': [item[0] for item in negatives], 'events': events})
        def invoke(tag):
            argv = [sys.executable, '-B', '-m', 'smm_local.cli', '--db', str(sender.db), 'documents', 'sync']
            process = subprocess.run(argv, cwd=sender.root, env=env, capture_output=True, timeout=35)
            keep('transfer-recovery/cli/' + tag + '.stdout', process.stdout)
            keep('transfer-recovery/cli/' + tag + '.stderr', process.stderr)
            observe('transfer-recovery-real-cli', {'tag': tag, 'argv': argv, 'exit': process.returncode})
            assert process.returncode == 0, process.stderr
            return json.loads(process.stdout)
        def source_entry():
            db = Archive(sender.db);rows = DocumentSync(db)._rows(federation.hub_config(db), hub.context['hub_id'])
            row = rows[p['project_key']]
            return {key: row[key] for key in ('generation', 'sequence')}, row['sources'][source['id']]
        cut.touch();interrupted = invoke('actual-ack-interruption')
        assert interrupted['pending'] and not cut.exists()
        receipt = json.loads(cut.with_suffix('.receipt.json').read_text())
        transfer = receipt['actual_ack']['transfer_id']
        assert receipt['actual_ack']['received']['raw'] == 1024 ** 2
        frame = hub.root / '.document-snapshots/transfers' / transfer / 'state.json'
        state = json.loads(frame.read_bytes())
        assert state['committed'] is False and state['blobs']['raw']['bytes'] > 1024 ** 2
        old_control, old_entry = source_entry()
        keep('transfer-recovery/interrupted-state.json', frame.read_bytes())
        if aged:
            previous = state['created_at'];state['created_at'] = time.time() - 25 * 3600
            frame.write_text(json.dumps(state), encoding='utf-8')
            observe('transfer-recovery-owned-clock', {'before': previous, 'after': state['created_at'],
                'only_this_synthetic_transfer_changed': transfer, 'OS_clock_changed': False})
            expired = hub.client.post('/v1/documents/processed/begin', json=state['binding'])
            observe('transfer-recovery-real-expired-response', {'status': expired.status_code,
                'request': state['binding'], 'response': expired.json()})
            assert expired.status_code == 400 and '过期' in expired.text
        outcomes = [];first_success = None
        for n in (1, 2):
            outcome = invoke('fresh-process-retry-' + str(n));outcomes.append(outcome)
            if not outcome['pending'] and first_success is None:
                first_success = source_entry()
        keep('transfer-recovery/wire.jsonl', wire.read_bytes())
        observe('transfer-recovery-outcomes', {'aged': aged, 'outcomes': outcomes,
            'old_control': old_control, 'old_manifest_entry': old_entry, 'after': source_entry()})
        assert not outcomes[-1]['pending'], outcomes
        new_control, new_entry = source_entry()
        # The first successful resume preserves the uncertain manifest. A
        # later ordinary sync may legally advance retention control after
        # learning the newly published qualifications; it is not reauthorization.
        assert first_success[0]['generation'] == old_control['generation']
        assert first_success[1]['sequence'] >= old_entry['sequence']
        if not aged:
            assert first_success[0] == old_control
            assert all(first_success[1][key] == old_entry[key] for key in ('signature', 'submission_id', 'sequence'))
        assert new_control['generation'] == old_control['generation']
        with sqlite3.connect(sender.db.as_uri() + '?mode=ro', uri=True) as connection:
            connection.row_factory = sqlite3.Row
            current = {r['id']: dict(r) for r in connection.execute('SELECT * FROM documents')}
            assert set(current) == set(identities)
            for ident, expected in identities.items():
                assert current[ident]['version'] == expected['version'] and current[ident]['sha256'] == expected['sha256']
            assert connection.execute('SELECT COUNT(*) FROM document_processing_attempts').fetchone()[0] == 3
        listed = hub.call('GET', '/documents/files').json()
        assert len(listed) == len({e['id'] for e in listed}) == 3
        by_sha = {sha(raw): (raw, result) for raw, result in packets.values()}
        for entry in listed:
            raw, truth = by_sha[entry['sha256']]
            assert entry['origin'] == {'device_id': config['device_id'], 'archive_id': source_archive,
                'document_id': source_ids[sha(raw)]}
            assert (entry['version'], entry['processing_version']) == (1, 1)
            assert entry['text_sha256'] == sha(truth['text'].encode('utf-8'))
            body = {**hub.context, 'reference': entry['original_reference']}
            chunks = []
            for start in range(0, entry['text_length'], 16000):
                actual = hub.call('POST', '/documents/read', {**body, 'start': start,
                    'end': min(start + 16000, entry['text_length'])}).json()
                assert actual['text'] == truth['text'][start:start + 16000];chunks.append(actual['text'])
            assert ''.join(chunks) == truth['text']
            assert len(actual['tables']) == len(truth['tables'])
            assert len({table['table_id'] for table in actual['tables']}) == len(truth['tables'])
            for table in actual['tables']:
                actual_table = hub.call('POST', '/documents/read', {**body, 'view': 'table',
                    'table_id': table['table_id'], 'row_start': 1, 'row_end': table['rows'] + 1,
                    'column_start': 1, 'column_end': table['columns'] + 1}).json()
                expected_table, = truth['tables']
                assert all(actual_table[k] == v for k, v in expected_table.items())
            info = hub.call('POST', '/documents/read', {**body, 'view': 'original-info'}).json()
            assert info['available'] and info['bytes'] == len(raw) and info['sha256'] == sha(raw)
            downloaded = hub.call('POST', '/documents/original', body).content
            assert downloaded == raw;keep('transfer-recovery/downloads/' + sha(raw), downloaded)
        gamma_after = hub.call('POST', '/documents/read', {**hub.context, 'reference': gamma_ref,
            'start': 0, 'end': gamma['text_length']}).json()
        for key in ('id', 'origin', 'version', 'processing_version', 'sha256', 'text_sha256',
                    'text', 'tables', 'locations', 'coverage', 'profile'):
            assert gamma_after[key] == gamma_read[key]
        assert readonly.read_bytes() == readonly_before
        assert observer.read_bytes() == observer_before
        assert all(not path.exists() for path in paths.values())
        observe('transfer-recovery-complete', {'aged': aged, 'documents': 3,
            'captured_attempts': 3, 'same_manifest': first_success[1]['submission_id'] == old_entry['submission_id'],
            'no_source_processing_or_network_violation': True})
    finally:
        sender.stop();hub.stop()
