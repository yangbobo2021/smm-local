"""Controls for sequential test observations, never product retry semantics."""
from copy import deepcopy
import time

import pytest

from test_document_formats_management import Creator


def observer(monkeypatch, changing):
    actor=object.__new__(Creator);actor.owner='control';calls=[]
    old={'id':'control','version':0,'processing_version':0,'published_snapshot':None,
         'latest_attempt':{'status':'processing','attempt_id':'same'},'retry_target':None}
    final={**old,'latest_attempt':{'status':'failed','attempt_id':'same','error':'real terminal state'}}
    class Response:
        def __init__(self,value):self.value=value
        def json(self):return deepcopy(self.value)
    def request(method,path):
        assert method=='GET' and path in ('/documents/files','/documents/library')
        calls.append(path)
        value=old if path.endswith('/files') and (not changing or len(calls)==1) else final
        return Response([value])
    monkeypatch.setattr(actor,'request',request)
    return actor,calls,final


def test_sequential_observer_accepts_only_a_complete_stable_pair(monkeypatch):
    actor,calls,final=observer(monkeypatch,True)
    assert actor.entries(time.monotonic()+.2)=={'control':final}
    assert calls==['/documents/files','/documents/library']*2


@pytest.mark.parametrize('bounded',[False,True])
def test_sequential_observer_rejects_persistent_mismatch(monkeypatch,bounded):
    actor,calls,_=observer(monkeypatch,False)
    start=time.monotonic();deadline=start+.04 if bounded else None
    with pytest.raises(AssertionError) as error:actor.entries(deadline)
    assert all(value in str(error.value) for value in ('latest_attempt','processing','failed','real terminal state'))
    assert time.monotonic()-start<.5
    assert len(calls)>=2 and len(calls)%2==0
    if not bounded:assert len(calls)==2
