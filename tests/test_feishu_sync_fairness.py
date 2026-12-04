"""Deterministic queue turns; upstream fixtures never ignore range or direction."""
from smm_local.core import Archive
from feishu_fixture import message
from feishu_sync_fixture import IncrementalRig


def test_large_baseline_yields_to_other_source_before_finishing(tmp_path):
    rig=IncrementalRig(Archive(tmp_path/'archive.sqlite3'),tmp_path/'profile');rig.configure();sources=rig.choose('group-a','human-dm')
    rig.state['chat']['group-a']=[message('large-'+str(i),'group-a','large body '+str(i),1000+i) for i in range(60)]
    rig.state['thread']={};task=rig.manager.start();rig.manager.run_pending(once=True)
    assert rig.manager.task(task['id'])['status']=='complete'
    calls=rig.pages('chat')
    small=next(i for i,params in enumerate(calls) if params['container_id']=='human-dm')
    large=[i for i,params in enumerate(calls) if params['container_id']=='group-a']
    assert small<large[-1]
    assert len([i for i in large if i<small])<=10
    assert len(rig.originals(sources[0]['id']))==60


def test_not_due_threads_skip_auto_round_but_explicit_sync_checks_them(tmp_path,monkeypatch):
    clock={'now':1700000000};monkeypatch.setattr('smm_local.feishu.time.time',lambda:clock['now'])
    rig=IncrementalRig(Archive(tmp_path/'archive.sqlite3'),tmp_path/'profile');rig.configure();source=rig.choose('group-a')[0]
    assert rig.sync()['status']=='complete'
    with rig.db.connect() as con:
        row=con.execute('SELECT next_due FROM feishu_thread_coverage WHERE source=?',(source['id'],)).fetchone()
        assert row[0]>clock['now']+60
    rig.calls.clear();clock['now']+=60
    rig.manager.auto_start(rig.manager.auto_status()['revision_token'],interval_seconds=60,thread_check_seconds=86400)
    rig.manager.run_pending(once=True)
    assert not rig.pages('thread')
    rig.calls.clear();assert rig.sync(source['id'])['status']=='complete'
    assert rig.pages('thread')
    rig.calls.clear();clock['now']+=86401;rig.manager.auto_tick();rig.manager.run_pending(once=True)
    assert rig.pages('thread')
