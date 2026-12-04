"""Account throttling must not let the first source take every available slot."""
import json
import time
from smm_local.core import Archive
from feishu_fixture import Rig,message


def test_throttled_source_queue_serves_small_source_before_large_baseline_finishes(tmp_path,monkeypatch):
    clock={'now':1700000000.0};monkeypatch.setattr('smm_local.feishu.time.time',lambda:clock['now'])
    rig=Rig(Archive(tmp_path/'archive.sqlite3'),tmp_path/'profile');rig.configure();large,small=rig.choose('group-b','group-a')
    assert large['id']<small['id']
    rig.state['chat']['group-b']=[message('large-'+str(i),'group-b','large '+str(i),1000+i) for i in range(60)]
    rig.manager._controlled_runner=False  # Keep synthetic responses, enable actual persistent account budget.
    task=rig.manager.start();rig.manager.start_worker();deadline=time.monotonic()+8
    try:
        while time.monotonic()<deadline:
            current=rig.manager.task(task['id'])
            if current['status'] not in {'pending','running','stopping'}:
                assert current['status']=='complete';break
            with rig.db.connect() as con:
                waits=[r[0] for r in con.execute('SELECT wait_until FROM feishu_sync_round WHERE task=? AND completed=0',(task['id'],))]
            if waits and all(due>clock['now'] for due in waits):
                clock['now']=min(waits)+.001;rig.manager.wake.set()
            time.sleep(.01)
        else:raise AssertionError('bounded throttled baseline failed to complete')
    finally:rig.manager.close()
    pages=[]
    for args in rig.calls:
        if '/open-apis/im/v1/messages' in args:
            p=json.loads(args[args.index('--params')+1])
            if p['container_id_type']=='chat':pages.append(p['container_id'])
    first_small=pages.index('group-a');last_large=max(i for i,s in enumerate(pages) if s=='group-b')
    assert first_small<last_large and pages[:first_small].count('group-b')<=10
    with rig.db.connect() as con:
        rows={r[0] for r in con.execute('SELECT message_id FROM feishu_message_metadata WHERE source=?',(large['id'],))}
        assert rows=={'large-'+str(i) for i in range(60)}
