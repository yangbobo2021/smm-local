"""Explicit Feishu links and continuous source qualifications; no network."""
import json
import re
from urllib.parse import urlsplit

from .archive_protocol import digest

URL = re.compile(r"https://[^\s<>\"'\]\[（）()]+")


def targets(raw):
    found = set()
    def visit(value):
        if isinstance(value, dict):
            for item in value.values():
                visit(item)
        elif isinstance(value, list):
            for item in value:
                visit(item)
        elif isinstance(value, str):
            if value.lstrip().startswith(("{", "[")):
                try:
                    visit(json.loads(value))
                except ValueError:
                    pass
            for link in URL.findall(value):
                try:
                    parsed = urlsplit(link.rstrip(".,;，。；"))
                    host = (parsed.hostname or "").lower()
                    valid = not parsed.username and not parsed.password and parsed.port in (None, 443)
                except ValueError:
                    continue
                if not valid:
                    continue
                if host != "feishu.cn" and not host.endswith(".feishu.cn"):
                    continue
                parts = parsed.path.strip("/").split("/")
                if len(parts) == 2 and parts[0] in {"docx", "sheets", "base", "wiki"} and re.fullmatch(r"[A-Za-z0-9_-]+", parts[1]):
                    found.add(("bitable" if parts[0] == "base" else parts[0], parts[1]))
    visit(raw)
    return sorted(found)


def eligible(con, resource_id, *, current_only=False):
    historical = " AND l.historical=0" if current_only else ""
    return con.execute("SELECT l.*,s.account,s.chat_id,s.name,s.conversation_id,s.status FROM feishu_resource_links l JOIN feishu_sources s ON s.id=l.source WHERE l.resource_id=? AND s.active=1 AND s.visible=1 AND s.generation=l.generation" + historical + " ORDER BY l.source,l.message_id", (resource_id,)).fetchall()


def withdraw_unlinked(con):
    for row in con.execute("SELECT id,status FROM feishu_resources").fetchall():
        if not eligible(con, row["id"]) and row["status"] != "withdrawn":
            con.execute("UPDATE feishu_resources SET status='withdrawn',epoch=epoch+1 WHERE id=?", (row["id"],))
            con.execute("DELETE FROM feishu_knowledge_fts WHERE key=?", (row["id"],))


def sync_message(con, source, raw):
    mid = raw["message_id"]
    if raw.get("deleted"):
        con.execute("UPDATE feishu_resource_links SET historical=1 WHERE source=? AND generation=? AND message_id=?", (source["id"], source["generation"], mid))
        return
    wanted = set(targets(raw))
    for row in con.execute("SELECT * FROM feishu_resource_links WHERE source=? AND generation=? AND message_id=? AND parent_resource_id IS NULL", (source["id"], source["generation"], mid)).fetchall():
        if (row["target_type"], row["target_token"]) not in wanted:
            con.execute("DELETE FROM feishu_resource_links WHERE source=? AND generation=? AND message_id=? AND target_type=? AND target_token=?", (source["id"], source["generation"], mid, row["target_type"], row["target_token"]))
    for kind, token in wanted:
        rid = digest([source["account"], kind, token])
        con.execute("INSERT OR IGNORE INTO feishu_resources(id,account,type,token) VALUES(?,?,?,?)", (rid, source["account"], kind, token))
        con.execute("INSERT INTO feishu_resource_links(source,generation,message_id,target_type,target_token,resource_id,historical) VALUES(?,?,?,?,?,?,0) ON CONFLICT(source,generation,message_id,target_type,target_token) DO UPDATE SET historical=0", (source["id"], source["generation"], mid, kind, token, rid))
    con.execute("DELETE FROM feishu_resource_links WHERE source=? AND generation=? AND message_id=? AND parent_resource_id IS NOT NULL AND parent_resource_id NOT IN (SELECT resource_id FROM feishu_resource_links WHERE source=? AND generation=? AND message_id=? AND parent_resource_id IS NULL)", (source['id'],source['generation'],mid,source['id'],source['generation'],mid))
    withdraw_unlinked(con)
