"""Fixed capture windows and thread coverage, committed with each input page."""
import json
import time

from .core import utcnow
from .feishu_cli import FeishuError
from .feishu_sync_store import ensure, permitted


SCHEMA = """
CREATE TABLE IF NOT EXISTS feishu_sync_round(
 task TEXT NOT NULL, source TEXT NOT NULL, mode TEXT NOT NULL,
 lower_ms INTEGER NOT NULL, policy_revision INTEGER NOT NULL,
 control_revision INTEGER NOT NULL, completed INTEGER NOT NULL DEFAULT 0,
 upper_ms INTEGER NOT NULL, audit_upper_ms INTEGER,
 PRIMARY KEY(task,source));
CREATE TABLE IF NOT EXISTS feishu_thread_turn(source TEXT NOT NULL,thread_id TEXT NOT NULL,last_turn INTEGER NOT NULL,PRIMARY KEY(source,thread_id));
CREATE TABLE IF NOT EXISTS feishu_thread_round(
 task TEXT NOT NULL, source TEXT NOT NULL, thread_id TEXT NOT NULL,
 last_reply_ms INTEGER, PRIMARY KEY(task,source,thread_id));
"""


def initialize(con):
    con.executescript(SCHEMA)
    columns = {r[1] for r in con.execute('PRAGMA table_info(feishu_sync_round)')}
    if 'upper_ms' not in columns:
        con.execute('ALTER TABLE feishu_sync_round ADD COLUMN upper_ms INTEGER')
        con.execute('UPDATE feishu_sync_round SET upper_ms=(SELECT upper_ms FROM feishu_tasks WHERE id=task)')
    if 'audit_upper_ms' not in columns:
        con.execute('ALTER TABLE feishu_sync_round ADD COLUMN audit_upper_ms INTEGER')


def create_round(con, task, source, *, full=False):
    ensure(con)
    p = con.execute('SELECT revision FROM feishu_sync_policy WHERE source=?', (source,)).fetchone()
    c = con.execute('SELECT revision FROM feishu_sync_control WHERE account=?', (task['account'],)).fetchone()
    w = con.execute('SELECT main_upper_ms FROM feishu_sync_coverage WHERE source=?', (source,)).fetchone()
    upper = w[0] if w else None
    mode = 'full' if full else 'baseline' if upper is None else 'incremental'
    lower = max(0, upper - 600000) if mode == 'incremental' else 0
    old = con.execute('''SELECT r.*,t.status,t.cancel_requested,s.phase,s.status AS source_status FROM feishu_sync_round r
      JOIN feishu_sources s ON s.id=r.source AND s.round_id=r.task
      JOIN feishu_tasks t ON t.id=r.task WHERE r.source=? AND t.id<>?
      AND t.status IN ('failed','partial') AND t.cancel_requested=0 AND t.config_revision=?
      AND r.policy_revision=? AND r.control_revision=?''', (source, task['id'], task['config_revision'], p[0], c[0])).fetchone()
    adopt = old and (not full or old['mode'] in {'full','baseline'})
    con.execute('INSERT OR IGNORE INTO feishu_sync_round(task,source,mode,lower_ms,policy_revision,control_revision,completed,upper_ms,audit_upper_ms) VALUES(?,?,?,?,?,?,0,?,?)', (task['id'], source, old['mode'] if adopt else mode, old['lower_ms'] if adopt else lower, p[0], c[0], old['upper_ms'] if adopt else task['upper_ms'], old['audit_upper_ms'] if adopt else None))
    if adopt:
        # The new request owns its larger bound; the failed request keeps its old bound.
        pending_verification = old['phase']=='done' and old['source_status']=='partial'
        con.execute("UPDATE feishu_sources SET round_id=?,error=NULL,phase=CASE WHEN ? THEN 'missing' ELSE phase END WHERE id=?", (task['id'], pending_verification, source))
        if pending_verification:
            con.execute("UPDATE feishu_message_metadata SET checked_round=NULL WHERE source=? AND source_state='unverified'",(source,))
        con.execute('UPDATE feishu_threads SET round_id=? WHERE source=? AND round_id=?', (task['id'], source, old['task']))
        con.execute('''INSERT OR IGNORE INTO feishu_thread_round SELECT ?,source,thread_id,last_reply_ms
          FROM feishu_thread_round WHERE task=? AND source=?''', (task['id'], old['task'], source))
        con.execute('''INSERT OR IGNORE INTO feishu_retention_prefixes(task,id,text)
          SELECT ?,id,text FROM feishu_retention_prefixes WHERE task=?''', (task['id'], old['task']))


def round_for(con, task, source):
    return con.execute('SELECT * FROM feishu_sync_round WHERE task=? AND source=?', (task, source)).fetchone()


def valid(con, task, source):
    r = round_for(con, task['id'], source)
    if not r:
        return permitted(con, source)  # Explicit old tasks are fenced at preparation.
    p = con.execute('SELECT revision,state FROM feishu_sync_policy WHERE source=?', (source,)).fetchone()
    c = con.execute('SELECT revision FROM feishu_sync_control WHERE account=?', (task['account'],)).fetchone()
    return bool(p and c and p['state'] == 'sync' and p['revision'] == r['policy_revision'] and c[0] == r['control_revision'])


def prepare(con, task, source):
    if not round_for(con, task['id'], source):
        # Persisted pre-012 requests retain their explicitly requested full range.
        create_round(con, task, source, full=True)
    row = con.execute('SELECT * FROM feishu_sources WHERE id=?', (source,)).fetchone()
    if row['round_id'] == task['id'] and row['phase'] == 'done':
        finish(con, task, row)
        advance(con, task, row)
    elif row['round_id'] != task['id']:
        r = round_for(con, task['id'], source)
        w = con.execute('SELECT main_upper_ms FROM feishu_sync_coverage WHERE source=?', (source,)).fetchone()
        # A previous owner may have established a baseline while this batch queued.
        if r['mode'] == 'baseline' and w and w[0] is not None:
            con.execute("UPDATE feishu_sync_round SET mode='incremental',lower_ms=? WHERE task=? AND source=?", (max(0, w[0]-600000), task['id'], source))


def milliseconds(raw):
    value = raw.get('create_time')
    if isinstance(value, str) and value.isdecimal():
        return int(value)
    raise FeishuError('protocol', '消息创建时间不是非负整数毫秒')


def fetch(manager, client, task, source, kind, container, row):
    with manager.db.connect() as con:
        r = round_for(con, task['id'], source['id'])
        previous = con.execute('SELECT * FROM feishu_thread_coverage WHERE source=? AND thread_id=?', (source['id'], container)).fetchone() if kind == 'thread' else None
        last = con.execute('SELECT last_reply_ms FROM feishu_thread_round WHERE task=? AND source=? AND thread_id=?', (task['id'], source['id'], container)).fetchone() if kind == 'thread' else None
    incremental = r['mode'] == 'incremental'
    thread_upper = previous['upper_ms'] if previous and incremental else None
    descending = kind == 'thread' and thread_upper is not None
    lower = r['lower_ms'] if kind == 'chat' else max(0, thread_upper - 600000) if descending else 0
    page = client.messages(kind, container, row['cursor'], task['upper_ms'], lower_ms=lower, sort_type='ByCreateTimeDesc' if descending else 'ByCreateTimeAsc')
    if not isinstance(page.get('items'), list) or type(page.get('has_more')) is not bool:
        raise FeishuError('protocol', '分页响应缺少明确覆盖信息')
    original = page['items']
    kept, crossed = [], False
    last_time = last[0] if last else None
    for item in original:
        if not isinstance(item, dict):
            raise FeishuError('protocol', '消息分页条目不是对象')
        created = milliseconds(item)
        root = kind == 'thread' and not item.get('root_id') and not item.get('parent_id')
        if descending and not root:
            if last_time is not None and created // 1000 > last_time // 1000:
                raise FeishuError('protocol', '话题回复跨秒顺序不符合倒序，未推进覆盖')
            last_time = created
            if created // 1000 < lower // 1000:
                crossed = True
        if lower <= created <= task['upper_ms']:
            kept.append(item)
    result = dict(page, items=kept)
    result['_original_ids'] = [item.get('message_id') for item in original]
    if crossed:
        # The complete boundary second, including ties across pages, has been checked.
        result['has_more'] = False
        result['page_token'] = None
    result['_sync'] = {'last_reply_ms': last_time}
    return result


def page_committed(con, task, source, kind, container, page):
    if kind == 'chat':
        if not page['has_more']:
            con.execute('''INSERT INTO feishu_sync_coverage(source,main_upper_ms,last_incremental)
              VALUES(?,?,?) ON CONFLICT(source) DO UPDATE SET main_upper_ms=MAX(COALESCE(main_upper_ms,0),excluded.main_upper_ms),last_incremental=excluded.last_incremental''', (source['id'], task['upper_ms'], utcnow()))
        # New roots must have an explicit unknown coverage, including empty threads.
        con.execute('''INSERT OR IGNORE INTO feishu_thread_coverage(source,thread_id)
          SELECT source,thread_id FROM feishu_threads WHERE source=?''', (source['id'],))
        return
    last = page.get('_sync', {}).get('last_reply_ms')
    con.execute('INSERT OR REPLACE INTO feishu_thread_round VALUES(?,?,?,?)', (task['id'], source['id'], container, last))
    if not page['has_more']:
        now = time.time()
        control = con.execute('SELECT * FROM feishu_sync_control WHERE account=?', (task['account'],)).fetchone()
        latest = con.execute('SELECT MAX(created_ms) FROM feishu_message_metadata WHERE source=? AND thread_id=? AND (root_id IS NOT NULL OR parent_id IS NOT NULL)', (source['id'], container)).fetchone()[0]
        interval = control['interval_seconds'] if latest is not None and latest >= now * 1000 - 7 * 86400000 else control['thread_check_seconds']
        con.execute('''INSERT INTO feishu_thread_coverage VALUES(?,?,?,?,?)
          ON CONFLICT(source,thread_id) DO UPDATE SET upper_ms=MAX(COALESCE(upper_ms,0),excluded.upper_ms),checked_at=excluded.checked_at,next_due=excluded.next_due''', (source['id'], container, task['upper_ms'], now, now + interval))


def incremental(con, task, source):
    r = round_for(con, task, source)
    return bool(r and r['mode'] == 'incremental')


def finish(con, task, source):
    r = round_for(con, task['id'], source['id'])
    live = con.execute('SELECT * FROM feishu_sources WHERE id=?', (source['id'],)).fetchone()
    if not r or live['phase'] != 'done':
        return
    con.execute('UPDATE feishu_sync_round SET completed=1,result_status=? WHERE task=? AND source=?', (live['status'],task['id'],source['id']))
    if r['mode'] != 'incremental' and live['status'] == 'partial':
        # Preserve the original historical obligation independently of the
        # next main window, so unavailable history cannot stall new messages.
        con.execute('UPDATE feishu_sync_round SET audit_upper_ms=COALESCE(audit_upper_ms,?) WHERE task=? AND source=?',(r['upper_ms'],task['id'],source['id']))
    if live['status'] == 'complete':
        audit_upper = r['upper_ms'] if r['mode'] != 'incremental' else r['audit_upper_ms']
        if audit_upper is not None:
            con.execute('UPDATE feishu_sync_coverage SET last_full_upper_ms=MAX(COALESCE(last_full_upper_ms,0),?) WHERE source=?', (audit_upper, source['id']))
            con.execute('UPDATE feishu_sync_round SET audit_upper_ms=NULL WHERE task=? AND source=?',(task['id'],source['id']))


def advance(con, task, source):
    """Finish an adopted fixed window before advancing this new request's bound."""
    r = round_for(con, task['id'], source['id'])
    request = con.execute('SELECT upper_ms FROM feishu_tasks WHERE id=?', (task['id'],)).fetchone()
    if not r or not request or r['upper_ms'] >= request[0]:
        return False
    mode = con.execute('SELECT mode FROM feishu_sync_task WHERE task=?', (task['id'],)).fetchone()
    full = mode and mode[0] == 'full'
    w = con.execute('SELECT main_upper_ms FROM feishu_sync_coverage WHERE source=?', (source['id'],)).fetchone()[0]
    con.execute('UPDATE feishu_sync_round SET upper_ms=?,mode=?,lower_ms=?,completed=0 WHERE task=? AND source=?', (request[0], 'full' if full else 'incremental', 0 if full else max(0, w-600000), task['id'], source['id']))
    con.execute("UPDATE feishu_sources SET round_id=NULL,phase='chat',cursor=NULL,seen_tokens='[]' WHERE id=?", (source['id'],))
    con.execute('DELETE FROM feishu_thread_round WHERE task=? AND source=?', (task['id'], source['id']))
    return True
