"""UTC+08 civil dates and atomically published immutable daily snapshots."""
from contextlib import nullcontext
import copy
from datetime import datetime, timedelta, timezone
import json

from .archive_protocol import digest
from .feishu_cli import FeishuError
from .feishu_knowledge_store import dumps, index
from . import references

BEIJING = timezone(timedelta(hours=8))


def date_key(milliseconds):
    if type(milliseconds) is not int or milliseconds < 0:
        raise FeishuError('protocol','消息创建时间必须是非负整数毫秒')
    try:
        seconds,remainder=divmod(milliseconds,1000)
        return (datetime.fromtimestamp(seconds,timezone.utc)+timedelta(milliseconds=remainder)).astimezone(BEIJING).date().isoformat()
    except (OverflowError,OSError,ValueError) as exc:
        raise FeishuError('protocol','消息创建时间超出日期范围') from exc


def _build(db,source,rows,cancelled):
    original=db.read(source['conversation_id'],include_message_ids=True,message_ids=[r['id'] for r in rows]) if rows else {'messages':[]}
    originals={m['_message_id']:m for m in original['messages']}
    days={}
    for row in rows:
        if cancelled():raise FeishuError('stopped','每日整理任务已中止')
        item=dict(originals[row['id']])
        item['reference']=references.issue(db,source['conversation_id'],[item])
        item.pop('_message_id',None);item.pop('source_key',None)
        days.setdefault(date_key(row['created_ms']),[]).append(item)
    return days


def _publish(con,source,days,dates=None):
    from .archive_codec import snapshot
    live=[]
    adjusted = {(r[0],r[1]) for r in con.execute('''SELECT f.message_id,c.old_version FROM feishu_retention_changes c
        JOIN feishu_message_metadata f ON c.identity=CAST(f.id AS TEXT)
        WHERE c.kind='message' AND f.source=?''',(source['id'],))}
    for date,messages in days.items():
        key=digest([source['id'],source['generation'],date]);live.append(key)
        fingerprint=digest([[m['feishu']['message_id'],m['feishu']['version']] for m in messages])
        old=con.execute('SELECT * FROM feishu_days WHERE id=?',(key,)).fetchone()
        same=False
        if old:
            previous=json.loads(old['payload'])['messages']
            same=[[m['feishu']['message_id'],m['feishu']['version']] for m in previous]==[[m['feishu']['message_id'],m['feishu']['version']] for m in messages]
        version=old['version']+int(not same) if old else 1
        payload={'messages':messages,'coverage':'local_snapshot','source_status':source['status'],
                 'last_full':source['last_full'],'source_revision':source['revision'],
                 'omitted_messages':sum(m['feishu'].get('retention',{}).get('state')=='omitted' for m in messages)}
        con.execute('INSERT INTO feishu_days VALUES(?,?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET version=excluded.version,fingerprint=excluded.fingerprint,payload=excluded.payload',
                    (key,source['id'],source['generation'],date,version,fingerprint,snapshot(con,dumps(payload))))
        if old and not same and any((m['feishu']['message_id'],m['feishu']['version']) in adjusted for m in previous):
            con.execute("INSERT OR REPLACE INTO feishu_retention_changes VALUES('day',?,?,?)",(key,str(old['version']),str(version)))
        index(con,key,'day','\n'.join(m['text'] for m in messages))
    for row in con.execute('SELECT id FROM feishu_days WHERE source=? AND generation=?',(source['id'],source['generation'])).fetchall():
        if row[0] not in live and (dates is None or con.execute('SELECT date FROM feishu_days WHERE id=?',(row[0],)).fetchone()[0] in dates):
            con.execute('DELETE FROM feishu_days WHERE id=?',(row[0],))
            con.execute('DELETE FROM feishu_knowledge_fts WHERE key=?',(row[0],))
    con.execute('DELETE FROM feishu_knowledge_dirty WHERE source=?',(source['id'],))
    con.execute('DELETE FROM feishu_knowledge_dirty_date WHERE source=?',(source['id'],))
    return len(days)


def publish_current(con,db,source_id,*,dirty_only=False):
    """Publish within the ingestion transaction; all reads use that same snapshot."""
    source=con.execute('SELECT * FROM feishu_sources WHERE id=?',(source_id,)).fetchone()
    policy=con.execute('SELECT organized FROM feishu_knowledge_policy WHERE source=?',(source_id,)).fetchone()
    if not source['active'] or not source['visible']:
        return
    existing = {r[0] for r in con.execute('SELECT date FROM feishu_days WHERE source=? AND generation=?',(source_id,source['generation']))}
    if (not policy or not policy[0]) and not existing:
        return
    view=copy.copy(db)
    view.connect=lambda:nullcontext(con)
    rows=con.execute('SELECT id,created_ms FROM feishu_message_metadata WHERE source=? ORDER BY created_ms,message_id',(source_id,)).fetchall()
    dates = _dirty_dates(con,source_id) if dirty_only else None
    if dates is not None:rows=[r for r in rows if date_key(r['created_ms']) in dates]
    days = _build(view,source,rows,lambda:False)
    if not policy or not policy[0]:
        days = {date:messages for date,messages in days.items() if date in existing}
    return _publish(con,source,days,dates)


def _dirty_dates(con,source_id):
    dates={r[0] for r in con.execute('SELECT date FROM feishu_knowledge_dirty_date WHERE source=?',(source_id,))}
    # Old dirty rows lack date metadata and conservatively rebuild once.
    return None if not dates or '*' in dates else dates


def organize(manager,source_id,fence,*,cancelled=lambda:False):
    db=manager.db
    with db.connect() as con:
        source=manager.source(con,source_id);manager.fence(con,source,fence)
        rows=con.execute('SELECT id,created_ms FROM feishu_message_metadata WHERE source=? ORDER BY created_ms,message_id',(source_id,)).fetchall()
        source_revision=source['revision']
        dates=_dirty_dates(con,source_id)
        if dates is not None:rows=[r for r in rows if date_key(r['created_ms']) in dates]
    from .feishu_scheduler import check_space
    check_space(manager.feishu)
    days=_build(db,source,rows,cancelled)
    with db.connect() as con:
        con.execute('BEGIN IMMEDIATE')
        current=manager.source(con,source_id);manager.fence(con,current,fence)
        if cancelled():raise FeishuError('stopped','每日整理任务已中止，未发布晚到结果')
        if current['revision']!=source_revision:raise FeishuError('organize_pending','整理期间有新消息，合并待办后重新整理')
        check_space(manager.feishu,con=con)
        return _publish(con,current,days,dates)
