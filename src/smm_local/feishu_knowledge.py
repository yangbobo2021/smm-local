"""One local facade for derived Feishu days and captured cloud resources."""
from collections import Counter
import json
import math
from uuid import uuid4

from .archive_protocol import digest
from .core import tokens, utcnow
from .feishu import Feishu
from .feishu_cli import FeishuError
from .feishu_knowledge_store import dumps, index
from .feishu_materials import eligible
from . import references


def integer(value, name, low=1, high=None):
    if type(value) is not int or value < low or (high is not None and value > high):
        raise FeishuError("input", f"{name}超出有效整数范围")
    return value


class Knowledge:
    def __init__(self, db, feishu=None):
        self.db = db
        self.feishu = feishu or Feishu(db)

    def source(self, con, source_id):
        row = con.execute("SELECT * FROM feishu_sources WHERE id=?", (source_id,)).fetchone()
        if not row or not row["active"] or not row["visible"]:
            raise FeishuError("reference", "飞书来源已移出或尚未恢复资格")
        return dict(row)

    def policy(self, con, sid):
        row = con.execute("SELECT * FROM feishu_knowledge_policy WHERE source=?", (sid,)).fetchone()
        return dict(row) if row else {"source": sid, "enabled": 0, "organized": 0, "revision": 0}

    def controls(self, con, source):
        cfg = self.feishu.config(con)
        return {"account_key": cfg["account_key"] if cfg else None,
                "configuration_revision": cfg["revision"] if cfg else 0,
                "source_generation": source["generation"],
                "policy_revision": self.policy(con, source["id"])["revision"]}

    def fence(self, con, source, expected):
        current = self.controls(con, source)
        if current != {k:v for k,v in expected.items() if k != "capture_policy_revision"} or source["account"] != current["account_key"]:
            raise FeishuError("conflict", "账号、来源或资料选择已变化，请刷新后重新操作")

    def set_policy(self, source_id, enabled, **expected):
        if type(enabled) is not bool:
            raise FeishuError("input", "enabled必须是布尔值")
        with self.db.connect() as con:
            con.execute("BEGIN IMMEDIATE")
            source = self.source(con, source_id)
            self.fence(con, source, expected)
            con.execute("INSERT INTO feishu_knowledge_policy(source,enabled,revision) VALUES(?,?,1) ON CONFLICT(source) DO UPDATE SET enabled=excluded.enabled,revision=revision+1", (source_id, int(enabled)))
        return self.materials(source_id)

    def materials(self, source_id=None):
        with self.db.connect() as con:
            sources = []
            for row in con.execute("SELECT * FROM feishu_sources ORDER BY id"):
                if source_id is not None and row["id"] != source_id:
                    continue
                source = dict(row)
                policy = self.policy(con, source["id"])
                sources.append({"source_id": source["id"], "name": source["name"],
                                "active": bool(source["active"]), "enabled": bool(policy["enabled"]),
                                "organized": bool(policy["organized"]), **self.controls(con, source)})
            if source_id is not None and not sources:
                raise FeishuError("input", "来源不存在")
            resources = []
            for row in con.execute("SELECT * FROM feishu_resources ORDER BY id"):
                links = [dict(e) for e in eligible(con, row["id"]) if source_id is None or e["source"] == source_id]
                if not links:
                    continue
                payload = json.loads(row["payload"]) if row["payload"] else None
                resources.append({"id": row["id"], "type": row["type"], "title": payload["title"] if payload else None,
                                  "status": row["status"], "error": row["error"], "version": row["version"],
                                  'capture_state':'partial' if row['status']=='ready' and payload and payload.get('coverage',{}).get('status')=='partial' else row['status'],
                                  "coverage": payload.get("coverage") if payload else "not_captured",
                                  "captured_at": payload.get("captured_at") if payload else None,
                                  "associations": links})
            tasks = [dict(r) for r in con.execute("SELECT * FROM feishu_knowledge_tasks ORDER BY created_at DESC LIMIT 20")]
            for task in tasks:
                task['source_boundaries'] = json.loads(task.pop('fences'))
                task["sources"] = json.loads(task["sources"])
                task["progress"] = json.loads(task["progress"])
                task['committed_sources']=sum(task['progress'].get(s)=='complete' for s in task['sources'])
                task['pending_sources']=sum(s not in task['progress'] for s in task['sources'])
                task['committed_resource_pages']=con.execute('SELECT count(*) FROM feishu_capture_pages WHERE task=?',(task['id'],)).fetchone()[0]
                task['phase']=task['kind'] if task['status']=='running' else task['status']
        return {"sources": sources, "resources": resources, "tasks": tasks,
                "archive_scope": "local", "update_mode": "manual"}

    def start(self, kind, source_id=None, *, require_dirty=False, **expected):
        if kind not in {"organize", "materials"}:
            raise FeishuError("input", "不支持的整理任务")
        cfg = self.feishu.config()
        if not cfg:
            raise FeishuError("unconfigured", "请先明确接入飞书")
        with self.db.connect() as con:
            con.execute("BEGIN IMMEDIATE")
            if source_id:
                sources = [self.source(con, source_id)]
                self.fence(con, sources[0], expected)
                if require_dirty and not con.execute('SELECT 1 FROM feishu_knowledge_dirty WHERE source=?',(source_id,)).fetchone():
                    return None  # A concurrent explicit stop consumed this work.
            else:
                if expected.get("account_key") != cfg["account_key"] or expected.get("configuration_revision") != cfg["revision"]:
                    raise FeishuError("conflict", "飞书配置已变化")
                sources = [dict(r) for r in con.execute("SELECT * FROM feishu_sources WHERE active=1 AND visible=1 AND account=? ORDER BY id", (cfg["account_key"],))]
            selected = []
            fences = {}
            for source in sources:
                policy = self.policy(con, source["id"])
                if kind == "materials":
                    from .feishu_sync_store import permitted
                    if not permitted(con,source['id']):
                        if source_id:raise FeishuError('policy_blocked','会话已暂停或排除，不读取关联资料')
                        continue
                    if not policy["enabled"]:continue
                if kind == "organize":
                    con.execute("INSERT INTO feishu_knowledge_policy(source,organized) VALUES(?,1) ON CONFLICT(source) DO UPDATE SET organized=1", (source["id"],))
                selected.append(source["id"])
                fences[source["id"]] = self.controls(con, source)
                if kind=='materials':
                    fences[source['id']]['capture_policy_revision']=con.execute('SELECT revision FROM feishu_sync_policy WHERE source=?',(source['id'],)).fetchone()[0]
            if not selected:
                raise FeishuError("input", "当前范围没有可整理或已允许读取资料的来源")
            prior = con.execute("SELECT * FROM feishu_knowledge_tasks WHERE kind=? AND account=? AND sources=? AND fences=? AND status IN ('pending','running') AND cancel_requested=0", (kind, cfg["account_key"], dumps(selected), dumps(fences))).fetchone()
            if prior:
                return dict(prior)
            task_id = uuid4().hex
            con.execute("INSERT INTO feishu_knowledge_tasks(id,kind,account,config_revision,sources,fences,status,created_at) VALUES(?,?,?,?,?,?,'pending',?)", (task_id, kind, cfg["account_key"], cfg["revision"], dumps(selected), dumps(fences), utcnow()))
            return dict(con.execute("SELECT * FROM feishu_knowledge_tasks WHERE id=?", (task_id,)).fetchone())

    def stop(self, task_id):
        with self.db.connect() as con:
            con.execute('BEGIN IMMEDIATE')
            found = con.execute('SELECT kind,sources FROM feishu_knowledge_tasks WHERE id=?',(task_id,)).fetchone()
            if found:
                con.execute("UPDATE feishu_knowledge_tasks SET cancel_requested=1,status='stopped',finished_at=? WHERE id=?", (utcnow(), task_id))
                if found['kind']=='organize':
                    for source_id in json.loads(found['sources']):
                        con.execute('DELETE FROM feishu_knowledge_dirty WHERE source=?',(source_id,))
        if not found:
            return self.feishu.stop(task_id)
        return {"id": task_id, "status": "stopped"}

    def _scope(self, scope, project_id, local):
        from . import federation
        from .document_search import _scope
        if scope not in {"all", "project"} or type(local) is not bool:
            raise FeishuError("input", "检索范围无效")
        project = self.feishu.project()
        pid = project["id"] if project else None
        if scope == "all":
            if project_id is not None:
                raise FeishuError("input", "all不能指定项目根")
            return bool(pid), None
        project_id = pid if project_id is None else integer(project_id, "project_id")
        if project_id is None:
            return False, None
        effective = self.db.effective_projects(project_id)
        ids = {p if type(p) is int else p["id"] for p in effective}
        config = federation.hub_config(self.db)
        reason = None
        if config and not local:
            try:
                info = federation._hub_info(config)
                snapshot = _scope(self.db, config, info, project_id, None)
                keys = {p["stable_key"]: p["id"] for p in self.db.projects()}
                ids = {keys[p["source_key"]] for p in snapshot["effective_projects"] if p.get("source") == "device" and p.get("owner") == config["device_id"] and p.get("source_key") in keys}
            except (federation.HubUnavailable, KeyError, ValueError) as exc:
                ids = {project_id}
                reason = str(exc)
        return pid in ids, reason

    def _issue(self, data):
        return self.feishu._issue({"kind": "feishu_knowledge", **data})

    def _snapshot_state(self, con, source_id, payload):
        live=con.execute('SELECT revision FROM feishu_sources WHERE id=?',(source_id,)).fetchone()
        dirty=con.execute('SELECT 1 FROM feishu_knowledge_dirty WHERE source=?',(source_id,)).fetchone()
        if not dirty and live and payload.get('source_revision')==live[0]:
            return 'ready'
        for task in con.execute("SELECT status,sources FROM feishu_knowledge_tasks WHERE kind='organize' ORDER BY created_at DESC"):
            if source_id in json.loads(task['sources']):
                return task['status'] if task['status'] in {'failed','stopped'} else 'pending_update'
        return 'pending_update'

    def _original_message(self, con, source, message_id):
        row=con.execute('SELECT id FROM feishu_message_metadata WHERE source=? AND message_id=?',(source['id'],message_id)).fetchone()
        if not row:
            return None
        messages=self.db.read(source['conversation_id'],include_message_ids=True,message_id=row[0])['messages']
        if not messages:
            return None
        item=dict(messages[0])
        item['reference']=references.issue(self.db,source['conversation_id'],[item])
        item.pop('_message_id',None);item.pop('source_key',None)
        return item

    def _assert_read_current(self, ref):
        with self.db.connect() as con:
            if ref['type']=='day':
                row=con.execute('SELECT id,source,generation,version FROM feishu_days WHERE id=?',(ref['id'],)).fetchone()
                if not row or row['version']!=ref['version']:
                    raise FeishuError('reference','每日片段版本已变化，请重新检索')
                source=self.source(con,row['source'])
                if source['generation']!=ref['generation'] or row['generation']!=ref['generation']:
                    raise FeishuError('reference','来源资格已变化')
            else:
                row=con.execute('SELECT id,version,epoch,published_epoch FROM feishu_resources WHERE id=?',(ref['id'],)).fetchone()
                if not row or row['version']!=ref['version'] or row['epoch']!=ref['epoch'] or row['published_epoch']!=row['epoch'] or not eligible(con,ref['id']):
                    raise FeishuError('reference','资料版本或连续来源资格已变化')

    def _associations(self, con, reference, resource_id, limit, page_token):
        from .feishu_segments import date_key
        links=[dict(e) for e in eligible(con,resource_id)]
        stamp=digest(links)
        offset=0
        if page_token:
            page=references.decode(self.db,page_token)
            if (page.get('kind')!='feishu_associations_page' or page.get('reference')!=reference
                    or page.get('links')!=stamp or page.get('limit')!=limit):
                raise FeishuError('pagination','资料关联范围或版本已变化，请重新展开')
            offset=integer(page.get('offset'),'offset',low=0)
            if offset>len(links):
                raise FeishuError('pagination','资料关联页超出当前范围')
        values=[]
        for link in links[offset:offset+limit]:
            source=self.source(con,link['source'])
            message=self._original_message(con,source,link['message_id'])
            metadata=message.get('feishu',{}) if message else {}
            values.append({**link,'locators':json.loads(link['locators']),
                           'date':date_key(metadata['create_time_ms']) if message else None,
                           'message_reference':message['reference'] if message else None})
        def token(position):
            return self.feishu._issue({'kind':'feishu_associations_page','reference':reference,
                                      'links':stamp,'limit':limit,'offset':position})
        return {'associations':values,'associations_total':len(links),
                'previous_associations_page_token':token(max(0,offset-limit)) if offset else None,
                'next_associations_page_token':token(offset+limit) if offset+limit<len(links) else None}

    def search(self, query, scope="project", project_id=None, local=False, limit=5, resource_only=False):
        integer(limit, "limit", high=50)
        if not isinstance(query, str) or not tokens(query):
            raise FeishuError("input", "查询词不能为空")
        allowed, reason = self._scope(scope, project_id, local)
        counts = {"day": 0, "resource": 0}
        results = []
        if allowed:
            terms = tokens(query)
            match = " OR ".join('"' + t.replace('"', '""') + '"' for t in terms)
            with self.db.connect() as con:
                from .archive_codec import Reader, raw_cursor
                reader=Reader(con)
                for kind in (["resource"] if resource_only else ["day", "resource"]):
                    # Qualification happens before the per-type candidate bound.
                    for hit in con.execute("SELECT key FROM feishu_knowledge_fts WHERE feishu_knowledge_fts MATCH ? AND kind=? ORDER BY bm25(feishu_knowledge_fts),key", (match, kind)):
                        key = hit[0]
                        if kind == "day":
                            row = raw_cursor(con).execute("SELECT d.*,s.account,s.name AS source_name,s.active,s.visible,s.generation AS live_generation FROM feishu_days d JOIN feishu_sources s ON s.id=d.source WHERE d.id=?", (key,)).fetchone()
                            if not row or not row["active"] or not row["visible"] or row["generation"] != row["live_generation"]:
                                continue
                            payload = reader.json_value(row["payload"])
                            matches = [m for m in payload["messages"] if set(tokens(m["text"])) & set(terms)]
                            item = {"kind": "day", "id": key, "source_id": row["source"], "date": row["date"], "version": row["version"],
                                    "coverage": payload["coverage"], "title": row['source_name']+' · '+row["date"], "text": "\n".join(m["text"] for m in matches),
                                    'source_name':row['source_name'],'account_key':row['account'],
                                    'snapshot_state':self._snapshot_state(con,row['source'],payload),
                                    'matched_messages':[{'message_id':m['feishu']['message_id'],'reference':m['reference']} for m in matches],
                                    "reference": self._issue({"type": "day", "id": key, "version": row["version"], "generation": row["generation"], "anchor": matches[0]["feishu"]["message_id"] if matches else None})}
                        else:
                            row = raw_cursor(con).execute("SELECT * FROM feishu_resources WHERE id=?", (key,)).fetchone()
                            links = eligible(con, key)
                            if not row or not row["payload"] or not links or row["published_epoch"] != row["epoch"]:
                                continue
                            payload = reader.json_value(row["payload"])
                            location = next((u["location"] for u in payload["units"] if set(tokens(u["text"])) & set(terms)), None)
                            item = {"kind": "resource", "id": key, "type": row["type"], "title": payload["title"],
                                    'account_key':row['account'],
                                    "version": row["version"], "text": payload["text"], "coverage": payload["coverage"], "captured_at": payload["captured_at"],
                                    "source_ids": sorted({e['source'] for e in links}),
                                    "status": row["status"], "error": row["error"], "location": location,
                                    "reference": self._issue({"type": "resource", "id": key, "version": row["version"], "epoch": row["epoch"], "location": location})}
                        item["archive_scope"] = "local"
                        results.append(item)
                        counts[kind] += 1
                        if counts[kind] == 100:
                            break
        # Same lexical BM25 formula as document_search; never send candidates out.
        counters = [Counter(tokens(r["text"])) for r in results]
        average = max(1, sum(sum(c.values()) for c in counters) / max(len(counters), 1))
        for item, counter in zip(results, counters):
            score = 0
            for term in set(tokens(query)):
                tf = counter[term]
                df = sum(term in c for c in counters)
                if tf:
                    score += math.log1p((len(counters)-df+.5)/(df+.5))*tf*2.2/(tf+1.2*(.25+.75*sum(counter.values())/average))
            item["rerank_score"] = score
            item["text"] = item["text"][:2000]
        results.sort(key=lambda h: (-h["rerank_score"], h["id"]))
        return {"results": [{**h, "rank": i+1} for i, h in enumerate(results[:limit])], "archive_scope": "local",
                "candidate_counts": counts, "candidate_limit_per_type": 100, "candidate_scope": "returned_candidates",
                "fallback_reason": reason, "scope": scope, "coverage": {"local": "saved_snapshots", "hub": "not_content_searched"}}

    def read(self, reference, page_token=None, limit=20, start=None, end=None, view="text", table_id=None,
             row_start=None, row_end=None, column_start=None, column_end=None, associations_page_token=None):
        integer(limit, "limit", high=50)
        previous_step=limit
        ref = references.decode(self.db, reference)
        if ref.get("kind") != "feishu_knowledge":
            raise FeishuError("reference", "请使用飞书资料检索的原样引用")
        options = {"limit": limit, "start": start, "end": end, "view": view, "table_id": table_id,
                   "row_start": row_start, "row_end": row_end, "column_start": column_start, "column_end": column_end}
        offset = None
        if page_token:
            page = references.decode(self.db, page_token)
            if page.get("kind") != "feishu_knowledge_page" or page.get("reference") != reference or page.get("options") != options:
                raise FeishuError("pagination", "分页对象或窗口已变化")
            offset = integer(page.get("offset"), "offset", low=0)
        with self.db.connect() as con:
            from .archive_codec import Reader,raw_cursor
            reader=Reader(con)
            if ref.get("type") == "day":
                if associations_page_token or view != "text" or any(v is not None for k,v in options.items() if k not in {"limit", "view"}):
                    raise FeishuError("input", "每日片段只接受消息分页")
                row = raw_cursor(con).execute("SELECT * FROM feishu_days WHERE id=?", (ref["id"],)).fetchone()
                if not row:
                    raise FeishuError("reference", "每日片段版本已变化，请重新检索")
                source = self.source(con, row["source"])
                if source["generation"] != row["generation"] or ref.get("generation") != row["generation"]:
                    raise FeishuError("reference", "来源资格已变化")
                if row['version'] != ref.get('version'):
                    if references.retention_changed(self.db,'day',row['id'],ref.get('version')):
                        raise FeishuError('retention_changed','飞书内容已按保留规则调整，请重新检索')
                    raise FeishuError('reference','每日片段版本已变化，请重新检索')
                structured=reader.structured(row["payload"])
                structured.restore(lambda p: len(p)==4 and p[0]=="messages" and p[2:]==["feishu","message_id"])
                payload=structured.data
                ids = [m["feishu"]["message_id"] for m in payload["messages"]]
                offset = offset if offset is not None else (ids.index(ref["anchor"]) if ref.get("anchor") in ids else 0)
                structured.restore(lambda p:not p or p[0]!="messages" or len(p)>1 and offset<=p[1]<offset+limit)
                result = {"kind": "day", "date": row["date"], "source_id": row["source"], "version": row["version"],
                          'source_name':source['name'],'account_key':source['account'],
                          **payload, "messages": payload["messages"][offset:offset+limit], "total_messages": len(ids),
                          "start": offset, "end": min(offset+limit,len(ids)),
                          'snapshot_state':self._snapshot_state(con,row['source'],payload)}
                related={mid for m in result['messages'] for mid in (m['feishu'].get('root_id'),m['feishu'].get('parent_id')) if mid and mid not in ids}
                result['related_messages']=[]
                result['missing_related_ids']=[]
                for mid in sorted(related):
                    original=self._original_message(con,source,mid)
                    if original:
                        result['related_messages'].append(original)
                    else:
                        result['missing_related_ids'].append(mid)
                total = len(ids)
            elif ref.get("type") == "resource":
                row = raw_cursor(con).execute("SELECT * FROM feishu_resources WHERE id=?", (ref["id"],)).fetchone()
                if not row or row["version"] != ref.get("version") or row["epoch"] != ref.get("epoch") or row["published_epoch"] != row["epoch"] or not row["payload"] or not eligible(con, ref["id"]):
                    raise FeishuError("reference", "资料版本或连续来源资格已变化")
                structured=reader.structured(row['payload'])
                structured.restore(lambda p:not p or p[0]!='text' and not (
                    len(p)>2 and (p[0]=='units' and p[2]=='text' or p[0]=='tables' and p[2]=='cells')))
                payload=structured.data
                result = {"kind": "resource", "id": row["id"], "type": row["type"], "version": row["version"],
                          'account_key':row['account'],
                          "title": payload["title"], "coverage": payload["coverage"], "captured_at": payload["captured_at"],
                          "consistency": payload["consistency"], "status": row["status"], "error": row["error"],
                          "tables": [{k:v for k,v in t.items() if k != "cells"} for t in payload["tables"]]}
                result.update(self._associations(con,reference,ref['id'],limit,associations_page_token))
                result['source_ids'] = sorted({e['source'] for e in eligible(con,ref['id'])})
                if view == "table":
                    if page_token or start is not None or end is not None:
                        raise FeishuError("input", "表格窗口不接受文字范围或页令牌")
                    table_id = table_id or (ref.get("location") or {}).get("table_id")
                    table = next((t for t in payload["tables"] if t["id"] == table_id), None)
                    if table is None:
                        raise FeishuError("input", "请从表格目录或命中位置取得table_id")
                    location = ref.get('location') or {}
                    r0 = integer(row_start if row_start is not None else location.get('row',1) if location.get('table_id') == table_id else 1, "row_start")
                    c0 = integer(column_start if column_start is not None else location.get('column',1) if location.get('table_id') == table_id else 1, "column_start")
                    r1 = integer(row_end if row_end is not None else min(r0+20, table["rows"]+1), "row_end")
                    c1 = integer(column_end if column_end is not None else min(c0+10, table["columns"]+1), "column_end")
                    if r1 < r0 or c1 < c0 or r1 > table["rows"]+1 or c1 > table["columns"]+1 or r1-r0 > 200 or c1-c0 > 50:
                        raise FeishuError("input", "表格窗口超出快照或单次范围")
                    table_index=next(i for i,t in enumerate(payload['tables']) if t['id']==table_id)
                    cells={i for i,c in enumerate(table['cells']) if r0<=c['row']<r1 and c0<=c['column']<c1}
                    structured.restore(lambda p: len(p)>3 and p[0]=='tables' and p[1]==table_index and p[2]=='cells' and p[3] in cells)
                    self._assert_read_current(ref)
                    return {**result, "table": {**table, "cells": [c for c in table["cells"] if r0 <= c["row"] < r1 and c0 <= c["column"] < c1]},
                            "window": {"row_start": r0,"row_end": r1,"column_start": c0,"column_end": c1}, "archive_scope": "local"}
                if view != "text" or any(v is not None for v in (table_id,row_start,row_end,column_start,column_end)):
                    raise FeishuError("input", "云资料只支持文字或表格读取，不提供伪造的原文件")
                text_length=structured.string_length(["text"])
                anchor = next((u["start"] for u in payload["units"] if u["location"] == ref.get("location")), 0)
                offset = offset if offset is not None else (integer(start,"start",low=0) if start is not None else anchor)
                final = integer(end,"end",low=0) if end is not None else min(text_length, offset+10000)
                if not offset <= final <= text_length or final-offset > 20000:
                    raise FeishuError("input", "文字范围无效或超过20000字符")
                units={i for i,u in enumerate(payload['units']) if u['end']>offset and u['start']<final}
                structured.restore(lambda p:len(p)>1 and p[0]=='units' and p[1] in units)
                # Cloud text is exactly the ordered units joined with LF. Read
                # only overlapping unit versions; the aggregate is for ranking,
                # not a second full-body decode for every small read window.
                pieces=[];cursor=0
                for i,unit in enumerate(payload['units']):
                    if unit['start']!=cursor or unit['end']<cursor:
                        raise ValueError('资料文字位置元数据损坏')
                    if i in units:
                        value=unit['text']
                        if len(value)!=unit['end']-unit['start']:
                            raise ValueError('资料文字长度与位置不符')
                        pieces.append(value[max(0,offset-unit['start']):min(len(value),final-unit['start'])])
                    if i+1<len(payload['units']) and offset<=unit['end']<final:
                        pieces.append('\n')
                    cursor=unit['end']+1
                if (cursor-1 if payload['units'] else 0)!=text_length:
                    raise ValueError('资料文字总长度与位置不符')
                text=''.join(pieces)
                if len(text)!=final-offset:raise ValueError('资料窗口未被已保存文字覆盖')
                result.update(text=text, start=offset, end=final, text_length=text_length,
                              locations=[u for u in payload["units"] if u["end"] > offset and u["start"] < final])
                total = final if end is not None else text_length
                previous_step=10000
                limit = final-offset
            else:
                raise FeishuError("reference", "未知飞书资料引用类型")
        def token(position):
            return self.feishu._issue({"kind":"feishu_knowledge_page", "reference":reference, "options":options, "offset":position})
        result.update(previous_page_token=token(max(0,offset-previous_step)) if offset and end is None else None,
                      next_page_token=token(offset+limit) if offset+limit < total else None, archive_scope="local")
        self._assert_read_current(ref)
        return result
