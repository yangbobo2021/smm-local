"""The unchanged300s task budget terminates a genuine stalled parser result."""
from copy import deepcopy
import gzip
import json
import os
from pathlib import Path
import time
from uuid import uuid4

import psutil
import pytest

from document_helpers import observe
from document_formats_late_result import sha
from document_formats_platform import matching_process, process_tree
from test_document_formats_late_result import retry_args
from test_document_formats_late_source_revocation import guarded_creator, start_guard, preserve_guards
from test_document_formats_retry import ENGINE, DATA, FONT, keep

pytestmark = pytest.mark.skipif(os.name != 'posix' or not all((ENGINE, DATA, FONT)),
    reason='real ordinary POSIX300s component, platform E/H cover their own supervisor')


@pytest.mark.parametrize('label', ['alpha', 'beta'])
def test_real_total_300_seconds_fails_without_publishing_the_parsed_intermediate(tmp_path, monkeypatch, label):
    c = guarded_creator(tmp_path, 'local', monkeypatch)
    control = c.server.root / 'total-time-control';control.mkdir()
    monkeypatch.setenv('SMM_008_TOTAL_TIME_CONTROL', str(control));c.env['SMM_008_TOTAL_TIME_CONTROL'] = str(control)
    with (c.server.hooks / 'sitecustomize.py').open('a', encoding='utf-8') as hook:
        hook.write('from document_formats_total_time_hook import install\ninstall()\n')
    try:
        c.start();items = []
        target = c.prepare(c.projects[0], 'time' + label, 'ready')
        old = c.full(target, 1);old_entry = deepcopy(c.entry(target))
        for group, status in enumerate(('ready', 'partial')):
            item = c.prepare(c.projects[group], 'tc' + label[0] + str(group), status)
            items.append((item, c.full(item, 1), deepcopy(c.entry(item))))
        revision = c.cli('processing-status')['config']['revision']
        c.cli('processing-configure', '--expected-revision', revision, '--ocr-executable', ENGINE,
              '--ocr-data-dir', DATA, '--languages', 'chi_sim+eng')
        unchanged = start_guard(c, [target, *(i for i, _, _ in items)])
        nonce = uuid4().hex
        (control / 'arm.json').write_text(json.dumps({'raw_sha256': sha(target['versions'][1][0]), 'nonce': nonce}), encoding='utf-8')
        child, _ = c.start_cli(*retry_args(target, old_entry['retry_target']))
        deadline = time.monotonic() + 15
        while not list(control.glob('parsed-start-*.json')):
            assert child.poll() is None and time.monotonic() < deadline
            time.sleep(.02)
        start_path, = list(control.glob('parsed-start-*.json'));marker = json.loads(start_path.read_bytes());token = marker['token']
        latest = c.entry(target)['latest_attempt']
        assert latest['attempt_id'] == token and latest['capture_id'] == old_entry['latest_attempt']['capture_id']
        assert marker['nonce'] == nonce and marker['raw_sha256'] == sha(target['versions'][1][0])
        assert marker['profile']['config_revision'] == revision + 1
        source_root = Path(__file__).resolve().parents[1]
        parser = source_root / 'src/smm_local/document_formats/word.py'
        assert Path(marker['parser_file']) == parser and marker['parser_sha256'] == sha(parser.read_bytes())
        controller, = [r for r in c.children if r['child'] is child]
        tree = process_tree(controller['stamp']);worker, = [p for p in tree if p['pid'] == marker['pid']]
        assert all(worker[k] == marker[k] for k in ('pid', 'created', 'argv', 'exe'))
        task = c.server.root / '.document-snapshots/tasks' / token
        state = json.loads((task / 'supervision.json').read_bytes())
        assert state['worker']['pid'] == marker['pid'] and state['worker']['created'] == marker['created']
        assert (state['seconds_limit'], state['rss_limit'], state['temp_limit']) == (300, 1024**3, 256*1024**2)
        assert state['gate_open'] and state['status'] == 'processing'
        observe('total-time-owned-enrolled', {'marker': marker, 'verified_tree': tree,
            'controller': controller['stamp'], 'supervision': state, 'source_root': str(source_root)})
        observations = set();deadline = time.monotonic() + 340
        while True:
            entry = c.entry(target);elapsed = time.monotonic() - marker['at']
            if entry['latest_attempt']['status'] == 'failed': break
            assert child.poll() is None and time.monotonic() < deadline
            phase = 'start' if elapsed >= 5 and 'start' not in observations else (
                'after-parse' if (control / ('actual-parse-' + token + '.json')).exists() and 'after-parse' not in observations else (
                'before-deadline' if elapsed >= 280 and 'before-deadline' not in observations else None))
            if phase:
                c.full(target, 1, reference=old['reference'])
                for item, saved, stable in items:
                    assert c.entry(item) == stable and c.full(item, 1, reference=saved['reference']) == saved
                assert unchanged();observations.add(phase)
                observe('real-total-time-during', {'phase': phase, 'elapsed': elapsed, 'entry': entry})
            time.sleep(.15)
        finished = time.monotonic();result = c.finish_cli(child, success=False)
        assert observations == {'start', 'after-parse', 'before-deadline'}
        assert '300' in entry['latest_attempt']['error'] and entry['latest_attempt']['status'] == 'failed'
        assert entry['published_snapshot'] == old_entry['published_snapshot'] and not entry['publication_pending']
        parsed = json.loads((control / ('actual-parse-' + token + '.json')).read_bytes())
        actual_bytes = gzip.decompress((control / (token + '-actual-unpublished-result.json.gz')).read_bytes())
        assert sha(actual_bytes) == parsed['result_sha256']
        actual = json.loads(actual_bytes)
        assert actual['raw_sha256'] == sha(target['versions'][1][0]) and actual['text'] == old['text']['text']
        assert actual['profile']['config_revision'] == revision + 1
        assert 159 <= parsed['at'] - marker['at'] < 200
        assert parsed['result_sha256'] != old_entry['published_snapshot']['result_sha256']
        events = [json.loads(line) for line in (control / 'stop-events.jsonl').read_bytes().splitlines()]
        stops = [e for e in events if e['token'] == token];assert stops
        first = min(e['at'] for e in stops)
        assert 295 <= first - marker['at'] <= 310
        supervised = [p for p in tree if p['pid'] != controller['stamp']['pid']]
        exit_observations = []
        for p in supervised:
            assert matching_process(p) is None
            exit_observations.append({'identity': p, 'at': time.monotonic(), 'same_process_present': False})
        assert not (task.parent / 'active.json').exists()
        cleanup = json.loads((task / 'cleanup.json').read_bytes())
        assert cleanup['token'] == token and cleanup['worker'] == state['worker'] and cleanup['stopped'] is True
        terminal_supervision = json.loads((task / 'supervision.json').read_bytes())
        assert terminal_supervision['status'] == 'failed' and not terminal_supervision.get('cleanup_error')
        assert '300' in terminal_supervision['error']
        assert not (task / 'result.json').exists()
        cleanup_confirmed = time.monotonic()
        assert 0 <= cleanup_confirmed - first <= 5
        c.full(target, 1, reference=old['reference'])
        for item, saved, stable in items: assert c.entry(item) == stable and c.full(item, 1, reference=saved['reference']) == saved
        assert unchanged()
        (control / 'arm.json').unlink()
        current_target = c.entry(target)['retry_target']
        recovered = c.cli(*retry_args(target, current_target))['latest_attempt']
        assert recovered['capture_id'] == current_target['capture_id'] and recovered['attempt_id'] != token
        c.published(target, recovered, 1, 2);c.full(target, 1)
        assert unchanged()
        for path in control.iterdir():
            if path.is_file(): keep('total-time/' + path.name, path.read_bytes())
        observe('real-total-time-complete', {'label': label, 'marker': marker, 'initial_supervision': state,
            'parse': parsed, 'termination': stops, 'detected_terminal_at': finished,
            'cleanup_confirmed_at': cleanup_confirmed, 'seconds_to_content_cleanup': cleanup_confirmed - first,
            'cleanup': cleanup, 'verified_tree': tree, 'exit_observations': exit_observations,
            'failed': entry, 'cli': result, 'recovered': recovered})
    finally:
        (control / 'abort').touch();preserve_guards(c);c.close()
