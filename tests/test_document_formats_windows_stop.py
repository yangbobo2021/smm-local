"""Cleanup evidence rejects live/unknown identities and survives PID reuse."""
from pathlib import Path
import json
import os
import socket
import subprocess
import sys
import time

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts/acceptance'))
from document_formats_windows_stop import SNAPSHOT, owned_tree, wait_stopped


def row(pid, parent=0, created=10):
    return {'pid': pid, 'parent': parent, 'created': created,
            'name': 'controlled', 'exe': 'controlled', 'argv': 'controlled'}


def test_creation_order_excludes_stale_parent_pid_but_keeps_all_real_descendants():
    records = [row(1), row(2, 1, 11), row(3, 2, 12), row(4, 1, 9), row(5, 4, 13), row(0, 0, None)]
    assert [r['pid'] for r in owned_tree(records, 1)] == [1, 2, 3]
    with pytest.raises(AssertionError, match='child creation unavailable'):
        owned_tree([row(1), row(2, 1, None)], 1)
    for invalid in ([], [row(1), row(1)], [row(2)], [row(1, created=None)]):
        with pytest.raises(AssertionError):
            owned_tree(invalid, 1)


def test_live_identity_still_collects_live_port_and_cannot_pass():
    with socket.socket() as server:
        server.bind(('127.0.0.1', 0)); server.listen()
        saved = []
        with pytest.raises(AssertionError, match='Windows cleanup not confirmed'):
            wait_stopped([row(1)], lambda: [row(1)], [server.getsockname()], saved.append,
                         deadline=time.monotonic() + .05)
    assert saved and saved[0]
    assert all(r['processes'][0]['state'] == 'same' for r in saved[0])
    assert any(r['ports'][0]['listening'] is True for r in saved[0])
    assert all(r['ports'][0]['listening'] is not False for r in saved[0])
    for observation in saved[0]:
        if observation['ports'][0]['listening'] is None:
            assert observation['ports'][0]['error']['type'] == 'TimeoutError'


def test_confirmed_refused_port_and_exited_identity_complete_without_second_deadline():
    with socket.socket() as server:
        server.bind(('127.0.0.1', 0)); port = server.getsockname()
    saved = []
    result = wait_stopped([row(1)], lambda: [row(2)], [port], saved.append,
                          deadline=time.monotonic() + 15)
    assert result == saved[0] and len(result) == 1
    assert result[0]['processes'][0]['state'] == 'gone'
    assert result[0]['ports'][0]['listening'] is False


def test_unknown_snapshot_and_unknown_creation_never_prove_exit():
    def denied():
        raise PermissionError('controlled read denial')
    for reader in (denied, lambda: [], lambda: [row(1, created=None)], lambda: [row(1, created=9)]):
        saved = []
        with pytest.raises(AssertionError, match='Windows cleanup not confirmed'):
            wait_stopped([row(1)], reader, [], saved.append, deadline=time.monotonic() + .05)
        assert saved[0] and all(r['snapshot_error'] or r['processes'][0]['state'] == 'unknown' for r in saved[0])


def test_identity_reuse_is_recorded_and_original_deadline_is_not_reset():
    saved = []
    result = wait_stopped([row(1)], lambda: [row(1, created=11)], [], saved.append,
                          deadline=time.monotonic() + 1)
    assert result == saved[0] and result[0]['processes'][0]['state'] == 'reused'
    assert result[0]['processes'][0]['actual']['created'] == 11
    with pytest.raises(AssertionError, match='deadline exceeded'):
        wait_stopped([row(1)], lambda: [row(2)], [], lambda result: None, deadline=time.monotonic() - 1)


def test_receiver_cleanup_retains_primary_and_records_separate_secondary_error():
    from document_formats_cross_os import cleanup_receiver
    class Probe:
        def __init__(self): self.saved = []
        def cleanup(self): raise RuntimeError('controlled cleanup failure')
        def save(self, label, value): self.saved.append((label, value))
    probe = Probe()
    with pytest.raises(ValueError, match='controlled business failure'):
        try:
            raise ValueError('controlled business failure')
        finally:
            cleanup_receiver(probe)
    assert probe.saved[0][0] == 'cleanup-failure'
    assert probe.saved[0][1]['primary_exception'] == 'ValueError: controlled business failure'
    assert 'controlled cleanup failure' in probe.saved[0][1]['traceback']
    probe = Probe()
    with pytest.raises(RuntimeError, match='controlled cleanup failure'):
        cleanup_receiver(probe)
    assert probe.saved[0][1]['primary_exception'] is None
    class BrokenEvidence(Probe):
        def save(self, label, value): raise OSError('controlled persistence failure')
    with pytest.raises(ValueError, match='controlled primary') as caught:
        try:
            raise ValueError('controlled primary')
        finally:
            cleanup_receiver(BrokenEvidence())
    assert any('controlled persistence failure' in note and 'controlled cleanup failure' in note
               for note in caught.value.__notes__)
    with pytest.raises(RuntimeError, match='controlled cleanup failure') as caught:
        cleanup_receiver(BrokenEvidence())
    assert any('controlled persistence failure' in note for note in caught.value.__notes__)


def test_port_errors_and_timeouts_remain_unknown_and_preserve_whole_round(monkeypatch):
    import errno
    from types import SimpleNamespace
    import document_formats_windows_stop as observer
    class Socket:
        def __enter__(self): return self
        def __exit__(self, *args): pass
        def settimeout(self, value): assert 0 < value <= 1
        def connect_ex(self, target):
            if target[1] == 1: raise PermissionError('controlled socket denial')
            return errno.ETIMEDOUT
    monkeypatch.setattr(observer, 'socket', SimpleNamespace(socket=Socket))
    saved = []
    with pytest.raises(AssertionError, match='Windows cleanup not confirmed'):
        wait_stopped([row(1)], lambda: [row(2)], [('127.0.0.1', 1), ('127.0.0.1', 2)],
                     saved.append, deadline=time.monotonic() + .02)
    assert saved[0] and saved[0][0]['processes'][0]['state'] == 'gone'
    assert len(saved[0][0]['ports']) == 2
    assert all(p['listening'] is None for p in saved[0][0]['ports'])
    assert saved[0][0]['ports'][0]['error']['type'] == 'PermissionError'
    assert saved[0][0]['ports'][1]['connect_ex'] == errno.ETIMEDOUT


def test_exited_launcher_still_checks_enrolled_children_and_retains_failed_ownership(monkeypatch):
    from types import SimpleNamespace
    import hub_documents_platform as controller
    import document_formats_windows_stop as observer
    probe = object.__new__(controller.Probe)
    process = SimpleNamespace(pid=1, poll=lambda: 0, wait=lambda timeout: 0, returncode=0)
    probe.processes = {'hub': process}
    probe.windows_process_members = {'hub': [row(1), row(2, 1, 11)]}
    probe.ports = {'hub': 9}
    probe.save = lambda *args: None
    observed = []
    def rejected(members, reader, ports, save, *, deadline):
        observed.extend(members)
        assert 0 < deadline - time.monotonic() <= 15
        raise AssertionError('controlled live enrolled child')
    monkeypatch.setattr(controller, 'os', SimpleNamespace(name='nt'))
    monkeypatch.setattr(observer, 'wait_stopped', rejected)
    with pytest.raises(AssertionError, match='controlled live enrolled child'):
        probe.stop('hub')
    assert observed == [row(1), row(2, 1, 11)]
    assert probe.processes['hub'] is process and len(probe.windows_process_members['hub']) == 2


def test_snapshot_receives_only_original_remaining_budget(monkeypatch):
    from types import SimpleNamespace
    import hub_documents_platform as controller
    probe = object.__new__(controller.Probe)
    calls = []
    probe.run = lambda *args, **kwargs: calls.append(kwargs) or '[{"pid": 1, "parent": 0, "created": 10}]'
    monkeypatch.setattr(controller, 'time', SimpleNamespace(monotonic=lambda: 100))
    assert probe.windows_snapshot('hub', 100.25)[0]['pid'] == 1
    assert calls[0]['timeout'] == .25
    with pytest.raises(AssertionError, match='deadline exhausted'):
        probe.windows_snapshot('hub', 99)
    assert len(calls) == 1


def test_port_attempt_uses_existing_remaining_budget_without_one_second_restart(monkeypatch):
    import errno
    from types import SimpleNamespace
    import document_formats_windows_stop as observer
    budgets = []
    class Socket:
        def __enter__(self): return self
        def __exit__(self, *args): pass
        def settimeout(self, value): budgets.append(value)
        def connect_ex(self, target): return errno.ECONNREFUSED
    monkeypatch.setattr(observer, 'socket', SimpleNamespace(socket=Socket))
    monkeypatch.setattr(observer, 'time', SimpleNamespace(monotonic=lambda: 100))
    result = observer.port_state([('127.0.0.1', 1)], 115)
    assert budgets == [15] and result[0]['listening'] is False


@pytest.mark.skipif(os.name != 'nt', reason='Actual Windows CIM/standard process identities')
def test_actual_windows_cim_enrolls_child_and_confirms_real_exit():
    def snapshot():
        raw = subprocess.check_output(['powershell.exe', '-NoProfile', '-Command', SNAPSHOT], timeout=15)
        return json.loads(raw.decode('utf-8-sig'))
    child = subprocess.Popen([getattr(sys, '_base_executable', sys.executable), '-I', '-c', 'import time;time.sleep(30)'])
    try:
        identities = owned_tree(snapshot(), child.pid)
        assert identities[0]['pid'] == child.pid and identities[0]['created'] > 0
        assert all(i['name'] and i['exe'] and i['argv'] for i in identities)
        child.terminate(); child.wait(timeout=10)
        saved = []
        result = wait_stopped(identities, snapshot, [], saved.append, deadline=time.monotonic() + 15)
        assert result == saved[0] and all(r['state'] in {'gone', 'reused'} for r in result[-1]['processes'])
    finally:
        if child.poll() is None:
            child.kill()
        child.wait(timeout=10)
