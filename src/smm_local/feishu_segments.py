"""UTC+08 civil dates and atomically published, rebuildable daily snapshots."""
from datetime import datetime, timedelta, timezone
import json

from .archive_protocol import digest
from .feishu_cli import FeishuError
from .feishu_knowledge_store import dumps, index
from . import references

BEIJING = timezone(timedelta(hours=8))


def date_key(milliseconds):
    if type(milliseconds) is not int or milliseconds < 0:
        raise FeishuError("protocol", "消息创建时间必须是非负整数毫秒")
    try:
        seconds, remainder = divmod(milliseconds, 1000)
        return (datetime.fromtimestamp(seconds, timezone.utc) + timedelta(milliseconds=remainder)).astimezone(BEIJING).date().isoformat()
    except (OverflowError, OSError, ValueError) as exc:
        raise FeishuError("protocol", "消息创建时间超出日期范围") from exc


def organize(manager, source_id, fence, *, cancelled=lambda: False):
    db = manager.db
    with db.connect() as con:
        source = manager.source(con, source_id)
        manager.fence(con, source, fence)
        rows = con.execute("SELECT f.*,m.text FROM feishu_message_metadata f JOIN messages m ON m.id=f.id WHERE f.source=? ORDER BY f.created_ms,f.message_id", (source_id,)).fetchall()
        source_revision = source["revision"]
    # Read/sign originals outside the write transaction; publication verifies the snapshot.
    original = db.read(source["conversation_id"], include_message_ids=True) if rows else {'messages':[]}
    originals = {m["_message_id"]: m for m in original["messages"]}
    days = {}
    for row in rows:
        if cancelled():
            raise FeishuError('stopped','每日整理任务已中止')
        item = dict(originals[row["id"]])
        item["reference"] = references.issue(db, source["conversation_id"], [item])
        item.pop("_message_id", None)
        item.pop("source_key", None)
        days.setdefault(date_key(row["created_ms"]), []).append(item)
    with db.connect() as con:
        con.execute("BEGIN IMMEDIATE")
        current = manager.source(con, source_id)
        manager.fence(con, current, fence)
        if cancelled():
            raise FeishuError('stopped','每日整理任务已中止，未发布晚到结果')
        if current["revision"] != source_revision:
            raise FeishuError("conflict", "整理期间消息已变化，保留待整理状态")
        live = []
        for date, messages in days.items():
            key = digest([source_id, source["generation"], date])
            live.append(key)
            # Diagnostic capture times must not manufacture new content versions.
            fingerprint = digest([[m["feishu"]["message_id"], m["feishu"]["version"], m["feishu"]["source_state"]] for m in messages])
            old = con.execute("SELECT * FROM feishu_days WHERE id=?", (key,)).fetchone()
            version = old["version"] + int(old["fingerprint"] != fingerprint) if old else 1
            payload = {"messages": messages, "coverage": "local_snapshot", "source_status": source["status"], "last_full": source["last_full"], 'source_revision':source_revision}
            con.execute("INSERT INTO feishu_days VALUES(?,?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET version=excluded.version,fingerprint=excluded.fingerprint,payload=excluded.payload", (key, source_id, source["generation"], date, version, fingerprint, dumps(payload)))
            index(con, key, "day", "\n".join(m["text"] for m in messages))
        stale = con.execute("SELECT id FROM feishu_days WHERE source=? AND generation=?", (source_id, source["generation"])).fetchall()
        for row in stale:
            if row[0] not in live:
                con.execute("DELETE FROM feishu_days WHERE id=?", (row[0],))
                con.execute("DELETE FROM feishu_knowledge_fts WHERE key=?", (row[0],))
        con.execute("DELETE FROM feishu_knowledge_dirty WHERE source=?", (source_id,))
    return len(days)
