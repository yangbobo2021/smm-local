"""Persistent user-level capture scheduling; no OS timer or copied credentials."""
import shutil
import time

from . import references
from .feishu_cli import FeishuError
from .feishu_sync_store import ensure

MIB = 1024 * 1024


def control(manager, con):
    ensure(con)
    cfg = manager.config(con)
    return (cfg, con.execute('SELECT * FROM feishu_sync_control WHERE account=?', (cfg['account_key'],)).fetchone()) if cfg else (None, None)


def revision(manager, cfg, row):
    from .feishu_space_guard import blocked
    return manager._issue({'kind': 'feishu_auto_revision', 'account': cfg['account_key'] if cfg else None, 'binding': cfg['revision'] if cfg else 0, 'revision': row['revision'] if row else 0, 'blocked':'space' if blocked(manager) else row['blocked'] if row else None})


def verify_control(manager, con, token):
    if not isinstance(token,str) or len(token)>4096:raise FeishuError('conflict','请提交刚查看的自动配置版本')
    cfg, row = control(manager, con)
    try:
        decoded = references.decode(manager.db, token)
        wanted = references.decode(manager.db, revision(manager, cfg, row))
    except (ValueError, TypeError) as exc:
        raise FeishuError('conflict', '自动配置版本无效，请重新查看auto status') from exc
    if decoded != wanted:
        raise FeishuError('conflict', '自动配置或绑定已变化，请刷新版本后重新选择')
    return cfg, row


def status(manager, source_id=None):
    with manager.db.connect() as con:
        cfg, row = control(manager, con)
        tasks = [dict(r) for r in con.execute("SELECT id,status FROM feishu_tasks WHERE account=? AND status IN ('pending','running','stopping') ORDER BY created_at", ((cfg or {}).get('account_key',''),))]
        threads = {r['source']: dict(r) for r in con.execute('''SELECT source,COUNT(*) AS known_threads,
          SUM(upper_ms IS NULL) AS unchecked_threads,MIN(checked_at) AS oldest_checked_at,
          SUM(next_due<? AND upper_ms IS NOT NULL) AS due_threads,MIN(CASE WHEN next_due>0 AND upper_ms IS NOT NULL THEN next_due END) AS earliest_due FROM feishu_thread_coverage GROUP BY source''', (time.time(),))}
        waiting = [r[0] for r in con.execute('''SELECT p.source FROM feishu_sync_policy p
          JOIN feishu_sources s ON s.id=p.source JOIN feishu_sync_retry r ON r.source=p.source
          WHERE s.account=? AND p.state='sync' AND r.waiting=1 ORDER BY p.source''', ((cfg or {}).get('account_key',''),))]
    space = shutil.disk_usage(manager.db.db_path.resolve().parent)
    result = dict(row) if row else {'enabled': 0, 'revision': 0, 'interval_seconds': 300, 'thread_check_seconds': 86400, 'min_free_mib': 3072, 'blocked': None, 'next_due': 0}
    result.update(configured=bool(cfg), enabled=bool(result['enabled']), revision_token=revision(manager, cfg, row), free_mib=space.free // MIB, tasks=tasks)
    result['state'] = 'stopping' if any(t['status']=='stopping' for t in tasks) else result['blocked'] or ('running' if tasks else 'waiting') if result['enabled'] or tasks else result['blocked'] or 'off'
    for value in threads.values():value['overdue_seconds']=max(0,int(time.time()-(value.get('earliest_due') or time.time())))
    sources = manager.policy_list()
    result['waiting_sources'] = waiting
    if result['state']=='waiting' and waiting and len(waiting)==sum(p['state']=='sync' for p in sources):
        result['state']='waiting_for_user'
    if source_id is not None and not any(r['source_id'] == source_id for r in sources):
        raise FeishuError('input', '未知当前账号来源，请查看policy list')
    result['sources'] = [dict(p, threads=threads.get(p['source_id'], {'known_threads':0, 'unchecked_threads':0, 'oldest_checked_at':None, 'due_threads':0})) for p in sources if source_id is None or p['source_id'] == source_id]
    from .feishu_space_guard import blocked
    if blocked(manager):result.update(blocked='space',state='space')
    result['worker_error']=getattr(manager,'_worker_error',None)
    return result


def check_space(manager, *, explicit=False, con=None):
    from contextlib import nullcontext
    from .feishu_space_guard import blocked,set_blocked
    low=False;held=False
    with (nullcontext(con) if con is not None else manager.db.connect()) as current:
        # Serialize a request's space decision with an explicit resume commit.
        if con is None:current.execute('BEGIN IMMEDIATE')
        cfg,row=control(manager,current)
        low=shutil.disk_usage(manager.db.db_path.resolve().parent).free < (row['min_free_mib'] if row else 3072)*MIB
        if low:
            set_blocked(manager,True);manager._space_blocked=True
            if cfg:
                try:current.execute("UPDATE feishu_sync_control SET blocked='space' WHERE account=?",(cfg['account_key'],))
                except Exception:pass
        held=not explicit and (blocked(manager) or row and row['blocked']=='space')
    if low:raise FeishuError('space','档案卷空间不足，已保留进度；释放空间后明确继续')
    if held:raise FeishuError('space','空间阻塞尚未明确解除；释放空间后用auto start或sync继续')


def start(manager, token, *, interval_seconds=None, thread_check_seconds=None, min_free_mib=None):
    with manager.db.connect() as con:
        cfg, row = verify_control(manager, con, token)
    if not cfg:
        raise FeishuError('unconfigured', '请先完成接入和选择会话')
    values = {}
    for key, value, low, high in [('interval_seconds', interval_seconds, 60, 86400), ('thread_check_seconds', thread_check_seconds, 300, 86400), ('min_free_mib', min_free_mib, 3072, shutil.disk_usage(manager.db.db_path.resolve().parent).total // MIB - 1)]:
        value = row[key] if value is None else value
        if type(value) is not int or not low <= value <= high:
            raise FeishuError('input', key + '超出允许整数范围')
        values[key] = value
    manager._client(cfg).inspect()
    if shutil.disk_usage(manager.db.db_path.resolve().parent).free < values['min_free_mib'] * MIB:
        raise FeishuError('space', '空间未达到本次阈值，请先释放空间')
    with manager.db.connect() as con:
        con.execute('BEGIN IMMEDIATE')
        cfg, row = verify_control(manager, con, token)
        from .feishu_space_guard import blocked,set_blocked
        recovering=blocked(manager) or row['blocked']=='space'
        changed = recovering or not row['enabled'] or row['blocked'] or any(row[k] != v for k,v in values.items())
        # Explicit continue is the user's recovery decision, including source-level waits.
        con.execute("UPDATE feishu_sync_retry SET attempts=0,due=NULL,waiting=0 WHERE source IN (SELECT s.id FROM feishu_sources s JOIN feishu_sync_policy p ON p.source=s.id WHERE s.account=? AND p.state='sync')",(cfg['account_key'],))
        con.execute('UPDATE feishu_sync_control SET enabled=1,revision=revision+?,blocked=NULL,next_due=0,interval_seconds=?,thread_check_seconds=?,min_free_mib=? WHERE account=?', (int(bool(changed)), values['interval_seconds'], values['thread_check_seconds'], values['min_free_mib'], cfg['account_key']))
        if values['interval_seconds']!=row['interval_seconds'] or values['thread_check_seconds']!=row['thread_check_seconds']:
            con.execute('''UPDATE feishu_thread_coverage SET next_due=CASE WHEN upper_ms IS NULL OR checked_at IS NULL THEN 0 ELSE checked_at + CASE WHEN (SELECT MAX(f.created_ms) FROM feishu_message_metadata f WHERE f.source=feishu_thread_coverage.source AND f.thread_id=feishu_thread_coverage.thread_id AND (f.root_id IS NOT NULL OR f.parent_id IS NOT NULL))>=? THEN ? ELSE ? END END WHERE source IN (SELECT id FROM feishu_sources WHERE account=?)''',(time.time()*1000-7*86400000,values['interval_seconds'],values['thread_check_seconds'],cfg['account_key']))
        if changed:
            from .feishu_sync_store import reauthorize_work
            reauthorize_work(con,cfg,row['revision']+1)
        if recovering:
            try:set_blocked(manager,False);con.commit()
            except BaseException:set_blocked(manager,True);raise
    manager._space_blocked=False
    manager.wake.set()
    manager._worker_error=None
    tick(manager)
    return status(manager)


def stop(manager):
    with manager.db.connect() as con:
        con.execute('BEGIN IMMEDIATE')
        cfg, row = control(manager, con)
        if cfg:
            con.execute('UPDATE feishu_sync_control SET enabled=0,revision=revision+1 WHERE account=?', (cfg['account_key'],))
            con.execute("UPDATE feishu_tasks SET cancel_requested=1,status=CASE WHEN status IN ('pending','running') THEN 'stopping' ELSE status END WHERE account=? AND status IN ('pending','running','failed','partial')", (cfg['account_key'],))
            con.execute("UPDATE feishu_sources SET status='stopped' WHERE account=? AND status='running'", (cfg['account_key'],))
    manager.wake.set()
    return status(manager)


def tick(manager):
    now = time.time()
    with manager.db.connect() as con:
        con.execute('BEGIN IMMEDIATE')
        cfg, row = control(manager, con)
        if not cfg or not row['enabled'] or row['blocked']:
            return []
        main_due = row['next_due'] <= now
        token = revision(manager, cfg, row)
        if main_due:
            con.execute('UPDATE feishu_sync_control SET next_due=? WHERE account=?', (now + row['interval_seconds'], cfg['account_key']))
        sources = [r[0] for r in con.execute('''SELECT s.id FROM feishu_sources s JOIN feishu_sync_policy p ON p.source=s.id
          LEFT JOIN feishu_sync_retry r ON r.source=s.id
          WHERE s.account=? AND s.active=1 AND p.state='sync' AND COALESCE(r.waiting,0)=0
          AND (r.due IS NULL OR r.due<=?) AND (? OR r.due IS NOT NULL OR EXISTS(
          SELECT 1 FROM feishu_thread_coverage t WHERE t.source=s.id AND t.next_due<=?)) ORDER BY s.id''', (cfg['account_key'], now, int(main_due), now))]
    try:
        check_space(manager)
    except FeishuError:
        return []
    scheduled = []
    for sid in sources:
        try:
            scheduled.append(manager.start(sid, automatic=True, expected_revision=token))
        except FeishuError as exc:
            if exc.code in {'conflict', 'unconfigured', 'identity'}:
                break
            if exc.code == 'policy_blocked':
                continue
            raise
    return scheduled
