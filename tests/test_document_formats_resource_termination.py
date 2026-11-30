"""Unchanged real tree-RSS/temp limits, exact owned cleanup and serialized controllers."""
from copy import deepcopy
import json
import os
from pathlib import Path
import shutil
import time
from threading import Event, Thread
from uuid import uuid4

import psutil
import pytest

from document_helpers import observe
from document_formats_late_result import sha
from document_formats_platform import process_tree, matching_process, terminate_verified
from test_document_formats_late_result import retry_args
from test_document_formats_late_source_revocation import guarded_creator, start_guard, preserve_guards
from test_document_formats_retry import ENGINE, DATA, FONT, keep

pytestmark = pytest.mark.skipif(os.name != 'posix' or not all((ENGINE, DATA, FONT)),
    reason='ordinary POSIX resource component; native E/H cover their supervisor wiring')


def wait_file(path, seconds=15):
    until = time.monotonic() + seconds
    while not path.exists():
        assert time.monotonic() < until, str(path);time.sleep(.005)
    return json.loads(path.read_bytes())


def records(path): return [json.loads(line) for line in path.read_bytes().splitlines()] if path.exists() else []


@pytest.mark.parametrize('label', ['alpha', 'beta'])
@pytest.mark.parametrize('mode', ['temp', 'rss'])
def test_real_resource_limit_fails_only_its_task_and_recovers_the_slot(tmp_path, monkeypatch, label, mode):
    if mode == 'rss' and psutil.virtual_memory().available < 4 * 1024**3:
        pytest.skip('RSS safety preflight requires4GiB available; no acceptance claim')
    if mode == 'temp' and shutil.disk_usage(tmp_path).free < 1024**3:
        pytest.skip('temporary-file safety preflight requires1GiB free; no acceptance claim')
    c = guarded_creator(tmp_path, 'local', monkeypatch)
    control = c.server.root / 'resource-control';control.mkdir()
    monkeypatch.setenv('SMM_008_RESOURCE_CONTROL', str(control));c.env['SMM_008_RESOURCE_CONTROL'] = str(control)
    with (c.server.hooks / 'sitecustomize.py').open('a', encoding='utf-8') as hook:
        hook.write('from document_formats_resource_load_hook import install\ninstall()\n')
    safety_abort = None
    monitor_stop = None;monitor_thread = None
    try:
        c.start();target = c.prepare(c.projects[0], 'r' + label, 'ready')
        saved = c.full(target, 1);initial = deepcopy(c.entry(target))
        controls = []
        for group, status in enumerate(('ready', 'partial')):
            item = c.prepare(c.projects[group], 'rc' + label[0] + str(group), status)
            controls.append((item, c.full(item, 1), deepcopy(c.entry(item))))
        unchanged = start_guard(c, [target, *(i for i, _, _ in controls)])
        nonce = uuid4().hex
        (control / 'arm.json').write_text(json.dumps({'mode': mode, 'nonce': nonce,
            'raw_sha256': sha(target['versions'][1][0])}), encoding='utf-8')
        child, controller_stamp = c.start_cli(*retry_args(target, initial['retry_target']))
        latest = c.wait(lambda: (a if (a := c.entry(target)['latest_attempt'])['attempt_id'] != initial['latest_attempt']['attempt_id'] else None), 'new resource attempt did not start')
        token = latest['attempt_id'];marker = wait_file(control / ('prepared-' + token + '.json'))
        assert marker['nonce'] == nonce and marker['raw_sha256'] == sha(target['versions'][1][0])
        assert marker['token'] == token and marker['mode'] == mode
        root = Path(__file__).resolve().parents[1];parser = root / 'src/smm_local/document_formats/word.py'
        assert Path(marker['parser_file']) == parser and marker['parser_sha256'] == sha(parser.read_bytes())
        tree = process_tree(controller_stamp);worker, = [p for p in tree if p['pid'] == marker['pid']]
        assert all(worker[k] == marker[k] for k in ('pid', 'created', 'argv', 'exe'))
        (control / 'target-identity.json').write_text(json.dumps({**worker, 'token': token}), encoding='utf-8')
        supervised = [p for p in tree if p['pid'] != controller_stamp['pid']]
        task = Path(marker['cwd']);assert task == c.server.root / '.document-snapshots/tasks' / token
        supervision = json.loads((task / 'supervision.json').read_bytes())
        assert supervision['gate_open'] and supervision['worker']['pid'] == marker['pid']
        assert (supervision['rss_limit'], supervision['temp_limit'], supervision['seconds_limit']) == (1024**3, 256*1024**2, 300)
        observe('resource-owned-enrollment', {'mode': mode, 'marker': marker, 'verified_tree': tree, 'supervision': supervision,
            'available_memory': psutil.virtual_memory().available, 'free_disk': shutil.disk_usage(task).free})
        c.full(target, 1, reference=saved['reference'])
        for item, old_control, stable in controls: c.full(item, 1, reference=old_control['reference'])
        assert unchanged()
        other_child = None;other = None;equal_samples = [];rss_samples = []
        if mode == 'temp':
            payload = task / 'resource-owned-regular.bin';payload.touch()
            def inventory():
                return [{'path': str(p.relative_to(task)), 'bytes': p.stat().st_size}
                        for p in task.rglob('*') if p.is_file() and not p.is_symlink()]
            before = inventory();size = 256*1024**2 - sum(p['bytes'] for p in before)
            assert size > 0
            with payload.open('r+b') as f: f.truncate(size)
            until = time.monotonic() + 3
            while time.monotonic() < until:
                equal_samples = [r for r in records(control / 'temporary-samples.jsonl') if r['token'] == token
                    and r['actual_used'] == 256*1024**2 and r['inventory_error'] is None
                    and sum(v['bytes'] for v in r['inventory']) == r['actual_used']]
                if len(equal_samples) >= 3: break
                assert c.entry(target)['latest_attempt']['status'] == 'processing';time.sleep(.01)
            assert len(equal_samples) >= 3
            physical = payload.stat();assert physical.st_size == size
            # This witnesses the declared regular-file logical size, not an
            # ENOSPC/allocated-block claim. All exact accounting is independent.
            other = controls[0][0];old_other = deepcopy(c.entry(other))
            other_child, other_stamp = c.start_cli(*retry_args(other, old_other['retry_target']))
            pending = c.wait(lambda: (a if (a := c.entry(other)['latest_attempt'])['attempt_id'] != old_other['latest_attempt']['attempt_id'] else None), 'independent second controller did not submit its new AID')
            assert pending['status'] in {'pending', 'processing'}
            active = json.loads((task.parent / 'active.json').read_bytes());assert active['token'] == token
            trees = [process_tree(controller_stamp), process_tree(other_stamp)]
            content = [p for tr in trees for p in tr if '--task-token' in p['argv']
                and any(str(a).endswith('.document_worker') for a in p['argv'])]
            assert len(content) == 1 and content[0]['pid'] == marker['pid']
            c.full(target, 1, reference=saved['reference'])
            for item, old_control, stable in controls: c.full(item, 1, reference=old_control['reference'])
            assert unchanged()
            observe('resource-temp-exact-boundary-and-slot', {'equal_samples': equal_samples, 'inventory': inventory(),
                'payload_bytes': physical.st_size, 'payload_allocated': physical.st_blocks*512,
                'free_disk': shutil.disk_usage(task).free, 'active': active, 'controller_trees': trees,
                'second_pending': pending})
            with payload.open('r+b') as f: f.truncate(size + 1)
        else:
            helpers = [wait_file(control / ('helper-' + token + '-' + str(i) + '.json')) for i in (0, 1)]
            assert len({(p['pid'], p['created']) for p in helpers}) == 2
            own = {p['pid']: p for p in tree}
            for helper in helpers:
                assert helper['pid'] in own and helper['parent_pid'] == marker['pid']
                assert all(helper[k] == own[helper['pid']][k] for k in ('pid', 'created', 'argv', 'exe'))
            # Register the already live helpers before allowing actual memory
            # load; the production monitor also has time to observe them.
            until = time.monotonic() + 3
            while True:
                seen = json.loads((task.parent / 'active.json').read_bytes())
                assert seen['token'] == token and seen['worker']['pid'] == marker['pid']
                if {h['pid'] for h in helpers}.issubset({p['pid'] for p in seen['children']}): break
                assert time.monotonic() < until;time.sleep(.01)
            monitor_stop = Event();monitor_done = Event();monitor_errors = []
            def protect():
                nonlocal safety_abort
                until = time.monotonic() + 20
                try:
                    while not monitor_stop.is_set():
                        values = [];gone = False
                        try:
                            p = psutil.Process(marker['pid'])
                            assert p.create_time() == marker['created']
                            for member in [p, *p.children(recursive=True)]:
                                values.append({'pid': member.pid, 'created': member.create_time(), 'rss': member.memory_info().rss})
                        except (psutil.NoSuchProcess, psutil.ZombieProcess): gone = True
                        available = psutil.virtual_memory().available;total = sum(p['rss'] for p in values)
                        rss_samples.append({'at': time.monotonic(), 'processes': values, 'total_rss': total, 'available': available})
                        if available < 2*1024**3 or total > 1.25*1024**3 or len(values) > 3 or time.monotonic() >= until:
                            safety_abort = 'independent bounded-load safety guard'
                            (control / 'abort').touch()
                            terminate_verified(process_tree(controller_stamp), owner=child)
                            break
                        if gone: break
                        monitor_stop.wait(.005)
                except BaseException as error:
                    monitor_errors.append({'type': type(error).__name__, 'message': str(error)})
                    safety_abort = 'independent load observer failed';(control / 'abort').touch()
                    terminate_verified(process_tree(controller_stamp), owner=child)
                finally: monitor_done.set()
            monitor_thread = Thread(target=protect);monitor_thread.start()
            (control / ('load-' + token)).touch()
            c.wait(lambda: c.entry(target)['latest_attempt']['status'] == 'failed' or monitor_done.is_set(), 'resource load did not terminate within the safety observation')
            monitor_stop.set();monitor_thread.join(timeout=3);assert not monitor_thread.is_alive()
            assert not monitor_errors, monitor_errors
            assert safety_abort is None, {'safety_abort': safety_abort, 'samples': rss_samples}
            assert any(1024**3 < s['total_rss'] <= 1.25*1024**3 and len(s['processes']) == 3
                       and all(p['rss'] < 1024**3 for p in s['processes']) for s in rss_samples)
        final = c.wait(lambda: (e if (e := c.entry(target))['latest_attempt']['status'] == 'failed' else None), 'actual resource budget did not fail its attempt')
        c.finish_cli(child, success=False)
        stops = [r for r in records(control / 'stop-events.jsonl') if r['token'] == token];assert stops
        first = min(r['at'] for r in stops)
        assert ('256MiB' if mode == 'temp' else '1GiB') in final['latest_attempt']['error']
        assert final['published_snapshot'] == initial['published_snapshot'] and not final['publication_pending']
        exits = []
        for p in supervised:
            assert matching_process(p) is None;exits.append({'identity': p, 'at': time.monotonic(), 'present': False})
        cleanup = json.loads((task / 'cleanup.json').read_bytes())
        terminal = json.loads((task / 'supervision.json').read_bytes())
        assert cleanup['token'] == token and cleanup['worker'] == supervision['worker'] and cleanup['stopped'] is True
        assert terminal['status'] == 'failed' and not terminal.get('cleanup_error')
        assert not (task / 'resource-owned-regular.bin').exists() and not (task / 'result.json').exists()
        active_path = task.parent / 'active.json'
        if active_path.exists():
            active_after = json.loads(active_path.read_bytes())
            assert mode == 'temp' and active_after['token'] == pending['attempt_id'] != token
        finished = time.monotonic();assert 0 <= finished - first <= 5
        if mode == 'temp':
            assert any(r['token'] == token and r['actual_used'] == 256*1024**2 + 1
                and r['inventory_error'] is None and sum(p['bytes'] for p in r['inventory']) == r['actual_used']
                for r in records(control / 'temporary-samples.jsonl'))
        if mode == 'rss': assert terminal['peak_rss'] > 1024**3
        if other_child is not None:
            recovered = c.finish_cli(other_child, success=True)['latest_attempt']
            assert recovered['attempt_id'] == pending['attempt_id']
            entry = wait_file(control / ('parser-entry-' + pending['attempt_id'] + '.json'))
            assert entry['at'] >= first and entry['actual_lease']['token'] == pending['attempt_id']
            spawn = wait_file(control / ('spawn-before-' + pending['attempt_id'] + '.json'))
            assert spawn['controller_pid'] == other_stamp['pid'] and spawn['controller_created'] == other_stamp['created']
            assert spawn['previous_same_process_alive'] is False and spawn['observation_error'] is None
            c.published(other, recovered, 1, 1)
        for item, saved_control, stable in controls: c.full(item, 1, reference=saved_control['reference'])
        c.full(target, 1, reference=saved['reference']);assert unchanged()
        (control / 'arm.json').unlink()
        retry = c.entry(target)['retry_target'];result = c.cli(*retry_args(target, retry))['latest_attempt']
        assert result['capture_id'] == retry['capture_id'] and result['attempt_id'] != token
        c.published(target, result, 1, 1);c.full(target, 1, reference=saved['reference']);assert unchanged()
        assert not (task.parent / 'active.json').exists()
        for path in control.iterdir():
            if path.is_file():keep('resources/' + path.name, path.read_bytes())
        observe('real-resource-termination-complete', {'label': label, 'mode': mode, 'marker': marker,
            'verified_tree': tree, 'exit_observations': exits, 'stop_events': stops, 'cleanup_confirmed': finished,
            'seconds_to_cleanup': finished-first, 'failed': final, 'supervision': terminal, 'cleanup': cleanup,
            'rss_samples': rss_samples, 'equal_samples': equal_samples, 'retry': result})
    finally:
        if monitor_stop is not None: monitor_stop.set()
        if monitor_thread is not None: monitor_thread.join(timeout=3)
        (control / 'abort').touch();preserve_guards(c);c.close()
