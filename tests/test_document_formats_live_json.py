"""Live observation retries only open uncertainty, never malformed identity."""
import errno
import json
import os
from pathlib import Path
import sys
import time

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts/acceptance'))
import document_formats_live_json as live_json
from document_formats_live_json import read_live_json
from document_helpers import observe


@pytest.mark.skipif(os.name!='nt',reason='requires real Windows share-mode semantics')
def test_windows_shared_observer_does_not_block_real_atomic_replacement(tmp_path):
    from smm_local.document_protocol import atomic_json
    path=tmp_path/'active.json';old={'token':'owned-aid','generation':1};new={'token':'owned-aid','generation':2}
    atomic_json(path,old,shared_readers=True);old_raw=path.read_bytes()
    with path.open('rb') as ordinary:
        with pytest.raises(PermissionError) as blocked:atomic_json(path,new)
        with pytest.raises(PermissionError):atomic_json(path,new,shared_readers=True)
        assert ordinary.read()==old_raw and path.read_bytes()==old_raw
    with live_json.observation_file(path) as shared:
        atomic_json(path,new,shared_readers=True)
        assert shared.read()==old_raw and json.loads(path.read_bytes())==new
    records=[]
    assert read_live_json(path,time.monotonic()+1,observe=records.append,current=lambda:None)==new
    assert records[-1]['status']=='read'
    observe('windows-live-reader-share-mode-control',{'ordinary_replace_error':str(blocked.value),
        'winerror':blocked.value.winerror,'shared_old_snapshot':old,'current_new_snapshot':new,'observations':records})


@pytest.mark.skipif(os.name!='nt',reason='requires real Windows deny-read handle')
def test_windows_shared_observer_cannot_bypass_persistent_read_denial(tmp_path):
    import ctypes
    from ctypes import wintypes
    path=tmp_path/'active.json';path.write_bytes(b'{"token":"owned-aid"}')
    kernel=ctypes.WinDLL('kernel32',use_last_error=True);create=kernel.CreateFileW
    create.argtypes=[wintypes.LPCWSTR,wintypes.DWORD,wintypes.DWORD,wintypes.LPVOID,wintypes.DWORD,wintypes.DWORD,wintypes.HANDLE];create.restype=wintypes.HANDLE
    close=kernel.CloseHandle;close.argtypes=[wintypes.HANDLE];close.restype=wintypes.BOOL
    handle=create(str(path),0x80000000,0,None,3,0x80,None)
    assert handle!=wintypes.HANDLE(-1).value
    records=[]
    try:
        with pytest.raises(PermissionError):read_live_json(path,time.monotonic()+.025,observe=records.append,current=lambda:None)
        assert records and all(r['status']=='open_failed' for r in records)
        assert all(attempt['winerror']==32 for attempt in records[-1]['attempts'])
    finally:assert close(handle)
    assert read_live_json(path,time.monotonic()+1,observe=records.append,current=lambda:None)=={'token':'owned-aid'}
    observe('windows-live-reader-persistent-denial-control',records)


def test_open_uncertainty_is_preserved_before_real_json_success(tmp_path, monkeypatch):
    path = tmp_path / 'active.json';path.write_bytes(b'{"token":"owned-aid"}\n')
    native = live_json._read_bytes;calls = [];records = [];current_calls = []
    def read(target):
        if target == path:
            calls.append(target)
            if len(calls) == 1: raise PermissionError(errno.EACCES, 'actual denial control', str(path))
            if len(calls) == 2: raise FileNotFoundError(errno.ENOENT, 'replacement gap control', str(path))
        return native(target)
    monkeypatch.setattr(live_json, '_read_bytes', read)
    result = read_live_json(path, time.monotonic() + 1, observe=records.append,
                            current=lambda: current_calls.append(True))
    assert result == {'token': 'owned-aid'} and len(calls) == 3 and len(current_calls) == 4
    assert [x['status'] for x in records] == ['open_failed', 'open_failed', 'read']
    assert [x['type'] for x in records[-1]['attempts']] == ['PermissionError', 'FileNotFoundError']
    assert [x['errno'] for x in records[-1]['attempts']] == [errno.EACCES, errno.ENOENT]
    assert all(x['filename'] == str(path) for x in records[-1]['attempts'])
    assert records[-1]['bytes'] == path.stat().st_size
    observe('live-json-open-uncertainty-control', records)


@pytest.mark.parametrize('kind', ['permission', 'missing', 'malformed', 'identity', 'late'])
def test_persistent_or_invalid_observation_cannot_pass(tmp_path, monkeypatch, kind):
    path = tmp_path / 'active.json';path.write_text('{"token":"owned-aid"}')
    native = live_json._read_bytes;records = [];calls = []
    def read(target):
        calls.append(True)
        if kind == 'permission': raise PermissionError(errno.EACCES, 'persistent denial control', str(path))
        if kind == 'missing': raise FileNotFoundError(errno.ENOENT, 'persistent missing control', str(path))
        if kind == 'late': time.sleep(.04)
        return native(target)
    monkeypatch.setattr(live_json, '_read_bytes', read)
    if kind == 'malformed': path.write_bytes(b'{"token":')
    def current():
        if kind == 'identity': raise AssertionError('enrolled process creation changed')
    error = {'permission': PermissionError, 'missing': FileNotFoundError,
             'malformed': json.JSONDecodeError, 'identity': AssertionError, 'late': TimeoutError}[kind]
    with pytest.raises(error):
        read_live_json(path, time.monotonic() + .025, observe=records.append, current=current)
    if kind == 'identity': assert calls == [] and records == []
    elif kind == 'malformed': assert len(calls) == 1 and records[-1]['status'] == 'invalid_json'
    elif kind == 'late': assert len(calls) == 1 and records[-1]['status'] == 'deadline_exceeded'
    else:
        assert records and all(r['status'] == 'open_failed' for r in records)
        assert all(r['attempts'] for r in records)
    observe('live-json-negative-' + kind, {'records': records, 'read_calls': len(calls)})


def test_successful_read_cannot_pass_after_evidence_save_exceeds_deadline(tmp_path):
    path = tmp_path / 'active.json';path.write_text('{"token":"owned-aid"}')
    records = []
    def save(value):
        records.append(value);time.sleep(.04)
    with pytest.raises(TimeoutError, match='evidence exceeded'):
        read_live_json(path, time.monotonic() + .025, observe=save, current=lambda: None)
    assert len(records) == 1 and records[0]['status'] == 'read'
    observe('live-json-evidence-deadline-negative', records)
