"""Independent regressions for post-response disk loss and explicit recovery."""
from types import SimpleNamespace
import pytest
from smm_local.core import Archive
from smm_local.feishu import Feishu
from smm_local.feishu_cli import FeishuError
from smm_local.feishu_sync_store import ensure
from smm_local.feishu_sync_worker import _failed
from feishu_fixture import message
from feishu_sync_fixture import IncrementalRig


def test_post_response_space_drop_rolls_back_page_and_requires_explicit_continue(tmp_path,monkeypatch):
    clock={'now':1700000000};monkeypatch.setattr('smm_local.feishu.time.time',lambda:clock['now'])
    rig=IncrementalRig(Archive(tmp_path/'archive.sqlite3'),tmp_path/'profile');rig.configure();source=rig.choose('human-dm')[0]
    assert rig.sync()['status']=='complete'
    before=rig.manager.policy_list()[0]['main_upper_ms'];old=rig.originals(source['id'])
    free={'bytes':5*1024**3};monkeypatch.setattr('smm_local.feishu_scheduler.shutil.disk_usage',lambda _:SimpleNamespace(total=100*1024**3,free=free['bytes']))
    rig.state['chat']['human-dm'].append(message('new','human-dm','newwordafterspace',before+1));clock['now']+=60
    def after(command):
        if '/open-apis/im/v1/messages' in command:free['bytes']=1024**3
    rig.after=after
    assert rig.sync()['status']=='failed'
    assert rig.originals(source['id'])==old
    assert rig.manager.policy_list()[0]['main_upper_ms']==before
    assert rig.manager.auto_status()['blocked']=='space'
    free['bytes']=5*1024**3;rig.after=None
    restarted=Feishu(rig.db,client_factory=rig.factory)
    assert restarted.auto_status()['blocked']=='space'
    assert restarted.auto_tick()==[] and rig.originals(source['id'])==old
    resumed=restarted.auto_start(restarted.auto_status()['revision_token'])
    assert resumed['blocked'] is None and resumed['enabled'] is True
    restarted.run_pending(once=True)
    assert 'new' in rig.originals(source['id'])


@pytest.mark.parametrize('error',['authorization','space','dependency'])
def test_explicit_continue_releases_source_wait_without_changing_policy(tmp_path,error):
    rig=IncrementalRig(Archive(tmp_path/'archive.sqlite3'),tmp_path/'profile');rig.configure();a,b=rig.choose('group-a','group-b')
    p=next(p for p in rig.manager.policy_list() if p['source_id']==b['id']);rig.manager.policy_set(b['id'],'paused',p['revision_token'])
    task=rig.manager.start(a['id']);_failed(rig.manager,task,a,FeishuError(error,'synthetic unavailable'))
    with rig.db.connect() as con:con.execute("UPDATE feishu_tasks SET status='failed' WHERE id=?",(task['id'],))
    rig.manager.auto_start(rig.manager.auto_status()['revision_token'])
    with rig.db.connect() as con:
        retry=con.execute('SELECT * FROM feishu_sync_retry WHERE source=?',(a['id'],)).fetchone()
        assert retry['waiting']==0 and retry['due'] is None
        pending=con.execute("SELECT sources FROM feishu_tasks WHERE status IN ('pending','running')").fetchall()
        assert pending and all(b['id'] not in row[0] for row in pending)
    assert next(p for p in rig.manager.policy_list() if p['source_id']==b['id'])['state']=='paused'
    rig.manager.run_pending(once=True)
    assert rig.originals(a['id'])


@pytest.mark.parametrize('claimed',[False,True])
def test_legacy_stop_migration_is_conservative_and_does_not_use_finish_time(tmp_path,claimed):
    rig=IncrementalRig(Archive(tmp_path/'archive.sqlite3'),tmp_path/'profile');rig.configure();a,b=rig.choose('group-a','human-dm')
    task=rig.manager.start(a['id'])
    with rig.db.connect() as con:
        con.execute("UPDATE feishu_tasks SET status='stopped',cancel_requested=1 WHERE id=?",(task['id'],))
        if claimed:con.execute('UPDATE feishu_sources SET round_id=? WHERE id=?',(task['id'],a['id']))
        con.execute('DELETE FROM feishu_sync_policy');ensure(con)
        row=con.execute('SELECT * FROM feishu_sync_policy WHERE source=?',(a['id'],)).fetchone()
        assert row['state']=='paused' and row['needs_confirmation']==1
        assert con.execute('SELECT main_upper_ms FROM feishu_sync_coverage WHERE source=?',(a['id'],)).fetchone()[0] is None
    assert next(p for p in rig.manager.policy_list() if p['source_id']==b['id'])['state']=='sync'
    assert rig.sync(b['id'])['status']=='complete'
    with rig.db.connect() as con:
        upper=con.execute('SELECT main_upper_ms FROM feishu_sync_coverage WHERE source=?',(b['id'],)).fetchone()[0]
        con.execute("UPDATE feishu_tasks SET finished_at='2099-01-01T00:00:00Z' WHERE id=(SELECT round_id FROM feishu_sources WHERE id=?)",(b['id'],))
        con.execute('DELETE FROM feishu_sync_policy WHERE source=?',(b['id'],));con.execute('DELETE FROM feishu_sync_coverage WHERE source=?',(b['id'],));ensure(con)
        assert con.execute('SELECT main_upper_ms FROM feishu_sync_coverage WHERE source=?',(b['id'],)).fetchone()[0]==upper
