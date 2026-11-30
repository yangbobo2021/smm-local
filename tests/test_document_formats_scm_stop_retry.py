"""Controlled RPC identities; these method controls do not certify SCM."""
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
import sys
import os
import socket
import psutil
import pytest
from document_helpers import observe

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts/acceptance'))
import document_formats_scm_native as native


@pytest.fixture
def world(monkeypatch):
    assert psutil.Process(None).pid==os.getpid()
    w=SimpleNamespace(alive={101,202},times={101:11.,202:22.,303:33.,404:44.,909:99.},
        denied=set(),children_denied=False,calls=[],saved=[],lookups=[],action=None)
    with socket.socket() as closed:
        closed.bind(('127.0.0.1',0));port=closed.getsockname()[1]
    class Process:
        def __init__(self,pid):self.pid=pid
        def is_running(self):return self.pid==909 or self.pid in w.alive
        def create_time(self):return w.times[self.pid]
        def status(self):return psutil.STATUS_RUNNING
        def children(self,recursive):
            assert recursive is True
            if w.children_denied:raise psutil.AccessDenied(self.pid)
            if self.pid==909:return []
            child=202 if self.pid==101 else 404
            return [lookup(child)] if child in w.alive else []
    def lookup(pid):
        w.lookups.append(pid)
        if pid is None:pid=909  # Real psutil Process(None) selects the caller.
        if pid==909:return Process(pid)
        if pid in w.denied:raise psutil.AccessDenied(pid)
        if pid not in w.alive:raise psutil.NoSuchProcess(pid)
        return Process(pid)
    owner=object.__new__(native.NativeAdministrator);owner.service_pid=101;owner.service_events=[];owner.ports={'hub':port}
    owner.save=lambda name,value:w.saved.append({'name':name,'value':deepcopy(value)})
    def cli(role,*args):
        assert (role,args)==('hub',('disable',))
        w.calls.append({'operation':'disable'})
        if w.action is not None:w.action()
    owner.cli=cli
    def backend(_self,request):
        # Execute the genuine parent transition, including service_pid=None.
        return native.scm.Administrator.rpc(_self,request)
    import hub_documents_checks as checks
    original_alive=checks.process_alive
    def process_alive(pid):
        if type(pid) is not int:return original_alive(pid)  # Actual None rejection.
        return pid==909 or pid in w.alive
    monkeypatch.setattr(checks,'process_alive',process_alive)
    clock=SimpleNamespace(value=0)
    def tick():clock.value+=4;return clock.value
    monkeypatch.setattr(psutil,'Process',lookup)
    monkeypatch.setattr(native.FormatsAdministrator,'rpc',backend)
    monkeypatch.setattr(native,'time',SimpleNamespace(monotonic=tick,sleep=lambda _seconds:None))
    w.rpc=lambda:owner.rpc({'operation':'disable'});w.owner=owner
    try:yield w
    finally:observe('scm-stop-retry-method-control',{'calls':w.calls,'alive':sorted(w.alive),
        'saved':w.saved,'lookups':w.lookups,'scope':'Synthetic identity/RPC controls, not actual OS/SCM or SMM content acceptance'})


def test_live_tree_is_preserved_then_verified_gone(world):
    world.action=lambda:world.alive.clear()
    value=world.rpc()
    assert value['actual_tree']==[{'pid':101,'created':11.},{'pid':202,'created':22.}]
    assert value['all_gone'] is True and len(world.calls)==1


def test_initial_unknown_absent_root_is_not_fabricated_as_verified(world):
    world.alive.clear()
    with pytest.raises(psutil.NoSuchProcess):world.rpc()
    assert world.calls==[] and world.saved==[]


def test_access_denied_is_unknown_not_absent(world):
    world.denied.add(101)
    with pytest.raises(psutil.AccessDenied):world.rpc()
    assert world.calls==[] and world.saved==[]


def test_child_enumeration_denial_is_not_silently_successful(world):
    world.children_denied=True
    with pytest.raises(psutil.AccessDenied):world.rpc()
    assert world.calls==[] and world.saved==[]


def failed_stop(world):
    def fail():raise RuntimeError('backend stop failed')
    world.action=fail
    with pytest.raises(RuntimeError,match='backend stop failed'):world.rpc()
    world.alive.remove(101)


def test_retry_after_failed_stop_keeps_known_members_when_root_disappears(world):
    failed_stop(world)
    world.action=lambda:world.alive.clear()
    value=world.rpc()
    assert value['actual_tree']==[{'pid':101,'created':11.},{'pid':202,'created':22.}]
    assert value['all_gone'] is True and len(world.calls)==2


def test_retry_cannot_forget_a_surviving_child_when_root_disappears(world):
    failed_stop(world);world.action=lambda:None
    with pytest.raises(AssertionError,match='native service descendant survived stop'):world.rpc()
    assert world.alive=={202} and len(world.calls)==2 and world.saved==[]


def test_reused_creation_identity_is_not_counted_as_the_old_exit(world):
    def changed():world.alive.remove(101);world.times[202]=99.
    world.action=changed
    with pytest.raises(AssertionError,match='creation identity changed'):world.rpc()
    assert world.saved==[]


def test_successful_verification_does_not_borrow_old_tree_for_next_service(world):
    world.action=lambda:world.alive.clear();world.rpc()
    world.alive.update({303,404});world.owner.service_pid=303
    value=world.rpc()
    assert value['actual_tree']==[{'pid':303,'created':33.},{'pid':404,'created':44.}]
    assert value['all_gone'] is True and len(world.saved)==2


def test_post_delegate_descendant_failure_retries_recorded_service_not_admin(world):
    world.action=lambda:world.alive.remove(101)
    with pytest.raises(AssertionError,match='native service descendant survived stop'):world.rpc()
    assert world.owner.service_pid is None
    world.action=lambda:None;world.alive.clear()
    value=world.rpc()
    assert value['actual_tree']==[{'pid':101,'created':11.},{'pid':202,'created':22.}]
    assert None not in world.lookups and all(x['pid']!=909 for x in value['actual_tree'])
    assert value['all_gone'] is True and len(world.calls)==2


def test_post_delegate_audit_failure_retries_recorded_service(world):
    world.action=lambda:world.alive.clear()
    save=world.owner.save;attempted_names=[]
    def broken_save(name,*args):
        attempted_names.append(name)
        raise OSError('audit storage unavailable')
    world.owner.save=broken_save
    with pytest.raises(OSError,match='audit storage unavailable'):world.rpc()
    assert world.owner.service_pid is None
    world.owner.save=save
    value=world.rpc()
    assert value['actual_tree']==[{'pid':101,'created':11.},{'pid':202,'created':22.}]
    assert None not in world.lookups and value['all_gone'] is True and len(world.calls)==2
    assert attempted_names[0]!=world.saved[0]['name']


def test_missing_initial_service_identity_never_samples_current_administrator(world):
    world.owner.service_pid=None
    with pytest.raises(RuntimeError,match='no complete recorded service identity'):world.rpc()
    assert None not in world.lookups and world.calls==[] and world.saved==[]


def test_failed_new_enrollment_cannot_reuse_older_complete_tree(world):
    failed=lambda:(_ for _ in ()).throw(RuntimeError('backend stop failed'))
    world.action=failed
    with pytest.raises(RuntimeError,match='backend stop failed'):world.rpc()
    world.children_denied=True
    with pytest.raises(psutil.AccessDenied):world.rpc()
    world.children_denied=False;world.alive={303};world.action=lambda:None
    with pytest.raises(RuntimeError,match='no complete recorded service identity'):world.rpc()
    assert world.alive=={303} and len(world.calls)==1 and world.saved==[]


def test_failed_root_lookup_cannot_reuse_older_complete_tree(world):
    def failed():raise RuntimeError('backend stop failed')
    world.action=failed
    with pytest.raises(RuntimeError,match='backend stop failed'):world.rpc()
    world.denied.add(101)
    with pytest.raises(psutil.AccessDenied):world.rpc()
    world.denied.clear();world.alive={303};world.action=lambda:None
    with pytest.raises(RuntimeError,match='no complete recorded service identity'):world.rpc()
    assert world.alive=={303} and len(world.calls)==1 and world.saved==[]
