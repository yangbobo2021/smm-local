"""Explicit stop must not publish late work or enqueue the same dirty work."""
from smm_local.core import Archive
from smm_local.feishu_knowledge import Knowledge
from smm_local.feishu_knowledge_jobs import KnowledgeJobs
from feishu_fixture import Rig, message


def setup(tmp_path):
    rig = Rig(Archive(tmp_path/'recovery.sqlite3'), tmp_path/'profile')
    rig.configure();source=rig.choose('group-a')[0];rig.sync(full=True)
    knowledge=Knowledge(rig.db,rig.manager)
    with rig.db.connect() as con:
        controls=knowledge.controls(con,knowledge.source(con,source['id']))
    task=knowledge.start('organize',source['id'],**controls)
    return rig,knowledge,task,source


def test_stopped_organize_does_not_recreate_dirty_work(tmp_path):
    rig,k,task,source=setup(tmp_path)
    rig.state['chat']['group-a'].append(message('new','group-a','late_stop_unique',9000))
    rig.sync(full=True)
    assert k.stop(task['id'])['status']=='stopped'
    before=k.materials()['tasks']
    KnowledgeJobs(rig.db,rig.manager).run_pending(once=True)
    assert k.materials()['tasks']==before
    assert k.search('late_stop_unique',local=True)['results']==[]
    with rig.db.connect() as con: controls=k.controls(con,k.source(con,source['id']))
    retry=k.start('organize',source['id'],**controls)
    KnowledgeJobs(rig.db,rig.manager).run_pending(once=True)
    assert next(t for t in k.materials()['tasks'] if t['id']==retry['id'])['status']=='complete'
    assert k.search('late_stop_unique',local=True)['results']


def test_inflight_organize_cannot_publish_after_explicit_stop(tmp_path,monkeypatch):
    rig,k,task,source=setup(tmp_path)
    original=rig.db.read
    def stop_during_read(*args,**kwargs):
        result=original(*args,**kwargs)
        k.stop(task['id'])
        return result
    monkeypatch.setattr(rig.db,'read',stop_during_read)
    KnowledgeJobs(rig.db,rig.manager).run_pending(once=True)
    assert next(t for t in k.materials()['tasks'] if t['id']==task['id'])['status']=='stopped'
    assert k.search('oakrootunique',local=True)['results']==[]


def test_failed_dirty_revision_does_not_retry_without_new_input(tmp_path,monkeypatch):
    from smm_local.feishu_cli import FeishuError
    rig,k,task,source=setup(tmp_path)
    rig.state['chat']['group-a'].append(message('bad-round','group-a','retained_dirty_unique',9000));rig.sync(full=True)
    def fail(*args,**kwargs):raise FeishuError('protocol','Controlled invalid input')
    monkeypatch.setattr('smm_local.feishu_knowledge_jobs.organize',fail)
    KnowledgeJobs(rig.db,rig.manager).run_pending(once=True)
    assert k.materials()['tasks'][0]['status']=='failed'
    before=k.materials()['tasks']
    KnowledgeJobs(rig.db,rig.manager).run_pending(once=True)
    assert k.materials()['tasks']==before
