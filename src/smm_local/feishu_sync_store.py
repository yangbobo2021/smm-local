"""Durable capture controls, separate from content and citation revisions."""
import json


SCHEMA = """
CREATE TABLE IF NOT EXISTS feishu_sync_policy(
 source TEXT PRIMARY KEY REFERENCES feishu_sources(id),
 state TEXT NOT NULL CHECK(state IN ('sync','paused','excluded')),
 revision INTEGER NOT NULL DEFAULT 1, needs_confirmation INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS feishu_sync_control(
 account TEXT PRIMARY KEY, revision INTEGER NOT NULL DEFAULT 1,
 enabled INTEGER NOT NULL DEFAULT 0, interval_seconds INTEGER NOT NULL DEFAULT 300,
 thread_check_seconds INTEGER NOT NULL DEFAULT 86400, min_free_mib INTEGER NOT NULL DEFAULT 3072,
 blocked TEXT, next_due REAL NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS feishu_sync_coverage(
 source TEXT PRIMARY KEY REFERENCES feishu_sources(id), main_upper_ms INTEGER,
 last_incremental TEXT, last_full_upper_ms INTEGER);
CREATE TABLE IF NOT EXISTS feishu_thread_coverage(
 source TEXT NOT NULL, thread_id TEXT NOT NULL, upper_ms INTEGER,
 checked_at REAL, next_due REAL NOT NULL DEFAULT 0, PRIMARY KEY(source,thread_id));
CREATE TABLE IF NOT EXISTS feishu_sync_task(
 task TEXT PRIMARY KEY, mode TEXT NOT NULL, control_revision INTEGER NOT NULL,
 policies TEXT NOT NULL, automatic INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS feishu_sync_import(
 id TEXT PRIMARY KEY, account TEXT NOT NULL, payload TEXT NOT NULL,
 versions TEXT NOT NULL, file_sha256 TEXT NOT NULL, files TEXT NOT NULL);
"""


def initialize(con):
    con.executescript(SCHEMA)
    ensure(con)


def ensure(con):
    """One-way, idempotent migration; a task stop is never a resume grant."""
    for row in con.execute('SELECT * FROM feishu_sources WHERE id NOT IN (SELECT source FROM feishu_sync_policy)').fetchall():
        prior = con.execute('SELECT status,cancel_requested FROM feishu_tasks WHERE id=?',(row['round_id'],)).fetchone()
        if prior is None:
            prior=con.execute('SELECT t.status,t.cancel_requested FROM feishu_tasks t,json_each(t.sources) j WHERE t.account=? AND j.value=? ORDER BY t.created_at DESC,t.id DESC LIMIT 1',(row['account'],row['id'])).fetchone()
        ambiguous_stop = row['status']=='stopped' or prior and (prior['status'] in {'stopping','stopped'} or prior['cancel_requested'])
        state = 'excluded' if not row['active'] else 'paused' if ambiguous_stop else 'sync'
        con.execute('INSERT INTO feishu_sync_policy VALUES(?,?,1,?)', (row['id'], state, int(state == 'paused')))
        upper = None
        task = con.execute('SELECT * FROM feishu_tasks WHERE id=?', (row['round_id'],)).fetchone()
        if task and task['status'] == 'complete' and row['phase'] == 'done' and row['status'] == 'complete':
            upper = task['upper_ms']
        con.execute('INSERT OR IGNORE INTO feishu_sync_coverage(source,main_upper_ms,last_full_upper_ms) VALUES(?,?,?)', (row['id'], upper, upper))
        for thread in con.execute('SELECT * FROM feishu_threads WHERE source=?', (row['id'],)).fetchall():
            thread_upper = upper if thread['done'] and task and thread['round_id'] == task['id'] else None
            con.execute('INSERT OR IGNORE INTO feishu_thread_coverage(source,thread_id,upper_ms) VALUES(?,?,?)', (row['id'], thread['thread_id'], thread_upper))
    cfg = con.execute('SELECT payload FROM feishu_configuration WHERE singleton=1').fetchone()
    if cfg:
        account = json.loads(cfg[0])['account_key']
        con.execute('INSERT OR IGNORE INTO feishu_sync_control(account) VALUES(?)', (account,))


def permitted(con, source):
    row = con.execute('SELECT state FROM feishu_sync_policy WHERE source=?', (source,)).fetchone()
    # Missing controls must never silently widen the old active flag.
    return bool(row and row[0] == 'sync')
