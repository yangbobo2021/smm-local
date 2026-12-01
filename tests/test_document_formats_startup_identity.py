"""Calibrate bounded bootstrap rescans; runtime process sampling stays strict."""
import time
import psutil
import pytest
import document_formats_platform as runtime
from document_helpers import observe


def test_bootstrap_rescans_whole_tree_after_transient_denial(monkeypatch):
    launcher={'pid':12,'created':34};complete=[{'pid':12,'created':34,'argv':['python','server'],'exe':'declared'}]
    calls=[];events=[]
    def tree(stamp):
        assert stamp==launcher;calls.append(stamp)
        if len(calls)==1:raise psutil.AccessDenied(99)
        return complete
    monkeypatch.setattr(runtime,'process_tree',tree)
    assert runtime._enrollment_tree(launcher,time.monotonic()+1,events=events)==complete
    assert len(calls)==2 and [e['event'] for e in events]==['access_denied','complete_tree']
    assert events[-1]['members']==complete
    observe('bootstrap-transient-denial-control',{'events':events,'attempts':len(calls)})


@pytest.mark.parametrize('retry_until,expected_end',[(100,12),(10.03,10.03)])
def test_persistent_denial_fails_at_original_or_two_second_deadline(monkeypatch,retry_until,expected_end):
    now=[10.0];calls=[];denial=psutil.AccessDenied(99);events=[]
    def tree(stamp):
        calls.append(stamp)
        assert len(calls)<1000,'rescan did not honor a bound'
        raise denial
    monkeypatch.setattr(runtime,'process_tree',tree)
    with pytest.raises(psutil.AccessDenied) as caught:
        runtime._enrollment_tree({'pid':12,'created':34},retry_until,clock=lambda:now[0],pause=lambda delay:now.__setitem__(0,now[0]+delay),events=events)
    assert caught.value is denial and now[0]==pytest.approx(expected_end)
    assert events and all(e['event']=='access_denied' for e in events)
    observe('bootstrap-persistent-denial-control',{'retry_until':retry_until,'expected_end':expected_end,'actual_end':now[0],'attempts':len(calls),'no_partial_success':True})


def test_default_enrollment_and_runtime_tree_do_not_retry_denial(monkeypatch,tmp_path):
    denial=psutil.AccessDenied(99);calls=[]
    def tree(stamp):calls.append(stamp);raise denial
    monkeypatch.setattr(runtime,'process_tree',tree)
    with pytest.raises(psutil.AccessDenied) as caught:runtime._enrollment_tree({'pid':12,'created':34})
    assert caught.value is denial and len(calls)==1
    archive=tmp_path/'archive';archive.touch()
    value={'pid':12,'owner':'local','nonce':'actual-nonce','archive':str(archive)}
    with pytest.raises(psutil.AccessDenied):runtime.verify_server({'pid':12,'created':34},value,argv=[],archive=archive,owner='local',nonce='actual-nonce',cwd=tmp_path,executables=[])
    assert len(calls)==2
    # Existing identity checks still reject before requesting a process tree.
    with pytest.raises(AssertionError):runtime.verify_server({'pid':12,'created':34},{**value,'nonce':'wrong'},argv=[],archive=archive,owner='local',nonce='actual-nonce',cwd=tmp_path,executables=[],bootstrap_deadline=time.monotonic()+1)
    assert len(calls)==2


def test_bootstrap_does_not_swallow_other_observation_failures(monkeypatch):
    error=RuntimeError('original observation failure');calls=[]
    def tree(stamp):calls.append(stamp);raise error
    monkeypatch.setattr(runtime,'process_tree',tree)
    with pytest.raises(RuntimeError) as caught:runtime._enrollment_tree({'pid':12,'created':34},time.monotonic()+1)
    assert caught.value is error and len(calls)==1


def test_late_success_is_rejected_and_expired_deadline_never_scans(monkeypatch):
    now=[10.0];calls=[];denial=psutil.AccessDenied(99)
    def tree(stamp):
        calls.append(stamp)
        if len(calls)==1:raise denial
        now[0]=12.01
        return [{'pid':12,'created':34}]
    monkeypatch.setattr(runtime,'process_tree',tree)
    with pytest.raises(psutil.AccessDenied) as caught:
        runtime._enrollment_tree({'pid':12,'created':34},100,clock=lambda:now[0],pause=lambda delay:now.__setitem__(0,now[0]+delay))
    assert caught.value is denial and len(calls)==2
    with pytest.raises(TimeoutError):
        runtime._enrollment_tree({'pid':12,'created':34},now[0],clock=lambda:now[0])
    assert len(calls)==2


def test_complete_rescan_still_checks_live_server_identity(tmp_path,monkeypatch):
    from test_document_formats_upload_restart import Server
    server=Server(tmp_path/'server','local')
    try:
        server.start();value=server.client.get('/__test_identity').json()
        original=runtime.process_tree;calls=[]
        def tree(stamp):
            calls.append(stamp)
            if len(calls)%2:raise psutil.AccessDenied(99)
            return original(stamp)
        monkeypatch.setattr(runtime,'process_tree',tree)
        expected=dict(argv=server.argv,archive=server.db,owner='local',nonce=server.nonce,cwd=server.root,executables=server.allowed_executables)
        assert runtime.verify_server(server.launcher_stamp,value,**expected,bootstrap_deadline=time.monotonic()+1)==server.serving_stamp
        assert len(calls)==2
        # The tree succeeded after Denied; disallowed argv still fails afterward.
        with pytest.raises(AssertionError):
            runtime.verify_server(server.launcher_stamp,value,**{**expected,'argv':[server.argv[0],'wrong-program']},bootstrap_deadline=time.monotonic()+1)
        assert len(calls)==4
        observe('bootstrap-live-identity-controls',{'events':len(calls),'serving':server.serving_stamp,'wrong_argv_rejected':True})
    finally:
        monkeypatch.undo();server.stop()
