"""Observer controls distinguish an enrolled venv launcher from an unrelated PID."""
from copy import deepcopy
import sys

import pytest

from document_formats_platform import enrolled_worker_members
from document_helpers import observe


def test_worker_lineage_observer_requires_exact_owned_parent_chain(tmp_path):
    task=tmp_path/'task';task.mkdir();other=tmp_path/'other';other.mkdir();token='a'*32
    argv=[sys.executable,'-B','-m','smm_local.document_worker','--task-token',token]
    def member(pid,parent,created):return {'pid':pid,'parent_pid':parent,'created':created,'argv':list(argv),'exe':sys.executable,'cwd':str(task)}
    parser=member(400,401,1.2);root=member(401,999,1.1)
    enrollment={'actual':parser,'ancestors':[root]};supervised={k:root[k] for k in ('pid','created')}
    kwargs={'cwd':task,'executables':[sys.executable],'allow_redirectors':True}
    assert enrolled_worker_members(enrollment,supervised,token,**kwargs)==[parser,root]
    assert enrolled_worker_members(enrollment,{k:parser[k] for k in ('pid','created')},token,**{**kwargs,'allow_redirectors':False})==[parser]
    rejected=[]
    for kind in ('created','token','parent-gap','platform','executable','directory','external-root','cycle'):
        candidate=deepcopy(enrollment);stamp=dict(supervised);options=dict(kwargs)
        if kind=='created':stamp['created']=2
        elif kind=='token':candidate['ancestors'][0]['argv'][-1]='b'*32
        elif kind=='parent-gap':candidate['actual']['parent_pid']=402
        elif kind=='platform':options['allow_redirectors']=False
        elif kind=='executable':candidate['ancestors'][0]['exe']=str(other)
        elif kind=='directory':candidate['ancestors'][0]['cwd']=str(other)
        elif kind=='external-root':stamp={'pid':999,'created':1}
        elif kind=='cycle':candidate['ancestors'].insert(0,deepcopy(parser))
        with pytest.raises(AssertionError):enrolled_worker_members(candidate,stamp,token,**options)
        rejected.append(kind)
    observe('worker-lineage-known-controls',{'flat_parser_accepted':True,'enrolled_launcher_accepted':True,'rejected':rejected})
