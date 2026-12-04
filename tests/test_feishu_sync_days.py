"""Date-scoped derived work and coalescing of concurrent append invalidations."""
import json
from smm_local.core import Archive
from smm_local.feishu_knowledge import Knowledge
from smm_local.feishu_knowledge_jobs import KnowledgeJobs
from smm_local.feishu_segments import date_key
from feishu_fixture import Rig,message


def test_only_dirty_dates_are_read_and_unchanged_day_bytes_stay_identical(tmp_path,monkeypatch):
    rig=Rig(Archive(tmp_path/'archive.sqlite3'),tmp_path/'profile');rig.configure();source=rig.choose('human-dm')[0]
    midnight=1704124800000
    rig.state['chat']['human-dm']=[message('d1','human-dm','dayoneunique',midnight-1),message('d2','human-dm','daytwounique',midnight)]
    assert rig.sync()['status']=='complete'
    knowledge=Knowledge(rig.db,rig.manager);jobs=KnowledgeJobs(rig.db,rig.manager)
    def organize():
        with rig.db.connect() as con:controls=knowledge.controls(con,knowledge.source(con,source['id']))
        task=knowledge.start('organize',source['id'],**controls);jobs.run_pending(once=True);return task
    organize()
    with rig.db.connect() as con:old=dict(con.execute('SELECT * FROM feishu_days WHERE date=?',('2024-01-01',)).fetchone())
    original=rig.db.read;reads=[]
    def read(*args,**kwargs):
        result=original(*args,**kwargs);reads.extend(m['feishu']['message_id'] for m in result['messages']);return result
    monkeypatch.setattr(rig.db,'read',read)
    rig.state['chat']['human-dm'].append(message('d3','human-dm','thirdwordunique',midnight+1))
    # Explicit full observes this synthetic historical append, beyond today's overlap.
    assert rig.sync(full=True)['status']=='complete';jobs.run_pending(once=True)
    assert reads and 'd1' not in reads
    with rig.db.connect() as con:
        assert dict(con.execute('SELECT * FROM feishu_days WHERE id=?',(old['id'],)).fetchone())==old
        assert not con.execute('SELECT 1 FROM feishu_knowledge_dirty').fetchone()
        assert not con.execute("SELECT 1 FROM feishu_knowledge_tasks WHERE status='failed'").fetchone()
    result=knowledge.search('thirdwordunique',local=True)['results'];assert len(result)==1 and result[0]['date']=='2024-01-02'
    window=knowledge.read(result[0]['reference'])
    if window['previous_page_token']:window=knowledge.read(result[0]['reference'],page_token=window['previous_page_token'])
    assert {m['feishu']['message_id'] for m in window['messages']}=={'d2','d3'}


def test_append_invalidated_organization_requeues_same_task(tmp_path,monkeypatch):
    rig=Rig(Archive(tmp_path/'archive.sqlite3'),tmp_path/'profile');rig.configure();source=rig.choose('human-dm')[0];rig.sync()
    knowledge=Knowledge(rig.db,rig.manager);jobs=KnowledgeJobs(rig.db,rig.manager)
    with rig.db.connect() as con:controls=knowledge.controls(con,knowledge.source(con,source['id']))
    task=knowledge.start('organize',source['id'],**controls)
    from smm_local import feishu_segments
    original=feishu_segments._build;called=[]
    def append_during_build(*args):
        result=original(*args)
        if not called:
            called.append(True)
            rig.state['chat']['human-dm'].append(message('concurrent','human-dm','appendedduringorganize',1800))
            assert rig.sync(full=True)['status']=='complete'
        return result
    monkeypatch.setattr(feishu_segments,'_build',append_during_build)
    jobs.run_pending(once=True)
    with rig.db.connect() as con:
        row=con.execute('SELECT * FROM feishu_knowledge_tasks WHERE id=?',(task['id'],)).fetchone()
        assert row['status']=='pending' and row['error'] is None
    jobs.run_pending(once=True)
    with rig.db.connect() as con:
        assert con.execute('SELECT status FROM feishu_knowledge_tasks WHERE id=?',(task['id'],)).fetchone()[0]=='complete'
        assert con.execute('SELECT COUNT(*) FROM feishu_knowledge_tasks').fetchone()[0]==1
    assert knowledge.search('appendedduringorganize',local=True)['results']
