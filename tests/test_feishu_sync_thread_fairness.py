"""An unissued request must not move an old thread behind a busy thread."""
import time
from smm_local.core import Archive
from smm_local.feishu_sync_worker import CONTEXT,YieldCapture
from feishu_fixture import Rig,message


def test_old_thread_keeps_its_turn_when_previous_slice_uses_last_request(tmp_path,monkeypatch):
    clock={'now':1700000000};monkeypatch.setattr('smm_local.feishu.time.time',lambda:clock['now'])
    rig=Rig(Archive(tmp_path/'archive.sqlite3'),tmp_path/'profile');rig.configure();source=rig.choose('group-a')[0]
    rig.state['chat']['group-a'].append(message('root-c','group-a','second old root',1500,thread='thread-c'))
    rig.state['thread']['thread-c']=[message('reply-c','group-a','old dormant reply',4000,thread='thread-c',root='root-c',parent='root-c')]
    assert rig.sync()['status']=='complete'
    with rig.db.connect() as con:
        # Independent queue precondition: dormant C was last served before busy A.
        con.execute("UPDATE feishu_thread_turn SET last_turn=1 WHERE thread_id='thread-c'")
        con.execute("UPDATE feishu_thread_turn SET last_turn=2 WHERE thread_id='thread-a'")
    clock['now']+=60
    rig.state['thread']['thread-a'] += [message('busy-'+str(i),'group-a','busy appendix '+str(i),1700000060000+i,thread='thread-a',root='root-a',parent='root-a') for i in range(40)]
    rig.state['thread']['thread-c'].append(message('old-new','group-a','dormant new reply',1700000060001,thread='thread-c',root='root-c',parent='root-c'))
    reads=[]
    def before(command):
        import json
        if '/open-apis/im/v1/messages' in command:
            p=json.loads(command[command.index('--params')+1])
            if p['container_id_type']=='thread':reads.append(p['container_id'])
    rig.before=before;task=rig.manager.start(source['id'])
    for _ in range(80):
        ctx=CONTEXT.set({'task':task['id'],'source':source['id'],'remaining':1,'deadline':time.monotonic()+15,'asynchronous':False})
        try:rig.manager._run_source(task,source)
        except YieldCapture:pass
        finally:CONTEXT.reset(ctx)
        with rig.db.connect() as con:
            if con.execute('SELECT phase FROM feishu_sources WHERE id=?',(source['id'],)).fetchone()[0]=='done':break
    else:raise AssertionError('bounded queue failed to complete')
    assert reads[0]=='thread-c', 'dormant thread lost its turn without an upstream request'
    assert reads.index('thread-c')<max(i for i,t in enumerate(reads) if t=='thread-a')
    with rig.db.connect() as con:
        rows={r[0]:r[1] for r in con.execute("SELECT f.message_id,m.text FROM feishu_message_metadata f JOIN messages m ON m.id=f.id WHERE f.source=?",(source['id'],))}
    assert rows['old-new']=='dormant new reply' and all(rows['busy-'+str(i)]=='busy appendix '+str(i) for i in range(40))
