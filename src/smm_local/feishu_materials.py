"""Explicit Feishu links and continuous source qualifications; no network."""
import json
import re
from urllib.parse import urlsplit

from .archive_protocol import digest

URL = re.compile(r"https://[^\s<>\"'\]\[（）()]+")


def target_details(raw):
    found = {}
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
                link=link.rstrip(".,;，。；")
                try:
                    parsed = urlsplit(link)
                    host = (parsed.hostname or "").lower()
                    valid = not parsed.username and not parsed.password and parsed.port in (None, 443)
                except ValueError:
                    continue
                if not valid:
                    continue
                if host != "feishu.cn" and not host.endswith(".feishu.cn"):
                    continue
                parts = parsed.path.strip("/").split("/")
                if len(parts) == 2 and re.fullmatch(r'[A-Za-z][A-Za-z0-9_-]*',parts[0]) and re.fullmatch(r"[A-Za-z0-9_-]+", parts[1]):
                    kind='bitable' if parts[0]=='base' else parts[0] if parts[0] in {'docx','sheets','wiki'} else 'unsupported:'+parts[0]
                    found.setdefault((kind,parts[1]),set()).add(link)
    visit(raw)
    return {key:sorted(values) for key,values in sorted(found.items())}


def targets(raw):
    return list(target_details(raw))


def eligible(con, resource_id, *, current_only=False):
    historical = " AND l.historical=0" if current_only else ""
    return con.execute("SELECT l.*,s.account,s.chat_id,s.name,s.conversation_id,s.status FROM feishu_resource_links l JOIN feishu_sources s ON s.id=l.source WHERE l.resource_id=? AND s.active=1 AND s.visible=1 AND s.generation=l.generation" + historical + " ORDER BY l.source,l.message_id,l.parent_resource_id", (resource_id,)).fetchall()


def withdraw_unlinked(con, resource_ids=None):
    rows=con.execute('SELECT id,status FROM feishu_resources').fetchall() if resource_ids is None else [con.execute('SELECT id,status FROM feishu_resources WHERE id=?',(rid,)).fetchone() for rid in sorted(set(resource_ids))]
    for row in rows:
        if row is None:
            continue
        if not eligible(con, row["id"]) and row["status"] != "withdrawn":
            con.execute("UPDATE feishu_resources SET status='withdrawn',epoch=epoch+1 WHERE id=?", (row["id"],))
            con.execute("DELETE FROM feishu_knowledge_fts WHERE key=?", (row["id"],))


def sync_message(con, source, raw):
    mid = raw["message_id"]
    if raw.get("deleted"):
        con.execute("UPDATE feishu_resource_links SET historical=1 WHERE source=? AND generation=? AND message_id=?", (source["id"], source["generation"], mid))
        return
    details=target_details(raw)
    wanted = set(details)
    affected=set()
    for row in con.execute("SELECT * FROM feishu_resource_links WHERE source=? AND generation=? AND message_id=? AND parent_resource_id=''", (source["id"], source["generation"], mid)).fetchall():
        if (row["target_type"], row["target_token"]) not in wanted:
            affected.add(row['resource_id'])
            con.execute("DELETE FROM feishu_resource_links WHERE source=? AND generation=? AND message_id=? AND target_type=? AND target_token=? AND parent_resource_id=''", (source["id"], source["generation"], mid, row["target_type"], row["target_token"]))
    for kind, token in wanted:
        rid = digest([source["account"], kind, token])
        unsupported=kind.startswith('unsupported:')
        con.execute("INSERT OR IGNORE INTO feishu_resources(id,account,type,token,status,error) VALUES(?,?,?,?,?,?)", (rid, source["account"], kind, token,'unsupported' if unsupported else 'unread','当前不支持此飞书资料类型，不读取上游' if unsupported else None))
        con.execute("INSERT INTO feishu_resource_links(source,generation,message_id,target_type,target_token,resource_id,historical,locators) VALUES(?,?,?,?,?,?,0,?) ON CONFLICT(source,generation,message_id,target_type,target_token,parent_resource_id) DO UPDATE SET historical=0,locators=excluded.locators", (source["id"], source["generation"], mid, kind, token, rid,json.dumps(details[kind,token],ensure_ascii=False)))
    orphaned="source=? AND generation=? AND message_id=? AND parent_resource_id<>'' AND parent_resource_id NOT IN (SELECT resource_id FROM feishu_resource_links WHERE source=? AND generation=? AND message_id=? AND parent_resource_id='')"
    args=(source['id'],source['generation'],mid,source['id'],source['generation'],mid)
    affected.update(row[0] for row in con.execute('SELECT resource_id FROM feishu_resource_links WHERE '+orphaned,args))
    con.execute('DELETE FROM feishu_resource_links WHERE '+orphaned,args)
    withdraw_unlinked(con,affected)
