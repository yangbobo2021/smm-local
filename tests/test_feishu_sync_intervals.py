"""Explicit interval changes apply to existing coverage, preserving watermarks."""
import pytest
from smm_local.core import Archive
from feishu_fixture import Rig,message


@pytest.mark.parametrize('recent',[False,True])
def test_interval_change_recomputes_existing_thread_deadline(tmp_path,monkeypatch,recent):
    monkeypatch.setattr('smm_local.feishu.time.time',lambda:1700000000)
    rig=Rig(Archive(tmp_path/'archive.sqlite3'),tmp_path/'profile');rig.configure();s=rig.choose('group-a')[0]
    if recent:rig.state['thread']['thread-a'].append(message('recent','group-a','active thread',1699999940000,thread='thread-a',root='root-a',parent='root-a'))
    assert rig.sync()['status']=='complete'
    with rig.db.connect() as con:old=dict(con.execute('SELECT * FROM feishu_thread_coverage WHERE source=?',(s['id'],)).fetchone())
    assert old['next_due']==(1700000300 if recent else 1700086400)
    rig.manager.auto_start(rig.manager.auto_status()['revision_token'],interval_seconds=60,thread_check_seconds=300)
    with rig.db.connect() as con:new=dict(con.execute('SELECT * FROM feishu_thread_coverage WHERE source=?',(s['id'],)).fetchone())
    assert new['upper_ms']==old['upper_ms'] and new['checked_at']==old['checked_at']
    assert new['next_due']==(1700000060 if recent else 1700000300)
