"""Bounded user-only cloud reads; no exports, recursive drive walks or models."""
import json
import re
from urllib.parse import quote

from .archive_protocol import digest
from .core import utcnow
from .feishu_cli import FeishuError
from .feishu_knowledge_store import dumps, index
from .feishu_materials import eligible, withdraw_unlinked

RESOURCE_BYTES = 32 * 1024 * 1024
ROUND_BYTES = 256 * 1024 * 1024
MAX_VALUES = 1_000_000


def text_value(value):
    if value is None:
        return ""
    if type(value) is bool:
        return "true" if value else "false"
    if isinstance(value, (int, float, str)):
        return str(value)
    if isinstance(value, list):
        return "\n".join(text_value(v) for v in value)
    if isinstance(value, dict):
        for key in ("text", "content", "name", "value", "link"):
            if key in value:
                return text_value(value[key])
        return dumps(value)
    raise FeishuError("protocol", "资料字段值结构无效")


def column_name(number):
    result = ""
    while number:
        number, digit = divmod(number-1, 26)
        result = chr(65+digit)+result
    return result


def a1_box(value, rows, columns):
    """Normalize declared inclusive source ranges, without guessing indices."""
    value = value.replace('$','').upper()
    def column(letters):
        result = 0
        for letter in letters:
            result = result*26+ord(letter)-64
        return result
    cell = re.fullmatch(r'([A-Z]+)(\d+)(?::([A-Z]+)(\d+))?',value)
    whole_rows = re.fullmatch(r'(\d+):(\d+)',value)
    whole_columns = re.fullmatch(r'([A-Z]+):([A-Z]+)',value)
    if cell:
        c0,r0,c1,r1 = cell.groups();c0=column(c0);r0=int(r0);c1=column(c1) if c1 else c0;r1=int(r1) if r1 else r0
    elif whole_rows:
        r0,r1 = map(int,whole_rows.groups());c0,c1=1,columns
    elif whole_columns:
        c0,c1 = map(column,whole_columns.groups());r0,r1=1,rows
    else:
        raise FeishuError('protocol','表格结构范围不是可核验的A1范围')
    if not 1<=r0<=r1<=rows or not 1<=c0<=c1<=columns:
        raise FeishuError('protocol','表格结构范围超出已声明网格')
    return {'row_start':r0,'row_end':r1+1,'column_start':c0,'column_end':c1+1}


class Capture:
    def __init__(self, client, *, cancelled=None, checkpoint=None, round_bytes=0, resume=None):
        self.client = client
        self.cancelled = cancelled or (lambda: False)
        self.checkpoint = checkpoint or (lambda state: None)
        self.raw_bytes = 0
        self.round_bytes = round_bytes
        self.raw_digests = []
        self.units = []
        self.tables = []
        self.gaps = []
        self.values = 0
        self.started = utcnow()
        self.embedded = []
        self.resume = resume or {}
        self.use_cached_blocks = False

    def get(self, path, params=None):
        if self.cancelled():
            raise FeishuError("stopped", "资料任务或读取选择已中止")
        cache_key = dumps([path,params])
        if self.use_cached_blocks and path.endswith('/blocks') and cache_key in self.resume.get('pages',{}):
            cached=self.resume['pages'][cache_key]
            self.raw_digests.append(digest(cached))
            return cached  # Provenance includes reuse; newly saved byte counts do not.
        args = ["api", "GET", path, "--as", "user"]
        if params:
            args += ["--params", dumps(params)]
        return self.response(args,path,params)

    def response(self,args,path,params):
        if self.cancelled():
            raise FeishuError('stopped','资料读取已中止')
        data = self.client.call(args)
        size = len(dumps(data).encode())
        self.raw_bytes += size
        self.round_bytes += size
        if self.raw_bytes > RESOURCE_BYTES or self.round_bytes > ROUND_BYTES:
            raise FeishuError("budget", "资料原始响应超过单资源或整轮预算")
        self.raw_digests.append(digest(data))
        # Full responses are persisted by the task, not printed or sent elsewhere.
        self.checkpoint({"path": path, "params": params, "response": data,
                         "raw_bytes": self.raw_bytes, "round_bytes": self.round_bytes})
        return data

    def records(self, token, table_id):
        offset, revision, seen, layout = 0, None, set(), None
        while True:
            data = self.response(['base','+record-list','--base-token',token,'--table-id',table_id,
                                  '--offset',str(offset),'--limit','100','--format','json','--as','user'],
                                 'cli:base/record-list/'+token+'/'+table_id,{'offset':offset,'limit':100})
            ids, fields, rows = data.get('record_id_list'),data.get('field_id_list'),data.get('data')
            types=data.get('field_type_list')
            context = data.get('query_context',{})
            if (not isinstance(ids,list) or not isinstance(fields,list) or not isinstance(rows,list)
                    or len(ids)!=len(rows) or len(set(fields))!=len(fields)
                    or not isinstance(types,list) or len(types)!=len(fields) or any(type(t) not in {int,str} for t in types)
                    or any(not isinstance(r,list) or len(r)!=len(fields) for r in rows)
                    or type(data.get('has_more')) is not bool
                    or context.get('field_scope')!='all_fields' or context.get('record_scope')!='all_records'):
                raise FeishuError('protocol','多维表格记录矩阵或完整范围无效')
            current_revision = data.get('rev')
            current_layout=list(zip(fields,types))
            if layout is not None and current_layout!=layout:
                raise FeishuError('version','多维表格分页期间字段身份或类型变化')
            layout=current_layout
            if revision is not None and current_revision != revision:
                raise FeishuError('version','多维表格记录分页期间版本变化')
            revision = current_revision
            if any(not isinstance(rid,str) or rid in seen for rid in ids) or (data['has_more'] and not ids):
                raise FeishuError('pagination','多维表格记录重复或无进展')
            seen.update(ids)
            yield [{'record_id':rid,'fields':dict(zip(fields,values))} for rid,values in zip(ids,rows)],fields,types,revision
            if not data['has_more']:
                return
            offset += len(ids)

    def pages(self, path, params=None, field="items"):
        cursor = None
        seen_tokens = set()
        seen_items = set()
        while True:
            args = {"page_size": 100, **(params or {})}
            if cursor:
                args["page_token"] = cursor
            data = self.get(path, args)
            items = data.get(field)
            if not isinstance(items, list) or type(data.get("has_more")) is not bool:
                raise FeishuError("protocol", "资料分页结构不完整")
            fingerprint = digest(items)
            if data["has_more"] and (not items or fingerprint in seen_items):
                raise FeishuError("pagination", "资料分页无进展")
            seen_items.add(fingerprint)
            yield items
            if not data["has_more"]:
                return
            cursor = data.get("page_token")
            if not isinstance(cursor, str) or not cursor or cursor in seen_tokens:
                raise FeishuError("pagination", "资料分页游标无效或重复")
            seen_tokens.add(cursor)

    def unit(self, text, location):
        if not isinstance(text, str):
            raise FeishuError("protocol", "资料正文不是文字")
        text = text.replace("\r\n", "\n").replace("\r", "\n")
        self.units.append({"text": text, "location": location})

    def finish(self, title, before, after):
        if before is not None and after is not None and before != after:
            raise FeishuError("version", "读取期间云资料版本变化，请重新更新；未发布混合版本")
        cursor = 0
        for unit in self.units:
            unit.update(start=cursor, end=cursor+len(unit["text"]))
            cursor = unit["end"]+1
        result = {"title": str(title), "text": "\n".join(u["text"] for u in self.units),
                  "units": self.units, "tables": self.tables, "coverage": {"status": "partial" if self.gaps else "readable_content", "gaps": self.gaps},
                  "consistency": "version_verified" if before is not None and after == before else "not_verified",
                  "platform_version": after, "capture_started_at": self.started, "captured_at": utcnow(),
                  "raw_response_sha256": self.raw_digests, "embedded": self.embedded}
        if len(dumps(result).encode()) > RESOURCE_BYTES:
            raise FeishuError("budget", "规范资料结果超过单资源32MiB预算")
        return result

    def docx(self, token):
        path = "/open-apis/docx/v1/documents/"+quote(token, safe="")
        meta = self.get(path)["document"]
        if meta.get('document_id')!=token:
            raise FeishuError('identity','文档元数据属于其他资源')
        self.use_cached_blocks = meta.get('revision_id') is not None and meta.get('revision_id') == self.resume.get('doc_revision')
        blocks=[]
        for page in self.pages(path+"/blocks", {"document_revision_id": -1}):
            if len(blocks)+len(page)>20000:
                raise FeishuError("budget", "文档超过20000块预算")
            blocks.extend(page)
        by_id = {b["block_id"]: b for b in blocks}
        if len(by_id) != len(blocks):
            raise FeishuError("protocol", "文档内容块重复")
        def block_text(block, visiting=None):
            visiting = set() if visiting is None else visiting
            bid = block["block_id"]
            if bid in visiting:
                raise FeishuError("protocol", "文档块关系循环")
            visiting = visiting | {bid}
            pieces = []
            for body in block.values():
                if isinstance(body, dict) and isinstance(body.get("elements"), list):
                    for element in body["elements"]:
                        if "text_run" in element:
                            pieces.append(element["text_run"].get("content", ""))
                        elif "mention_doc" in element:
                            pieces.append(element["mention_doc"].get("title", ""))
                        else:
                            self.gaps.append({"block_id":bid, "reason":"unsupported_inline"})
            for child in block.get("children", []):
                if child not in by_id:
                    raise FeishuError("protocol", "文档缺少引用的子块")
                pieces.append(block_text(by_id[child], visiting))
            return "\n".join(p for p in pieces if p)
        table_descendants = set()
        for block in blocks:
            if "table" not in block:
                continue
            table = block["table"]
            prop = table.get("property", {})
            rows, columns = prop.get("row_size"), prop.get("column_size")
            cells = table.get("cells", [])
            if type(rows) is not int or type(columns) is not int or rows < 0 or columns < 1 or len(cells) != rows*columns:
                raise FeishuError("protocol", "文档表格行列或单元格不完整")
            normalized = []
            def collect(bid):
                if bid in table_descendants:
                    return
                if bid not in by_id:
                    raise FeishuError("protocol", "文档表格子块缺失")
                table_descendants.add(bid)
                for child in by_id[bid].get("children", []):
                    collect(child)
            for offset, bid in enumerate(cells):
                collect(bid)
                value = block_text(by_id[bid])
                row, col = offset//columns+1, offset%columns+1
                loc = {"block_id":bid, "table_id":block["block_id"], "row":row, "column":col}
                normalized.append({"row":row, "column":col, "value":value, "block_id":bid})
                self.unit(value, loc)
            self.tables.append({"id":block["block_id"], "name":"文档表格", "rows":rows, "columns":columns, "cells":normalized, "coordinate_kind":"grid"})
        for block in blocks:
            if block["block_id"] in table_descendants or "table" in block:
                continue
            direct = {**block, "children": []}
            value = block_text(direct)
            if value:
                self.unit(value, {"block_id":block["block_id"]})
            elif not any(k in block for k in ("page", "table_cell")):
                supported = False
                for field, kind in (("sheet", "sheets"), ("bitable", "bitable")):
                    embedded = block.get(field)
                    if isinstance(embedded, dict) and isinstance(embedded.get("token"), str):
                        self.embedded.append({"type":kind, "token":embedded["token"].split("_",1)[0], "block_id":block["block_id"]})
                        supported = True
                self.gaps.append({"block_id":block["block_id"], "reason":"embedded_resource_separate" if supported else "unsupported_block"})
        # Canonical reading order follows explicit children, independently of API page order.
        positions = {u['location']['block_id']:u for u in self.units}
        ordered, visited = [], set()
        child_ids = {c for b in blocks for c in b.get('children',[])} | {c for b in blocks for c in b.get('table',{}).get('cells',[])}
        def walk(bid,ancestors=()):
            if bid in ancestors:
                raise FeishuError('protocol','文档阅读层级循环')
            if bid in visited:
                return
            if bid not in by_id:
                raise FeishuError('protocol','文档阅读层级缺块')
            visited.add(bid)
            block=by_id[bid]
            if bid in positions:
                ordered.append({**positions[bid],'ancestors':list(ancestors)})
            if 'table' in block:
                for cell_id in block['table'].get('cells',[]):
                    walk(cell_id,(*ancestors,bid))
                return
            if bid in table_descendants:
                return  # Cell text already includes its nested children exactly once.
            for child in block.get('children',[]):
                walk(child,(*ancestors,bid))
        for block in blocks:
            if block['block_id'] not in child_ids:
                walk(block['block_id'])
        if set(positions) != {u['location']['block_id'] for u in ordered}:
            raise FeishuError('protocol','文档正文存在不可达内容块')
        self.units = ordered
        after = self.get(path)["document"]
        return self.finish(meta.get("title", token), meta.get("revision_id"), after.get("revision_id"))

    def sheets(self, token):
        info_args = ['sheets','+workbook-info','--spreadsheet-token',token,'--format','json','--as','user']
        meta = self.response(info_args,'cli:sheets/workbook-info/'+token,None)
        if meta.get('token') != token:
            raise FeishuError('identity','电子表格元数据属于其他资源')
        directory = meta.get('sheets')
        if not isinstance(directory, list):
            raise FeishuError("protocol", "电子表格缺少工作表目录")
        sheet_ids=[sheet.get('sheet_id') for sheet in directory if isinstance(sheet,dict)]
        if len(sheet_ids)!=len(directory) or any(not isinstance(s,str) or not s for s in sheet_ids) or len(set(sheet_ids))!=len(sheet_ids):
            raise FeishuError('protocol','电子表格工作表身份无效或重复')
        for sheet in directory:
            sid = sheet["sheet_id"]
            rows, columns = sheet.get("row_count"), sheet.get("column_count")
            if type(rows) is not int or type(columns) is not int or rows < 0 or columns < 0:
                raise FeishuError("protocol", "工作表范围无效")
            self.values += rows*columns
            if self.values > MAX_VALUES:
                raise FeishuError("budget", "表格累计超过100万单元格预算")
            layout_args = ['sheets','+sheet-info','--spreadsheet-token',token,'--sheet-id',sid,
                           '--include','merges,hidden_rows,hidden_cols','--format','json','--as','user']
            layout = self.response(layout_args,'cli:sheets/sheet-info/'+token+'/'+sid,None)
            if layout.get('sheet_id') != sid:
                raise FeishuError('identity','工作表布局属于其他工作表')
            if layout.get('revision') is not None and meta.get('revision') is not None and str(layout['revision']) != str(meta['revision']):
                raise FeishuError('version','电子表格布局读取期间版本变化')
            hidden = sheet.get('is_hidden')
            if type(hidden) is not bool:
                raise FeishuError('protocol','工作表隐藏标记无效')
            def ranges(field, axis):
                values = layout.get(field)
                if not isinstance(values,list):
                    self.gaps.append({'table_id':sid,'reason':field+'_not_returned'})
                    return None
                result=[]
                for value in values:
                    name = value if isinstance(value,str) else value.get(axis,value.get('range')) if isinstance(value,dict) else None
                    if not isinstance(name,str):
                        self.gaps.append({'table_id':sid,'reason':field+'_unsupported_structure'})
                        return None
                    result.append(a1_box(name,rows,columns))
                return result
            hidden_rows = ranges('hidden_rows','rows')
            hidden_columns = ranges('hidden_columns','cols')
            merges = ranges('merged_cells','range')
            cells = []
            for r0 in range(1, rows+1, 200):
                r1 = min(rows, r0+199)
                for c0 in range(1, columns+1, 100):
                    c1 = min(columns,c0+99)
                    cell_range = f"{sid}!{column_name(c0)}{r0}:{column_name(c1)}{r1}"
                    endpoint = "/open-apis/sheets/v2/spreadsheets/"+quote(token,safe="")+"/values/"+quote(cell_range,safe="")
                    value_page = self.get(endpoint,{"valueRenderOption":"UnformattedValue"})
                    formula_page = self.get(endpoint,{"valueRenderOption":"Formula"})
                    for page in (value_page,formula_page):
                        if page.get('valueRange',{}).get('range')!=cell_range:
                            raise FeishuError('identity','单元格响应属于其他工作表或窗口')
                        if page.get('revision') is not None and meta.get('revision') is not None and str(page['revision']) != str(meta['revision']):
                            raise FeishuError('version','电子表格单元格读取期间版本变化')
                    values = value_page["valueRange"].get("values")
                    formulas = formula_page["valueRange"].get("values")
                    if any(not isinstance(grid,list) or len(grid)>r1-r0+1 or any(not isinstance(v,list) or len(v)>c1-c0+1 for v in grid) for grid in (values,formulas)):
                        raise FeishuError("protocol", "单元格窗口无效或越界")
                    for ri in range(r1-r0+1):
                        for ci in range(c1-c0+1):
                            value = values[ri][ci] if ri<len(values) and ci<len(values[ri]) else None
                            formula = formulas[ri][ci] if ri<len(formulas) and ci<len(formulas[ri]) else None
                            if value is None and formula is None:
                                continue
                            loc = {"table_id":sid,"sheet_id":sid,"row":r0+ri,"column":c0+ci}
                            cell = {"row":r0+ri,"column":c0+ci,"value":value,"formula":formula if isinstance(formula,str) and formula.startswith("=") else None}
                            cell.update(sheet_state='hidden' if hidden else 'visible',
                                        row_hidden=any(b['row_start']<=cell['row']<b['row_end'] for b in hidden_rows) if hidden_rows is not None else None,
                                        column_hidden=any(b['column_start']<=cell['column']<b['column_end'] for b in hidden_columns) if hidden_columns is not None else None,
                                        row_span=1,column_span=1)
                            for box in merges or []:
                                if box['row_start']<=cell['row']<box['row_end'] and box['column_start']<=cell['column']<box['column_end']:
                                    if (cell['row'],cell['column'])==(box['row_start'],box['column_start']):
                                        cell.update(row_span=box['row_end']-box['row_start'],column_span=box['column_end']-box['column_start'])
                                    else:
                                        cell['merged_into']={'row':box['row_start'],'column':box['column_start']}
                            cells.append(cell)
                            self.unit(text_value(value)+("\n"+cell["formula"] if cell["formula"] else ""),loc)
            self.tables.append({"id":sid,"name":sheet.get("sheet_name",sid),"rows":rows,"columns":columns,"cells":cells,
                                "hidden":hidden,"hidden_rows":hidden_rows,"hidden_columns":hidden_columns,
                                "merges":merges,"source_layout":layout,"coordinate_kind":"grid"})
        after = self.response(info_args,'cli:sheets/workbook-info/'+token,None)
        return self.finish(meta.get("title",token),meta.get("revision"),after.get("revision"))

    def bitable(self, token):
        path = "/open-apis/bitable/v1/apps/"+quote(token,safe="")
        meta = self.get(path).get("app", {})
        tables = [t for page in self.pages(path+"/tables") for t in page]
        for table in tables:
            tid = table["table_id"]
            endpoint = path+"/tables/"+quote(tid,safe="")
            fields = [f for page in self.pages(endpoint+"/fields") for f in page]
            if len({f["field_id"] for f in fields}) != len(fields):
                raise FeishuError("protocol", "多维表格字段重复")
            cells, records, seen = [], [], set()
            record_revision = None
            returned_fields, returned_types = [], []
            for page, returned_fields, returned_types, record_revision in self.records(token,tid):
                if set(returned_fields) != {f['field_id'] for f in fields}:
                    raise FeishuError('protocol','记录矩阵未完整覆盖已枚举字段')
                for record in page:
                    rid = record["record_id"]
                    if rid in seen or not isinstance(record.get("fields"),dict):
                        raise FeishuError("protocol", "多维表格记录重复或字段无效")
                    seen.add(rid);records.append(rid)
                    self.values += len(fields)
                    if self.values > MAX_VALUES:
                        raise FeishuError("budget", "多维表格累计超过100万字段值预算")
                    for ci, field in enumerate(fields,1):
                        name, fid = field["field_name"], field["field_id"]
                        values = record["fields"]
                        present = fid in values or name in values
                        value = values.get(fid, values.get(name))
                        loc = {"table_id":tid,"record_id":rid,"field_id":fid,"row":len(records),"column":ci}
                        cell = {"row":len(records),"column":ci,"record_id":rid,"field_id":fid,"field_name":name,
                                "field_type":field.get("type"),"value":value,"returned":present}
                        if field.get("type") == 17:
                            rendered = "\n".join(str(v.get("name", "")) for v in (value or []) if isinstance(v,dict))
                            self.gaps.append({**loc,"reason":"attachment_not_processed"})
                        else:
                            rendered = text_value(value)
                            if field.get('type') not in {1,2,3,4,5,7,11,13,15,18,19,20,21,1001,1002,1003,1004,1005}:
                                self.gaps.append({**loc,'reason':'field_type_not_interpreted','field_type':field.get('type')})
                        if not present:
                            self.gaps.append({**loc,"reason":"value_absent_or_not_visible"})
                        cells.append(cell)
                        self.unit(rendered,loc)
            self.tables.append({"id":tid,"name":table.get("name",tid),"rows":len(records),"columns":len(fields),"cells":cells,
                                "fields":fields,"record_ids":records,"record_revision":record_revision,
                                'record_field_types':dict(zip(returned_fields,returned_types)),"coordinate_kind":"record_field_sequence"})
        after = self.get(path).get("app", {})
        return self.finish(meta.get("name",token),meta.get("revision"),after.get("revision"))


def capture_source(jobs, task, source, fence):
    manager, db = jobs.knowledge, jobs.db
    def cancelled():
        if jobs.cancelled(task):
            return True
        with db.connect() as con:
            try:
                current = manager.source(con, source["id"])
                manager.fence(con,current,fence)
                from .feishu_sync_store import permitted
                p=con.execute('SELECT revision FROM feishu_sync_policy WHERE source=?',(source['id'],)).fetchone()
                return not manager.policy(con,source["id"])["enabled"] or not permitted(con,source['id']) or p['revision']!=fence.get('capture_policy_revision',p['revision'])
            except FeishuError:
                return True
    client = manager.feishu._client(cancelled=cancelled)
    with db.connect() as con:
        rows = [dict(r) for r in con.execute("SELECT DISTINCT r.* FROM feishu_resources r JOIN feishu_resource_links l ON l.resource_id=r.id WHERE l.source=? AND l.generation=? AND l.historical=0 ORDER BY r.id", (source["id"],source["generation"]))]
        con.execute("INSERT OR IGNORE INTO feishu_capture_budget(task) VALUES(?)",(task['id'],))
    failures, seen = [], set()
    while rows:
        row = rows.pop(0)
        if row['id'] in seen:
            continue
        seen.add(row['id'])
        if cancelled():
            raise FeishuError("stopped", "资料读取已中止")
        attempt_resource = row['id']
        with db.connect() as con:
            if not eligible(con,row['id'],current_only=True):
                continue
            done = con.execute("SELECT * FROM feishu_capture_done WHERE task=? AND resource=?",(task['id'],row['id'])).fetchone()
            if done and done['version']==row['version'] and done['epoch']==row['epoch']:
                continue
            budget = dict(con.execute("SELECT * FROM feishu_capture_budget WHERE task=?",(task['id'],)).fetchone())
            old_pages = con.execute("SELECT * FROM feishu_capture_pages WHERE task=? AND resource=? ORDER BY sequence",(task['id'],attempt_resource)).fetchall()
            con.execute("UPDATE feishu_resources SET status='reading',error=NULL WHERE id=?", (row["id"],))
        saved = {p['request']:json.loads(p['response']) for p in old_pages}
        revision = next((json.loads(p['response']).get('document',{}).get('revision_id') for p in old_pages if '/blocks' not in json.loads(p['request'])[0] and '/docx/' in json.loads(p['request'])[0]),None)
        def checkpoint(state):
            size = len(dumps(state['response']).encode())
            with db.connect() as con:
                con.execute('BEGIN IMMEDIATE')
                manager.fence(con,manager.source(con,source['id']),fence)
                if cancelled():
                    raise FeishuError('stopped','资料读取选择或任务已中止')
                prior = con.execute('SELECT COALESCE(SUM(raw_size),0),COALESCE(MAX(sequence),0) FROM feishu_capture_pages WHERE task=? AND resource=?',(task['id'],attempt_resource)).fetchone()
                total = con.execute('SELECT raw_bytes FROM feishu_capture_budget WHERE task=?',(task['id'],)).fetchone()[0]
                if prior[0]+size > RESOURCE_BYTES or total+size > ROUND_BYTES:
                    raise FeishuError('budget','资料响应超过单资源或整轮累计预算')
                from .archive_codec import snapshot
                con.execute('INSERT INTO feishu_capture_pages VALUES(?,?,?,?,?,?)',(task['id'],attempt_resource,prior[1]+1,snapshot(con,dumps([state['path'],state['params']])),snapshot(con,dumps(state['response'])),size))
                con.execute('UPDATE feishu_capture_budget SET raw_bytes=raw_bytes+? WHERE task=?',(size,task['id']))
        capture = Capture(client,cancelled=cancelled,checkpoint=checkpoint,round_bytes=budget['raw_bytes'],resume={'pages':saved,'doc_revision':revision})
        try:
            if row['type'].startswith('unsupported:'):
                raise FeishuError('unsupported','当前不支持此飞书资料类型，不读取上游')
            if row["type"] == "wiki":
                node = capture.get("/open-apis/wiki/v2/spaces/get_node",{"token":row["token"]})["node"]
                kind, token = node["obj_type"], node["obj_token"]
                if kind not in {"docx","sheet","sheets","bitable"}:
                    raise FeishuError("unsupported", "知识库指向本次不支持的资料类型")
                kind = "sheets" if kind == "sheet" else kind
                rid = digest([row["account"],kind,token])
                with db.connect() as con:
                    manager.fence(con,manager.source(con,source["id"]),fence)
                    con.execute("INSERT OR IGNORE INTO feishu_resources(id,account,type,token) VALUES(?,?,?,?)",(rid,row["account"],kind,token))
                    con.execute("UPDATE feishu_resource_links SET resource_id=? WHERE resource_id=?",(rid,row["id"]))
                    con.execute("UPDATE feishu_resources SET status='unread',error=NULL WHERE id=?",(row['id'],))
                    row = dict(con.execute("SELECT * FROM feishu_resources WHERE id=?",(rid,)).fetchone())
                if row['id'] in seen:
                    continue
                seen.add(row['id'])
            with db.connect() as con:
                con.execute('BEGIN IMMEDIATE')
                counted=con.execute('SELECT 1 FROM feishu_capture_attempted WHERE task=? AND resource=?',(task['id'],row['id'])).fetchone()
                if not counted:
                    number=con.execute('SELECT count(*) FROM feishu_capture_attempted WHERE task=?',(task['id'],)).fetchone()[0]
                    if number>=1000:
                        raise FeishuError('budget','本轮独立关联资料超过1000份预算')
                    con.execute('INSERT INTO feishu_capture_attempted VALUES(?,?)',(task['id'],row['id']))
                    con.execute('UPDATE feishu_capture_budget SET resources=? WHERE task=?',(number+1,task['id']))
            result = getattr(capture,row["type"])(row["token"])
            encoded = dumps(result)
            size = len(encoded.encode())
            fingerprint = digest({k:v for k,v in result.items() if k not in {"capture_started_at","captured_at","raw_response_sha256"}})
            with db.connect() as con:
                con.execute("BEGIN IMMEDIATE")
                manager.fence(con,manager.source(con,source["id"]),fence)
                current = con.execute("SELECT * FROM feishu_resources WHERE id=?",(row["id"],)).fetchone()
                if cancelled() or current["epoch"] != row["epoch"] or not eligible(con,row["id"],current_only=True):
                    raise FeishuError("conflict", "来源资格已变化，未发布晚到资料")
                budget = con.execute('SELECT result_bytes FROM feishu_capture_budget WHERE task=?',(task['id'],)).fetchone()[0]
                if budget+size>ROUND_BYTES:
                    raise FeishuError('budget','本轮规范结果超过256MiB累计预算')
                con.execute('UPDATE feishu_capture_budget SET result_bytes=result_bytes+? WHERE task=?',(size,task['id']))
                version = current["version"]+int(current["fingerprint"] != fingerprint)
                from .archive_codec import snapshot
                con.execute("UPDATE feishu_resources SET version=?,fingerprint=?,payload=?,published_epoch=epoch,status='ready',error=NULL WHERE id=?",(version,fingerprint,snapshot(con,encoded),row["id"]))
                con.execute('INSERT OR REPLACE INTO feishu_capture_done VALUES(?,?,?,?)',(task['id'],row['id'],version,row['epoch']))
                index(con,row["id"],"resource",result["text"])
                # One declared embedded-table level, tied to each direct parent association.
                if row['type']=='docx':
                    parents = con.execute("SELECT * FROM feishu_resource_links WHERE resource_id=? AND parent_resource_id=''",(row['id'],)).fetchall()
                    removed={r[0] for r in con.execute('SELECT resource_id FROM feishu_resource_links WHERE parent_resource_id=? AND historical=0',(row['id'],))}
                    con.execute('DELETE FROM feishu_resource_links WHERE parent_resource_id=? AND historical=0',(row['id'],))
                    for embedded in result.get('embedded',[]):
                        rid = digest([row['account'],embedded['type'],embedded['token']])
                        con.execute('INSERT OR IGNORE INTO feishu_resources(id,account,type,token) VALUES(?,?,?,?)',(rid,row['account'],embedded['type'],embedded['token']))
                        for link in parents:
                            con.execute('INSERT INTO feishu_resource_links(source,generation,message_id,target_type,target_token,resource_id,historical,parent_resource_id) VALUES(?,?,?,?,?,?,?,?) ON CONFLICT(source,generation,message_id,target_type,target_token,parent_resource_id) DO UPDATE SET historical=excluded.historical',(link['source'],link['generation'],link['message_id'],embedded['type'],embedded['token'],rid,link['historical'],row['id']))
                        rows.append(dict(con.execute('SELECT * FROM feishu_resources WHERE id=?',(rid,)).fetchone()))
                    withdraw_unlinked(con,removed)
        except (ValueError,KeyError,TypeError,AttributeError) as exc:
            error = exc if isinstance(exc,FeishuError) else FeishuError("protocol","云资料结构不完整，未发布新快照")
            failures.append(error.result())
            with db.connect() as con:
                con.execute("UPDATE feishu_resources SET status=?,error=? WHERE id=?",("unsupported" if error.code=="unsupported" else "failed",dumps(error.result()),row["id"]))
    if failures:
        raise FeishuError("partial","部分关联资料读取失败；请查看逐份状态")
