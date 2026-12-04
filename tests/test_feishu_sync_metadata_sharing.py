"""Maintenance metadata survives brief Windows denial without hiding real errors."""
from types import SimpleNamespace
from pathlib import Path
import json

import pytest

from smm_local import archive_protocol as protocol
from smm_local.archive_access import maintenance_root, save_state, state_for


def windows(monkeypatch):
    original=protocol.os
    class Windows:
        name='nt'
        def __getattr__(self,key):return getattr(original,key)
    monkeypatch.setattr(protocol,'os',Windows())
    clock={'now':0.0}
    monkeypatch.setattr(protocol,'time',SimpleNamespace(monotonic=lambda:clock['now'],sleep=lambda delay:clock.update(now=clock['now']+delay)))
    return clock


def test_transient_metadata_read_reopens_complete_file(tmp_path,monkeypatch):
    db=tmp_path/'archive.sqlite3';save_state(db,{'id':'st_fixture','phase':'finished'})
    windows(monkeypatch);target=maintenance_root(db)/'state.json';read=Path.read_text;calls=[]
    def briefly_denied(path,*args,**kwargs):
        if path==target:
            calls.append(1)
            if len(calls)<=2:raise PermissionError(13,'synthetic sharing denial')
        return read(path,*args,**kwargs)
    monkeypatch.setattr(Path,'read_text',briefly_denied)
    assert state_for(db)=={'id':'st_fixture','phase':'finished'} and len(calls)==3


def test_transient_metadata_replace_keeps_atomic_content(tmp_path,monkeypatch):
    db=tmp_path/'archive.sqlite3';save_state(db,{'id':'st_fixture','phase':'preparing'})
    windows(monkeypatch);replace=protocol.os.replace;target=maintenance_root(db)/'state.json';calls=[]
    def briefly_denied(source,destination):
        if destination==target:
            calls.append(1)
            if len(calls)<=2:raise PermissionError(13,'synthetic sharing denial')
        return replace(source,destination)
    monkeypatch.setattr(protocol.os,'replace',briefly_denied,raising=False)
    save_state(db,{'id':'st_fixture','phase':'finished'})
    assert state_for(db)=={'id':'st_fixture','phase':'finished'} and len(calls)==3
    assert not list(target.parent.glob('state.json.*'))


@pytest.mark.parametrize('operation',['read','write'])
def test_persistent_denial_is_bounded_and_preserves_previous_state(tmp_path,monkeypatch,operation):
    db=tmp_path/'archive.sqlite3';save_state(db,{'id':'st_fixture','phase':'preparing'})
    target=maintenance_root(db)/'state.json';before=target.read_bytes();clock=windows(monkeypatch)
    def denied(*args,**kwargs):raise PermissionError(13,'persistent synthetic denial')
    if operation=='read':monkeypatch.setattr(Path,'read_text',denied)
    else:monkeypatch.setattr(protocol.os,'replace',denied,raising=False)
    with pytest.raises(PermissionError):
        if operation=='read':state_for(db)
        else:save_state(db,{'id':'st_fixture','phase':'finished'})
    assert 0<=clock['now']<=1.1
    assert target.read_bytes()==before
    assert not list(target.parent.glob('state.json.*'))


def test_malformed_metadata_is_not_retried(tmp_path,monkeypatch):
    db=tmp_path/'archive.sqlite3';root=maintenance_root(db);root.mkdir();(root/'state.json').write_text('{broken')
    clock=windows(monkeypatch)
    with pytest.raises(json.JSONDecodeError):state_for(db)
    assert clock['now']==0
