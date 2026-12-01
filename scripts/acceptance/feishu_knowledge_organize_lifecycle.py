"""Actual installed organize worker interruption and dirty-stop observation."""
import json
import sqlite3
import time


def verify(*,root,profile,db,cli,py,source,wait):
    import psutil
    from document_formats_platform import process_identity,process_tree,matching_process
    from document_formats_exit_observer import waiting_for_owned_exit
    from smm_local.archive_protocol import digest

    def until(predicate,seconds=60):
        deadline=time.monotonic()+seconds
        while time.monotonic()<deadline:
            value=predicate()
            if value:return value
            time.sleep(.02)
        raise AssertionError('installed organize condition timed out')

    def control(**value):
        path=profile/'fixture-control.json';pending=path.with_suffix('.next')
        pending.write_text(json.dumps(value),encoding='utf-8');pending.replace(path)

    def task(task_id):
        with sqlite3.connect(db) as con:
            con.row_factory=sqlite3.Row
            row=dict(con.execute('SELECT * FROM feishu_knowledge_tasks WHERE id=?',(task_id,)).fetchone())
        row['progress']=json.loads(row['progress']);return row

    def service():
        matches={}
        for process in psutil.process_iter():
            try:
                argv=process.cmdline()
                if argv[1:3]==['-m','smm_local.cli'] and '--db' in argv and argv[argv.index('--db')+1]==str(db) and 'serve' in argv:
                    matches[process.pid]=process_identity(process)
            except (psutil.NoSuchProcess,psutil.ZombieProcess,psutil.AccessDenied):continue
        roots=[p for pid,p in matches.items() if psutil.Process(pid).ppid() not in matches]
        assert len(roots)==1
        return roots[0]

    def crash():
        original=service();members=process_tree(original)
        servers=[p for p in members if p['argv'][1:3]==['-m','smm_local.cli'] and 'serve' in p['argv']]
        for p in servers:
            current=matching_process(p)
            if current is not None:current.kill()
        until(lambda:not any(waiting_for_owned_exit(p) for p in servers),30)
        for p in members:
            if p in servers:continue
            current=matching_process(p)
            if current is not None:current.terminate()
        until(lambda:not any(waiting_for_owned_exit(p) for p in members),30)
        return original,members

    def ensure(label):
        py(label,'import sys,json;from smm_local.core import Archive;from smm_local.service import ensure_service;print(json.dumps(ensure_service(Archive(sys.argv[1]),sync_on_start=False)))',str(db))

    status=cli('feishu','status');account=status['account']['account_key']
    for counter in range(2048):
        chat='controlled-organize-'+str(counter)
        expected='fs_'+digest([account,chat])[:32]
        if expected>source['id']:break
    else:raise AssertionError('no independently ordered fixture source')
    original_hit=cli('feishu','search','beforemidnightprobe','--local')['results'][0]
    day_ref=original_hit['reference'];original_ref=original_hit['matched_messages'][0]['reference']
    control(organize_chat=chat)
    directory=cli('feishu','chats','--limit','50')
    while not any(item['chat_id']==chat for item in directory['items']):
        assert directory['has_more']
        directory=cli('feishu','chats','--limit','50','--page-token',directory['page_token'])
    large=cli('feishu','add','--chat-id',chat);assert large['id']==expected
    wait(cli('feishu','sync','--source-id',large['id']))
    started=cli('feishu','organize')
    before=until(lambda:(row if row['status']=='running' and row['progress'].get(source['id'])=='complete' and large['id'] not in row['progress'] else None) if (row:=task(started['id'])) else None)
    old,members=crash();ensure('organize-ensure-after-crash');completed=wait(started,True);new=service()
    assert (old['pid'],old['created'])!=(new['pid'],new['created'])
    assert completed['progress'][source['id']]=='complete' and completed['progress'][large['id']]=='complete'
    big_hit=cli('feishu','search','organizeresumetailunique','--local')['results'];assert len(big_hit)==1 and big_hit[0]['source_id']==large['id']
    old_big_ref=big_hit[0]['reference']
    assert cli('feishu','read','--reference',old_big_ref)['total_messages']==4000
    assert cli('read','--reference',original_ref)['messages'][0]['text']=='beforemidnightprobe'
    control(organize_chat=chat,organize_changed=True)
    wait(cli('feishu','sync','--source-id',large['id']))
    # The changed saved message makes real dirty work. This call reuses the
    # applicable automatic task rather than inventing a task table/cursor.
    stopped=cli('feishu','organize','--source-id',large['id'])
    pending=until(lambda:(row if row['status']=='running' and large['id'] not in row['progress'] else None) if (row:=task(stopped['id'])) else None)
    start=time.monotonic();cli('feishu','stop',stopped['id'])
    settled=until(lambda:(row if row['status']=='stopped' and row['progress'].get(large['id'])=='failed' else None) if (row:=task(stopped['id'])) else None,59)
    assert time.monotonic()-start<60
    assert cli('feishu','search','organizestoppedtailunique','--local')['results']==[]
    body=cli('feishu','read','--reference',old_big_ref)
    assert body['messages'][0]['text']=='organizeresumetailunique' and body['snapshot_state']=='stopped'
    before_restart=cli('feishu','status')['knowledge']['tasks'];cli('stop-on-demand')
    ensure('organize-ensure-after-stop');time.sleep(.4)
    after_restart=cli('feishu','status')['knowledge']['tasks']
    assert {t['id'] for t in after_restart}=={t['id'] for t in before_restart}
    assert next(t for t in after_restart if t['id']==stopped['id'])['status']=='stopped'
    assert cli('feishu','read','--reference',day_ref)['messages'][0]['text']=='beforemidnightprobe'
    assert cli('read','--reference',original_ref)['messages'][0]['text']=='beforemidnightprobe'
    control()
    (root/'organize-lifecycle.json').write_text(json.dumps({'status':'passed','before':before,'original':old,
        'owned_members':members,'replacement':new,'completed':completed,'pending_stop':pending,'settled_stop':settled,
        'after_restart':after_restart},ensure_ascii=False,indent=2),encoding='utf-8')
    return ['active_organize_restart','active_dirty_organize_stop','no_organize_revival','unchanged_original_refs']
