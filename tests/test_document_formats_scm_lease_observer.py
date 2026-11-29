"""SCM identity evidence keeps uncertainty and never credits another task."""
from pathlib import Path
import copy
import errno
import json
import sys
import time

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts/acceptance'))
import document_formats_live_json as live
from document_formats_scm_formats import sample_ocr_lease


def lease():
    return {'token': 'a' * 32, 'worker': {'pid': 120, 'created': 34.5},
            'controller': {'pid': 60, 'created': 12.5},
            'windows_job': {'atomic': True, 'worker_ticks': 135, 'controller_ticks': 136}, 'gate_open': True}


def sample(path, records, current=lambda: None, seconds=.2):
    return sample_ocr_lease(path, time.monotonic() + seconds, attempt_id='a' * 32,
                            worker={'pid': 120, 'created': 34.5, 'creation_filetime': 135},
                            service={'pid': 60, 'created': 12.5, 'creation_filetime': 136},
                            current=current, observe=records.append)


def test_missing_live_lease_then_complete_same_identity_preserves_failure(tmp_path, monkeypatch):
    path = tmp_path / 'active.json';path.write_text(json.dumps(lease()))
    native = live._read_bytes;calls = [];records = [];identities = []
    def read(target):
        calls.append(target)
        if len(calls) == 1:
            raise FileNotFoundError(errno.ENOENT, 'known missing-open control', str(target))
        return native(target)
    monkeypatch.setattr(live, '_read_bytes', read)
    actual = sample(path, records, current=lambda: identities.append(True))
    assert actual == lease() and len(calls) == 2 and len(identities) >= 3
    assert [r['status'] for r in records] == ['open_failed', 'read', 'lease_content']
    assert records[1]['attempts'][0]['type'] == 'FileNotFoundError'
    assert records[1]['attempts'][0]['filename'] == str(path)
    assert records[2]['lease'] == lease()


def test_initial_gate_reflection_keeps_one_deadline_and_full_snapshots(tmp_path, monkeypatch):
    path = tmp_path / 'active.json';records = [];calls = []
    pending = {**lease(), 'gate_open': False}
    def read(target):
        calls.append(target)
        return json.dumps(pending if len(calls) == 1 else lease()).encode()
    monkeypatch.setattr(live, '_read_bytes', read)
    assert sample(path, records) == lease() and len(calls) == 2
    assert [r['lease'] for r in records if r['status'] == 'lease_content'] == [pending, lease()]
    assert len([r for r in records if r['status'] == 'gate_pending']) == 1
    assert len({r['deadline'] for r in records if 'deadline' in r}) == 1


@pytest.mark.parametrize('kind', ['token', 'worker-pid', 'worker-created', 'controller-pid',
                                 'controller-created', 'worker-ticks', 'controller-ticks', 'job', 'gate-type', 'malformed'])
def test_invalid_complete_lease_cannot_retry_into_another_good_target(tmp_path, monkeypatch, kind):
    path = tmp_path / 'active.json';value = copy.deepcopy(lease());records = [];calls = []
    if kind == 'token':value['token'] = 'b' * 32
    elif kind == 'worker-pid':value['worker']['pid'] = 999
    elif kind == 'worker-created':value['worker']['created'] += 1
    elif kind == 'controller-pid':value['controller']['pid'] = 999
    elif kind == 'controller-created':value['controller']['created'] += 1
    elif kind == 'worker-ticks':value['windows_job']['worker_ticks'] += 1
    elif kind == 'controller-ticks':value['windows_job']['controller_ticks'] += 1
    elif kind == 'job':value['windows_job']['atomic'] = False
    elif kind == 'gate-type':value['gate_open'] = 0
    raw = b'{"token":' if kind == 'malformed' else json.dumps(value).encode()
    def read(target):
        calls.append(target)
        return raw if len(calls) == 1 else json.dumps(lease()).encode()
    monkeypatch.setattr(live, '_read_bytes', read)
    with pytest.raises(json.JSONDecodeError if kind == 'malformed' else AssertionError):
        sample(path, records)
    assert len(calls) == 1
    assert records[-1]['status'] == ('invalid_json' if kind == 'malformed' else 'lease_content')


@pytest.mark.parametrize('stage', [1, 2, 3])
def test_changed_enrolled_identity_never_receives_a_sample(tmp_path, stage):
    path = tmp_path / 'active.json';path.write_text(json.dumps(lease()))
    calls = [];records = []
    def current():
        calls.append(True)
        if len(calls) == stage:
            raise AssertionError('independent original OCR/worker/service identity changed')
    with pytest.raises(AssertionError, match='original OCR/worker/service identity changed'):
        sample(path, records, current=current)
    assert len(calls) == stage


@pytest.mark.parametrize('kind', ['missing', 'denied', 'gate'])
def test_persistent_unknown_lease_or_unopened_gate_is_not_accepted(tmp_path, monkeypatch, kind):
    path = tmp_path / 'active.json';records = []
    def read(target):
        if kind == 'missing':raise FileNotFoundError(errno.ENOENT, 'persistent missing', str(target))
        if kind == 'denied':raise PermissionError(errno.EACCES, 'persistent denial', str(target))
        return json.dumps({**lease(), 'gate_open': False}).encode()
    monkeypatch.setattr(live, '_read_bytes', read)
    with pytest.raises({'missing': FileNotFoundError, 'denied': PermissionError, 'gate': TimeoutError}[kind]):
        sample(path, records, seconds=.025)
    assert records
    assert any(r['status'] == ('gate_pending' if kind == 'gate' else 'open_failed') for r in records)


def test_evidence_write_delay_does_not_create_a_fresh_observation_budget(tmp_path):
    path = tmp_path / 'active.json';path.write_text(json.dumps(lease()));records = []
    def observe(value):
        records.append(value)
        if value['status'] == 'lease_content':time.sleep(.03)
    with pytest.raises(TimeoutError, match='evidence exceeded'):
        sample_ocr_lease(path, time.monotonic() + .02, attempt_id='a' * 32,
            worker={'pid': 120, 'created': 34.5, 'creation_filetime': 135},
            service={'pid': 60, 'created': 12.5, 'creation_filetime': 136},
            current=lambda: None, observe=observe)
    assert records[-1]['status'] == 'lease_content'


def run_real_monitor(tmp_path, monkeypatch, mode):
    """Exercise the real monitor, real lease reader and real RPC with OS models.

    No Windows execution is claimed: only native samples/process enumeration are
    replaced. Two distinct OCR targets prevent a correct first record masking
    failure of the second identity closure or of its errors/RPC delivery.
    """
    import psutil
    import document_formats_scm_formats as monitor
    aid = 'a' * 32
    engine = tmp_path / 'engine.exe';engine.write_bytes(b'nonexecutable test model')
    python = tmp_path / 'python.exe';python.write_bytes(b'nonexecutable test model')
    hub = tmp_path / 'hub';source = hub / '.document-snapshots/tasks' / aid / 'input.png'
    source.parent.mkdir(parents=True);source.write_bytes(b'no OCR execution')
    active = hub / '.document-snapshots/tasks/active.json';active.write_text(json.dumps(lease()))
    data = {
        60: {'pid': 60, 'created': 12.5, 'creation_filetime': 136, 'parent_pid': 1,
             'executable': str(python), 'argv': ['python', 'service'], 'sid': 'S-1-5-19', 'session_id': 0},
        120: {'pid': 120, 'created': 34.5, 'creation_filetime': 135, 'parent_pid': 60,
              'executable': str(python), 'argv': ['python', 'smm_hub._archive.document_worker', '--task-token', aid],
              'sid': 'S-1-5-19', 'session_id': 0},
    }
    for pid, created in [(240, 56.5), (241, 57.5)]:
        data[pid] = {'pid': pid, 'created': created, 'creation_filetime': 1000 + pid, 'parent_pid': 120,
            'executable': str(engine), 'argv': [str(engine), str(source), 'stdout', '--tessdata-dir', str(tmp_path),
            '-l', 'chi_sim+eng', 'tsv'], 'sid': 'S-1-5-19', 'session_id': 0, 'running': True}
    class Process:
        def __init__(self, pid): self.pid = pid
        def create_time(self): return data[self.pid]['created']
        def exe(self): return data[self.pid]['executable']
        def cmdline(self): return list(data[self.pid]['argv'])
        def ppid(self): return data[self.pid]['parent_pid']
        def is_running(self): return data[self.pid].get('running', True)
        def children(self, recursive):
            assert recursive and self.pid == 60
            return [Process(240), Process(241)]
        def parents(self): return [Process(60)]
    class Stop:
        calls = 0
        def wait(self, seconds):
            self.calls += 1
            assert seconds == .01
            return self.calls > 1
    probe = object.__new__(monitor.FormatsAdministrator)
    probe.materials = {'ocr_executable': str(engine)};probe.hub_state = hub
    probe.service_pid = 60;probe.sampled_service = copy.deepcopy(data[60]);probe.monitor_stop = Stop()
    probe.ocr_records = [];probe.ocr_errors = [];probe.ocr_live_reads = [];saved = []
    probe.save = lambda label, value: saved.append((label, copy.deepcopy(value)))
    monkeypatch.setattr(psutil, 'Process', Process)
    monkeypatch.setattr(monitor, 'sample_process', lambda process: copy.deepcopy(data[process.pid]))
    native = live._read_bytes;reads = [];changed = []
    def read(path):
        reads.append(path)
        if mode == 'transient' and len(reads) == 1:
            raise FileNotFoundError(errno.ENOENT, 'known full-monitor missing-open control', str(path))
        if mode == 'gate' and len(reads) == 1:
            return json.dumps({**lease(), 'gate_open': False}).encode()
        raw = native(path)
        if len(probe.ocr_records) == 1 and not changed:
            changed.append(True)
            if mode == 'worker-command': data[120]['argv'][-1] = 'b' * 32
            elif mode == 'worker-created': data[120]['created'] += 1
            elif mode == 'service-created': data[60]['creation_filetime'] += 1
            elif mode == 'ocr-created': data[241]['created'] += 1
            elif mode == 'exited': data[241]['running'] = False
        return raw
    monkeypatch.setattr(live, '_read_bytes', read)
    probe.monitor_ocr()
    response = probe.rpc({'operation': 'formats_ocr_observations'})
    assert set(response) == {'records', 'errors'}
    return response, saved, probe.ocr_live_reads


@pytest.mark.parametrize('mode', ['stable', 'transient', 'gate'])
def test_real_monitor_enrolls_both_targets_and_keeps_open_or_gate_uncertainty(tmp_path, monkeypatch, mode):
    result, saved, reads = run_real_monitor(tmp_path, monkeypatch, mode)
    assert result['errors'] == []
    assert [r['ocr']['pid'] for r in result['records']] == [240, 241]
    for record in result['records']:
        assert record['attempt_id'] == 'a' * 32 and record['worker']['pid'] == 120
        assert record['service']['pid'] == 60 and record['supervision'] == lease()
    assert any(label == 'actual-ocr-process-identities' for label, _ in saved)
    if mode != 'stable':
        expected = 'open_failed' if mode == 'transient' else 'gate_pending'
        assert any(r['status'] == expected and r['pid'] == 240 and r['attempt_id'] == 'a' * 32 for r in reads)


@pytest.mark.parametrize('mode,message', [('worker-command', 'worker command/AID changed'),
    ('worker-created', 'worker creation changed'), ('service-created', 'service kernel creation changed'),
    ('ocr-created', 'process creation changed')])
def test_real_monitor_current_closure_rejects_second_target_and_reports_rpc_error(tmp_path, monkeypatch, mode, message):
    result, saved, _ = run_real_monitor(tmp_path, monkeypatch, mode)
    assert [r['ocr']['pid'] for r in result['records']] == [240]
    assert len(result['errors']) == 1 and result['errors'][0]['pid'] == 241
    assert result['errors'][0]['type'] == 'AssertionError' and message in result['errors'][0]['error']
    assert any(label == 'ocr-observer-errors' and value[0]['pid'] == 241 for label, value in saved)


def test_real_monitor_never_credits_a_normally_exited_discovery_target(tmp_path, monkeypatch):
    result, _, _ = run_real_monitor(tmp_path, monkeypatch, 'exited')
    assert [r['ocr']['pid'] for r in result['records']] == [240] and result['errors'] == []
