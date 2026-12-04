"""Persistent retry scheduling and account budgets use deterministic time."""
import json
import subprocess
import time
import pytest
from smm_local.core import Archive
from smm_local.feishu import Feishu
from smm_local.feishu_sync_worker import CONTEXT,WaitCapture,before_request
from feishu_fixture import Rig,message


def eventually(predicate,seconds=5):
    end=time.monotonic()+seconds
    while time.monotonic()<end:
        value=predicate()
        if value:return value
        time.sleep(.01)
    raise AssertionError('deterministic worker condition did not converge')


def test_request_and_source_retries_survive_restart_without_blocking_other_source(tmp_path,monkeypatch):
    clock={'now':1700000000.0};monkeypatch.setattr('smm_local.feishu.time.time',lambda:clock['now'])
    rig=Rig(Archive(tmp_path/'archive.sqlite3'),tmp_path/'profile');rig.configure();chosen=rig.choose('group-b','group-a')
    failed=chosen[0]['id'];healthy=chosen[1]['id'];original=rig.runner;reads=[]
    def runner(command,**kwargs):
        result=original(command,**kwargs)
        if '/open-apis/im/v1/messages' in command:
            p=json.loads(command[command.index('--params')+1])
            if p['container_id']=='group-b':
                reads.append(clock['now'])
                return subprocess.CompletedProcess(command,17,b'',b'{"error":{"type":"network","retryable":true,"retry_after":2}}')
        return result
    rig.runner=runner
    def retry():
        with rig.db.connect() as con:
            r=con.execute('SELECT * FROM feishu_sync_retry WHERE source=?',(failed,)).fetchone()
            return dict(r) if r else None
    def request_due(expected_failures):
        with rig.db.connect() as con:
            row=con.execute('SELECT failures,due FROM feishu_sync_request WHERE source=?',(failed,)).fetchone()
            # The subprocess log is visible before its durable failure update.
            # Observe this attempt, never a prior attempt's already-expired wait.
            return row['due'] if row and row['failures']==expected_failures else None
    rig.manager.auto_start(rig.manager.auto_status()['revision_token'],interval_seconds=60)
    rig.manager.start_worker()
    try:
        eventually(lambda:rig.db.status()['messages']>0)
        with rig.db.connect() as con:assert con.execute('SELECT COUNT(*) FROM feishu_message_metadata WHERE source=?',(healthy,)).fetchone()[0]>0
        for cycle in range(4):
            for attempt in range(1,4):
                eventually(lambda:len(reads)==cycle*4+attempt)
                due=eventually(lambda:request_due(attempt));assert due>=reads[-1]+2
                clock['now']=due+.001;rig.manager.wake.set()
            eventually(lambda:len(reads)==(cycle+1)*4)
            q=eventually(lambda:(r if (r:=retry()) and r['attempts']==cycle and (r['waiting'] or r['due'] is not None) else None))
            assert q['attempts']==cycle
            if cycle==3:
                assert q['waiting']==1 and q['due'] is None
                break
            assert q['due']==reads[-1]+[60,300,1800][cycle]
            if cycle==1:
                rig.manager.close();rig.manager=Feishu(rig.db,client_factory=rig.factory)
                assert retry()==q
                rig.manager.start_worker()
            next_time=q['due']+.001
            rig.state['chat']['group-a'].append(message('healthy-'+str(cycle),'group-a','healthy appendix '+str(cycle),int(next_time*1000)))
            clock['now']=next_time;rig.manager.wake.set()
        assert len(reads)==16
        clock['now']+=86400;rig.manager.wake.set();time.sleep(.3)
        assert len(reads)==16 and retry()['waiting']==1
        assert next(p for p in rig.manager.policy_list() if p['source_id']==failed)['state']=='sync'
        with rig.db.connect() as con:
            saved={r[0] for r in con.execute('SELECT message_id FROM feishu_message_metadata WHERE source=?',(healthy,))}
            assert {'healthy-0','healthy-1','healthy-2'}<=saved
            errors=[json.loads(r[0]) for r in con.execute('SELECT payload FROM feishu_sync_errors WHERE source=? ORDER BY happened',(failed,))]
            assert len(errors)==4 and [e['source_retries'] for e in errors]==[0,1,2,3]
            assert all(e['request_attempts']==4 and e['retry_after']==2 for e in errors)
    finally:rig.manager.close()


def test_account_budget_and_wait_checkpoint_survive_new_manager(tmp_path,monkeypatch):
    clock={'now':1700000000.0};monkeypatch.setattr('smm_local.feishu.time.time',lambda:clock['now'])
    rig=Rig(Archive(tmp_path/'archive.sqlite3'),tmp_path/'profile');rig.configure();s=rig.choose('human-dm')[0];task=rig.manager.start(s['id'])
    rig.manager._controlled_runner=False
    def invoke(manager):
        token=CONTEXT.set({'task':task['id'],'source':s['id'],'remaining':10,'deadline':time.monotonic()+15,'asynchronous':True})
        try:before_request(manager,['synthetic-read'])
        finally:CONTEXT.reset(token)
    invoke(rig.manager);invoke(rig.manager)
    with pytest.raises(WaitCapture):invoke(rig.manager)
    with rig.db.connect() as con:
        assert len(json.loads(con.execute('SELECT events FROM feishu_read_budget').fetchone()[0]))==2
        assert con.execute('SELECT wait_until FROM feishu_sync_round WHERE task=?',(task['id'],)).fetchone()[0]==1700000001
    fresh=Feishu(rig.db,client_factory=rig.factory);fresh._controlled_runner=False
    with pytest.raises(WaitCapture):invoke(fresh)
    clock['now']+=1.001;invoke(fresh)
    # Independent quota precondition: 120 accounted reads in the minute,
    # none in the last second. The minute limit must still hold across restart.
    clock['now']=1700000100.0
    events=[clock['now']-59.9+i*.1 for i in range(120)]
    with rig.db.connect() as con:con.execute('UPDATE feishu_read_budget SET events=?',(json.dumps(events),))
    with pytest.raises(WaitCapture):invoke(fresh)
    with rig.db.connect() as con:assert len(json.loads(con.execute('SELECT events FROM feishu_read_budget').fetchone()[0]))==120
