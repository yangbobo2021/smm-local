"""Installed service restart in a thread page; finite old queue has an oracle."""
import json
import time


def verify(*, root, profile, db, cli, py, control, wait):
    policies = cli('feishu', 'policy', 'list')
    source = next(p['source_id'] for p in policies if p['chat_id'] == 'group-a')
    for item in policies:
        if item['state'] != 'paused':
            cli('feishu', 'policy', 'set', item['source_id'], '--state', 'paused', '--expected-revision', item['revision_token'])
    data = py('queue-input', 'import json;from feishu_fixture import dataset;print(json.dumps(dataset()))')
    def message(mid, text, created, thread, root_id=None):
        value = {'message_id':mid,'chat_id':'group-a','create_time':str(created),'update_time':str(created),'msg_type':'text','sender':{'id_type':'open_id','id':'queue-user','sender_type':'user'},'body':{'content':json.dumps({'text':text})},'thread_id':thread}
        if root_id:value.update(root_id=root_id,parent_id=root_id)
        return value
    threads = {'thread-a': 'root-a'} | {'queue-'+str(i): 'queue-root-'+str(i) for i in range(8)}
    for thread, mid in list(threads.items())[1:]:
        data['chat']['group-a'].append(message(mid, 'independent old root '+thread, 10000, thread))
        data['thread'][thread] = [message('old-'+thread, 'old reply '+thread, 11000, thread, mid)]
    control({'sync_state':data})
    policy = next(p for p in cli('feishu','policy','list') if p['source_id']==source)
    cli('feishu','policy','set',source,'--state','sync','--expected-revision',policy['revision_token'])
    def completed(task):
        def done():
            current=next(t for t in cli('feishu','status')['tasks'] if t['id']==task['id'])
            if current['status'] in {'pending','running','stopping'}:return None
            assert current['status']=='complete',current
            return current
        return wait(done,seconds=240)
    baseline=completed(cli('feishu','sync','--source-id',source,'--full'))
    # Move past the original fixed bound, rather than inventing a future item.
    delay=max(0,(baseline['upper_ms']+1)/1000-time.time())
    if delay:time.sleep(delay)
    created=int(time.time()*1000)
    expected={}
    for thread, mid in threads.items():
        for i in range(24 if thread=='thread-a' else 1):
            rid='new-'+thread+'-'+str(i);text='queue exact body '+rid
            data['thread'][thread].append(message(rid,text,created,thread,mid));expected[rid]=text
    (root/'queue-input.json').write_text(json.dumps({'upstream':data,'expected_new':expected,'threads':threads},ensure_ascii=False,indent=2),encoding='utf-8')
    lag=py('queue-due-precondition', 'import json,sys,time;from smm_local.core import Archive;d=Archive(sys.argv[1]);\nwith d.connect() as c:c.execute("UPDATE feishu_thread_coverage SET next_due=?,checked_at=? WHERE source=?",(time.time()-600,time.time()-90000,sys.argv[2]))\nfrom smm_local.feishu import Feishu;m=Feishu(d);print(json.dumps(m.auto_status(sys.argv[2])));m.close()',str(db),source)
    coverage=lag['sources'][0]['threads'];assert coverage['known_threads']==len(threads) and coverage['due_threads']==len(threads) and coverage['overdue_seconds']>=599
    control({'sync_state':data,'hold_thread_page':{'thread':'thread-a','page_token':'2'}})
    task=cli('feishu','sync','--source-id',source)
    wait(lambda:(profile/'thread-barrier.json').exists(),seconds=180)
    checkpoint=py('queue-checkpoint', 'import json,sys;from smm_local.core import Archive;d=Archive(sys.argv[1]);\nwith d.connect() as c:r=dict(c.execute("SELECT * FROM feishu_threads WHERE source=? AND thread_id=?",(sys.argv[2],"thread-a")).fetchone());w=dict(c.execute("SELECT * FROM feishu_sync_round WHERE task=? AND source=?",(sys.argv[3],sys.argv[2])).fetchone())\nprint(json.dumps({"thread":r,"round":w}))',str(db),source,task['id'])
    assert checkpoint['thread']['cursor']=='2' and checkpoint['thread']['done']==0
    original_bound=checkpoint['round']['upper_ms'];assert original_bound==task['upper_ms']
    endpoint_code='import json,sys,re;from pathlib import Path;from smm_local.core import Archive;from smm_local.service import ensure_service;ensure_service(Archive(sys.argv[1]),sync_on_start=False);rows=re.findall(r"Started server process \\[(\\d+)\\]",(Path(sys.argv[1]).parent/"logs"/"on-demand.log").read_text(encoding="utf-8"));assert rows;print(json.dumps({"pid":int(rows[-1])}))'
    before=py('queue-service-before',endpoint_code,str(db))
    cli('stop-on-demand')
    control({'sync_state':data})
    start_lines=len((profile/'calls.jsonl').read_text(encoding='utf-8').splitlines())
    after=py('queue-service-after',endpoint_code,str(db));assert after['pid']!=before['pid']
    completed(task)
    final=py('queue-final', 'import json,sys;from smm_local.core import Archive;d=Archive(sys.argv[1]);\nwith d.connect() as c:rows={r[0]:r[1] for r in c.execute("SELECT f.message_id,m.text FROM feishu_message_metadata f JOIN messages m ON m.id=f.id WHERE f.source=?",(sys.argv[2],))};threads=[dict(r) for r in c.execute("SELECT * FROM feishu_thread_coverage WHERE source=?",(sys.argv[2],))];bound=c.execute("SELECT upper_ms FROM feishu_sync_round WHERE task=? AND source=?",(sys.argv[3],sys.argv[2])).fetchone()[0]\nprint(json.dumps({"messages":rows,"threads":threads,"bound":bound}))',str(db),source,task['id'])
    assert {k:v for k,v in final['messages'].items() if k.startswith('new-')}==expected
    assert {r['thread_id'] for r in final['threads']}==set(threads)
    assert all(r['upper_ms']==original_bound and r['checked_at'] is not None for r in final['threads']) and final['bound']==original_bound
    rows=[json.loads(line) for line in (profile/'calls.jsonl').read_text(encoding='utf-8').splitlines()[start_lines:]]
    params=[json.loads(r['argv'][r['argv'].index('--params')+1]) for r in rows if '/open-apis/im/v1/messages' in r['argv']]
    busy=[p for p in params if p['container_id']=='thread-a'];assert busy and busy[0]['page_token']=='2'
    # Restore exactly the candidate's input policies; this does not fetch.
    for item in policies:
        current=next(p for p in cli('feishu','policy','list') if p['source_id']==item['source_id'])
        cli('feishu','policy','set',item['source_id'],'--state',item['state'],'--expected-revision',current['revision_token'])
    summary={'status':'passed','known_threads':len(threads),'expected_new_messages':len(expected),'exact_bodies':True,'actual_service_pid_changed':True,'same_task_bound':True,'first_resumed_thread_cursor':'2','overdue_visible':True}
    (root/'queue-summary.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
    return summary
