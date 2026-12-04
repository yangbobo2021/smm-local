"""Fair persistent capture slices; waiting never occupies another source's turn."""
from contextvars import ContextVar
import errno
import json
import random
import sqlite3
import time

from .archive_protocol import digest
from .core import utcnow
from .feishu_cli import FeishuError
from .feishu_scheduler import check_space
from .feishu_sync import prepare, round_for, valid, finish
from .feishu_sync_errors import record
from .support import _service_lock
from .archive_access import ArchiveBusy

CONTEXT = ContextVar('smm_feishu_read_context', default=None)


class YieldCapture(Exception):
    pass


class WaitCapture(Exception):
    pass


def initialize(con):
    columns = {r[1] for r in con.execute('PRAGMA table_info(feishu_sync_round)')}
    for name, declaration in [('wait_until','REAL NOT NULL DEFAULT 0'),('error','TEXT'),('result_status','TEXT')]:
        if name not in columns:con.execute(f'ALTER TABLE feishu_sync_round ADD COLUMN {name} {declaration}')
    con.execute('CREATE TABLE IF NOT EXISTS feishu_read_budget(account TEXT PRIMARY KEY,events TEXT NOT NULL)')
    from .feishu_sync_store import initialize_turns
    initialize_turns(con)


def _wait(manager, ctx, due):
    if ctx and ctx['asynchronous']:
        with manager.db.connect() as con:
            con.execute('UPDATE feishu_sync_round SET wait_until=? WHERE task=? AND source=?', (due,ctx['task'],ctx['source']))
        raise WaitCapture()
    raise FeishuError('rate_limit','读取预算暂不可用，请按退避重试',retryable=True, details={'retry_after':max(0,due-time.time())})


def before_request(manager, args, cancelled=lambda:False):
    ctx = CONTEXT.get()
    if cancelled() or manager.shutdown.is_set():raise FeishuError('stopped','获取已取消')
    if ctx and (ctx['remaining'] <= 0 or time.monotonic() >= ctx['deadline']):
        raise YieldCapture()
    check_space(manager)
    now = time.time()
    if ctx and ctx['asynchronous']:
        with manager.db.connect() as con:
            retry = con.execute('SELECT due FROM feishu_sync_request WHERE source=? AND request_key=?', (ctx['source'],digest(args))).fetchone()
        if retry and retry[0] > now:_wait(manager,ctx,retry[0])
    if not manager._controlled_runner:
        cfg = manager.config()
        if cfg:
            with manager.db.connect() as con:
                con.execute('BEGIN IMMEDIATE')
                row = con.execute('SELECT events FROM feishu_read_budget WHERE account=?',(cfg['account_key'],)).fetchone()
                events = [t for t in json.loads(row[0]) if now-60 < t <= now] if row else []
                recent = [t for t in events if t > now-1]
                due = max(recent[-2]+1 if len(recent)>=2 else now,events[-120]+60 if len(events)>=120 else now)
                if due <= now:
                    events.append(now)
                    con.execute('INSERT OR REPLACE INTO feishu_read_budget VALUES(?,?)',(cfg['account_key'],json.dumps(events)))
            if due > now:
                if ctx:_wait(manager,ctx,due)
                while time.time()<due:
                    if cancelled() or manager.shutdown.is_set():raise FeishuError('stopped','获取已取消')
                    manager.shutdown.wait(min(.05,max(0,due-time.time())))
                return before_request(manager,args,cancelled)
    if ctx:
        ctx['remaining']-=1
        thread=None
        if args[:3]==['api','GET','/open-apis/im/v1/messages'] and '--params' in args:
            params=json.loads(args[args.index('--params')+1])
            if params.get('container_id_type')=='thread':thread=params['container_id']
        from .feishu_sync_store import claim_turn
        with manager.db.connect() as con:
            con.execute('BEGIN IMMEDIATE');claim_turn(con,ctx['source'],thread)


def request_failed(manager, args, error):
    ctx = CONTEXT.get()
    if not ctx or not ctx['asynchronous']:
        return None
    maximum = 3 if error.retryable else 1 if error.code == 'upstream' else 0
    key = digest(args)
    with manager.db.connect() as con:
        row = con.execute('SELECT failures FROM feishu_sync_request WHERE source=? AND request_key=?',(ctx['source'],key)).fetchone()
        count = (row[0] if row else 0)+1
        if count > maximum:
            error.details.update(request_attempts=count,last_retry_at=time.time() if count>1 else None)
            con.execute('DELETE FROM feishu_sync_request WHERE source=? AND request_key=?',(ctx['source'],key))
            return False
        delay = error.details.get('retry_after')
        delay = delay if type(delay) in (int,float) and 0 <= delay < 2**31 else 2**(count-1)+random.uniform(0,.1)
        due = time.time()+delay
        con.execute('INSERT OR REPLACE INTO feishu_sync_request VALUES(?,?,?,?)',(ctx['source'],key,count,due))
        con.execute('UPDATE feishu_sync_round SET wait_until=? WHERE task=? AND source=?',(due,ctx['task'],ctx['source']))
    raise WaitCapture()


def request_succeeded(manager,args):
    ctx = CONTEXT.get()
    if ctx:
        with manager.db.connect() as con:
            con.execute('DELETE FROM feishu_sync_request WHERE source=? AND request_key=?',(ctx['source'],digest(args)))
            con.execute('UPDATE feishu_sync_round SET wait_until=0 WHERE task=? AND source=?',(ctx['task'],ctx['source']))


def _failed(manager,task,source,exc):
    if isinstance(exc,sqlite3.Error) and getattr(exc,'sqlite_errorcode',None)==sqlite3.SQLITE_FULL or isinstance(exc,OSError) and exc.errno==errno.ENOSPC:
        exc = FeishuError('space','写入空间不足，未推进未提交进度')
    error = exc if isinstance(exc,FeishuError) else FeishuError('internal','处理发生内部错误，已保留检查点')
    with manager.db.connect() as con:
        con.execute('BEGIN IMMEDIATE')
        live=con.execute('SELECT phase FROM feishu_sources WHERE id=?',(source['id'],)).fetchone()
        if live:source={**source,'phase':live[0]}
        if not valid(con,task,source['id']):
            con.execute("UPDATE feishu_sync_round SET completed=1,result_status='stopped',error=? WHERE task=? AND source=?",(json.dumps({'code':'policy_blocked','message':'会话或控制选择已变化，本轮已停止'}),task['id'],source['id']))
            return
        if error.code=='space':
            from .feishu_space_guard import set_blocked
            set_blocked(manager,True)
            manager._space_blocked=True
            manager._worker_error={'code':'space','phase':source['phase'],'message':'写入空间不足，需明确继续','diagnostic_persisted':False}
        eid=record(manager,error,task=task['id'],source=source['id'],phase=source['phase'],con=con)
        now=time.time()
        con.execute("UPDATE feishu_sync_round SET completed=1,result_status='failed',error=? WHERE task=? AND source=?",(json.dumps(dict(error.result(),error_id=eid),ensure_ascii=False),task['id'],source['id']))
        con.execute('UPDATE feishu_sources SET status=?,error=? WHERE id=?',('needs_authorization' if error.code=='authorization' else 'failed',json.dumps(dict(error.result(),error_id=eid),ensure_ascii=False),source['id']))
        row=con.execute('SELECT attempts FROM feishu_sync_retry WHERE source=?',(source['id'],)).fetchone()
        attempts=row[0] if row else 0
        recoverable=error.retryable or error.code=='upstream'
        waiting=not recoverable or attempts>=3
        due=None if waiting else now+[60,300,1800][attempts]
        con.execute('INSERT OR REPLACE INTO feishu_sync_retry VALUES(?,?,?,?)',(source['id'],attempts,due,int(waiting)))
        observed=con.execute('SELECT last_retry_at FROM feishu_sync_retry_observed WHERE source=?',(source['id'],)).fetchone()
        con.execute("UPDATE feishu_sync_errors SET payload=json_set(payload,'$.source_retries',?,'$.next_retry_at',?,'$.waiting_for_user',?,'$.last_source_retry_at',?) WHERE id=?",(attempts,due,int(waiting),observed[0] if observed else None,eid))
        if error.code in {'space','authorization','identity','dependency'}:
            con.execute('UPDATE feishu_sync_control SET blocked=? WHERE account=?',(error.code,task['account']))


def run_pending(manager, *, once=False):
    first=None
    path=manager.db.db_path.resolve().with_suffix(manager.db.db_path.suffix+'.feishu.lock')
    try:
        with _service_lock(path):
            while not manager.shutdown.is_set():
                if not once:
                    manager.auto_tick()
                with manager.db.connect() as con:
                    tasks=[dict(r) for r in con.execute("SELECT * FROM feishu_tasks WHERE status IN ('pending','running','stopping') ORDER BY created_at,id")]
                    turns={r['source']:r['last_turn'] for r in con.execute('SELECT * FROM feishu_source_turn')}
                    unfinished={}
                    for r in con.execute('SELECT task,source FROM feishu_sync_round WHERE completed=0'):unfinished.setdefault(r['task'],set()).add(r['source'])
                    def priority(task):
                        sources=unfinished.get(task['id'],set(json.loads(task['sources'])))
                        return min((turns.get(sid,0) for sid in sources),default=float('inf')),task['created_at'],task['id']
                    tasks.sort(key=priority)
                if not tasks:
                    if once:return
                    manager.wake.wait(.25);manager.wake.clear();continue
                first=first or tasks[0]['id']
                progress=False
                for task in tasks:
                    if manager.shutdown.is_set():return
                    if manager._cancelled(task):
                        with manager.db.connect() as con:con.execute("UPDATE feishu_tasks SET status='stopped',finished_at=? WHERE id=?",(utcnow(),task['id']))
                        continue
                    with manager.db.connect() as con:con.execute("UPDATE feishu_tasks SET status='running' WHERE id=?",(task['id'],))
                    for sid in sorted(json.loads(task['sources']),key=lambda sid:(turns.get(sid,0),sid)):
                        if manager._cancelled(task):break
                        with manager.db.connect() as con:
                            source=con.execute('SELECT * FROM feishu_sources WHERE id=?',(sid,)).fetchone()
                            if not source:continue
                            source=dict(source)
                            prepare(con,task,sid)
                            r=round_for(con,task['id'],sid)
                            if r['completed'] or r['wait_until']>time.time():continue
                            if source['round_id'] and source['round_id']!=task['id'] and source['phase']!='done':
                                owner=con.execute("SELECT 1 FROM feishu_tasks WHERE id=? AND status IN ('pending','running') AND cancel_requested=0",(source['round_id'],)).fetchone()
                                if owner:continue
                            retry=con.execute('SELECT * FROM feishu_sync_retry WHERE source=?',(sid,)).fetchone()
                            if retry and retry['due'] is not None and retry['due']<=time.time() and not retry['waiting']:
                                con.execute('UPDATE feishu_sync_retry SET attempts=attempts+1,due=NULL WHERE source=?',(sid,))
                                con.execute('INSERT OR REPLACE INTO feishu_sync_retry_observed VALUES(?,?)',(sid,time.time()))
                        context={'task':task['id'],'source':sid,'remaining':10,'deadline':time.monotonic()+15,'asynchronous':not once}
                        token=CONTEXT.set(context)
                        try:
                            manager._run_source(task,source)
                            with manager.db.connect() as con:
                                finish(con,task,source)
                                con.execute('UPDATE feishu_sync_retry SET attempts=0,due=NULL,waiting=0 WHERE source=?',(sid,))
                                live=con.execute('SELECT status FROM feishu_sources WHERE id=?',(sid,)).fetchone()
                                con.execute("UPDATE feishu_sync_errors SET resolved=1 WHERE account=? AND source=? AND resolved=0 AND (? OR json_extract(payload,'$.code') NOT IN ('permission','unverified','pagination','protocol'))",(task['account'],sid,bool(live and live[0]=='complete')))
                            progress=True
                        except (YieldCapture,WaitCapture):
                            progress=True
                        except ArchiveBusy:
                            # The shared archive coordinator retries after maintenance.
                            raise
                        except Exception as exc:
                            if manager.shutdown.is_set():return
                            _failed(manager,task,source,exc);progress=True
                        finally:CONTEXT.reset(token)
                    with manager.db.connect() as con:
                        rounds=[dict(r) for r in con.execute('SELECT * FROM feishu_sync_round WHERE task=?',(task['id'],))]
                        cancelled=manager._cancelled(task)
                        if cancelled or len(rounds)==len(json.loads(task['sources'])) and all(r['completed'] for r in rounds):
                            errors=[json.loads(r['error']) for r in rounds if r['error']]
                            partial=any(r['result_status']=='partial' for r in rounds)
                            outcome='stopped' if cancelled else 'failed' if errors else 'partial' if partial else 'complete'
                            con.execute('UPDATE feishu_tasks SET status=?,finished_at=?,error=? WHERE id=?',(outcome,utcnow(),json.dumps(errors,ensure_ascii=False) if errors else None,task['id']))
                            con.execute('DELETE FROM feishu_retention_prefixes WHERE task=?',(task['id'],))
                if once:
                    with manager.db.connect() as con:
                        row=con.execute('SELECT status FROM feishu_tasks WHERE id=?',(first,)).fetchone()
                    if row and row[0] not in {'pending','running','stopping'}:return
                if not progress:manager.wake.wait(.1);manager.wake.clear()
    except ArchiveBusy:
        # A storage switch is expected exclusion, not a failed message source.
        # Keep the existing background() wait/re-entry behavior and its grant.
        raise
    except RuntimeError as exc:
        if str(exc)=='此档案已有同步服务正在启动或运行':return
        _fatal(manager)
    except Exception:
        _fatal(manager)


def _fatal(manager):
    if getattr(manager,'_space_blocked',False):return
    manager._worker_error={'code':'internal','phase':'scheduler','message':'后台调度异常，已保留检查点；请查看错误后明确继续'}
    try:
        eid=record(manager,FeishuError('internal',manager._worker_error['message']),phase='scheduler')
        manager._worker_error['error_id']=eid
        with manager.db.connect() as con:
            cfg=manager.config(con)
            if cfg:
                con.execute("UPDATE feishu_sync_control SET blocked='internal' WHERE account=?",(cfg['account_key'],))
                con.execute("UPDATE feishu_tasks SET status='failed',finished_at=?,error=? WHERE account=? AND status IN ('pending','running')",(utcnow(),json.dumps(manager._worker_error),cfg['account_key']))
    except Exception:
        manager._worker_error['diagnostic_persisted']=False
