"""Local Feishu snapshots, durable pull tasks, and source qualifications."""
from __future__ import annotations

from datetime import datetime, timezone
import json
import os
from pathlib import Path
import threading
import time
from uuid import uuid4

from .archive_protocol import digest, sign
from .core import utcnow
from .feishu_cli import FeishuCLI, FeishuError
from . import references
from .support import _service_lock


SCHEMA = """
CREATE TABLE IF NOT EXISTS feishu_project (
 singleton INTEGER PRIMARY KEY CHECK(singleton=1), project_id INTEGER NOT NULL REFERENCES projects(id));
CREATE TABLE IF NOT EXISTS feishu_configuration (
 singleton INTEGER PRIMARY KEY CHECK(singleton=1), revision INTEGER NOT NULL, payload TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS feishu_directory (
 account TEXT NOT NULL, chat_id TEXT NOT NULL, name TEXT NOT NULL, kind TEXT NOT NULL,
 PRIMARY KEY(account,chat_id));
CREATE TABLE IF NOT EXISTS feishu_sources (
 id TEXT PRIMARY KEY, account TEXT NOT NULL, chat_id TEXT NOT NULL, name TEXT NOT NULL, kind TEXT NOT NULL,
 conversation_id INTEGER NOT NULL UNIQUE REFERENCES conversations(id),
 active INTEGER NOT NULL DEFAULT 1, visible INTEGER NOT NULL DEFAULT 1, generation INTEGER NOT NULL DEFAULT 1,
 revision INTEGER NOT NULL DEFAULT 0, status TEXT NOT NULL DEFAULT 'pending', error TEXT,
 round_id TEXT, phase TEXT NOT NULL DEFAULT 'chat', cursor TEXT, seen_tokens TEXT NOT NULL DEFAULT '[]',
 replays INTEGER NOT NULL DEFAULT 0, last_success TEXT, last_full TEXT,
 UNIQUE(account,chat_id));
CREATE TABLE IF NOT EXISTS feishu_threads (
 source TEXT NOT NULL REFERENCES feishu_sources(id), thread_id TEXT NOT NULL,
 round_id TEXT, done INTEGER NOT NULL DEFAULT 0, cursor TEXT, seen_tokens TEXT NOT NULL DEFAULT '[]',
 replays INTEGER NOT NULL DEFAULT 0, PRIMARY KEY(source,thread_id));
CREATE TABLE IF NOT EXISTS feishu_message_metadata (
 id INTEGER PRIMARY KEY REFERENCES messages(id), source TEXT NOT NULL REFERENCES feishu_sources(id),
 message_id TEXT NOT NULL, created_ms INTEGER NOT NULL, updated_ms INTEGER NOT NULL,
 msg_type TEXT NOT NULL, sender TEXT NOT NULL, root_id TEXT, parent_id TEXT, thread_id TEXT,
 source_state TEXT NOT NULL, version TEXT NOT NULL, raw TEXT NOT NULL,
 last_seen_round TEXT, checked_round TEXT, captured_at TEXT NOT NULL,
 UNIQUE(source,message_id));
CREATE TABLE IF NOT EXISTS feishu_tasks (
 id TEXT PRIMARY KEY, account TEXT NOT NULL, config_revision INTEGER NOT NULL, sources TEXT NOT NULL,
 status TEXT NOT NULL, cancel_requested INTEGER NOT NULL DEFAULT 0, upper_ms INTEGER NOT NULL,
 created_at TEXT NOT NULL, finished_at TEXT, error TEXT);
"""


def _json(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _size(value):
    if type(value) is not int or not 1 <= value <= 50:
        raise FeishuError("input", "每页数量必须为1到50的整数")
    return value


def _timestamp(ms):
    try:
        return datetime.fromtimestamp(ms / 1000, timezone.utc).isoformat()
    except (ValueError, OSError, OverflowError) as exc:
        raise FeishuError("protocol", "飞书消息时间超出可处理范围") from exc


def _text(raw):
    """Extract only declared text nodes, never JSON keys or resource identifiers."""
    kind = raw.get("msg_type", "unknown")
    if kind == 'interactive':
        from .feishu_card_text import extract
        return extract(raw)[0]
    if kind not in {"text", "post"}:
        return ""
    try:
        body = raw.get("body", {}).get("content", "{}")
        body = json.loads(body) if isinstance(body, str) else body
        if kind == "text":
            value = body["text"]
            if not isinstance(value, str):
                raise ValueError()
            return value.replace("\r\n", "\n").replace("\r", "\n")
        if not isinstance(body, dict):
            raise ValueError()
        versions = [body] if "content" in body else list(body.values())
        texts = []
        for post in versions:
            if not isinstance(post, dict) or not isinstance(post.get("content"), list):
                continue
            if isinstance(post.get("title"), str):
                texts.append(post["title"])
            for paragraph in post["content"]:
                if not isinstance(paragraph, list):
                    raise ValueError()
                line = []
                for node in paragraph:
                    if not isinstance(node, dict):
                        raise ValueError()
                    if node.get("tag") in {"text", "a"} and isinstance(node.get("text"), str):
                        line.append(node["text"])
                    elif node.get("tag") == "at" and isinstance(node.get("user_name"), str):
                        line.append("@" + node["user_name"])
                texts.append("".join(line))
        return "\n".join(texts).replace("\r\n", "\n").replace("\r", "\n")
    except (KeyError, TypeError, ValueError, AttributeError) as exc:
        raise FeishuError("protocol", "飞书文字消息结构无效，未跳过该消息或推进进度") from exc


class Feishu:
    def __init__(self, db, *, client_factory=None):
        self.db = db
        self.client_factory = client_factory or FeishuCLI
        self._controlled_runner = client_factory is not None
        self.shutdown = threading.Event()
        self.wake = threading.Event()
        self.worker = None
        self._thread_lock = threading.Lock()
        with db.connect() as con:
            con.executescript(SCHEMA)
            from .feishu_knowledge_store import initialize
            initialize(con)
            from .feishu_retention import initialize as initialize_retention
            initialize_retention(con)
            from .feishu_sync_store import initialize as initialize_sync
            initialize_sync(con)
            from .feishu_sync import initialize as initialize_rounds
            initialize_rounds(con)
            from .feishu_sync_errors import initialize as initialize_errors
            initialize_errors(con)
            from .feishu_sync_worker import initialize as initialize_worker
            initialize_worker(con)
            from .feishu_auth import initialize as initialize_auth
            initialize_auth(con)
        # Compatibility bootstrap occurs at subsystem initialization, not in a
        # later read-only preview. Existing identity/signing material is reused.
        references.material(db)
        if self.config():
            from .feishu_space_guard import ensure
            ensure(self)

    def config(self, con=None):
        if con is None:
            with self.db.connect() as connection:
                return self.config(connection)
        row = con.execute("SELECT * FROM feishu_configuration WHERE singleton=1").fetchone()
        return {**json.loads(row["payload"]), "revision": row["revision"]} if row else None

    def _client(self, config=None, cancelled=None):
        config = config or self.config()
        if not config:
            raise FeishuError("unconfigured", "尚未接入飞书，请在本机终端运行smm feishu configure")
        client = self.client_factory(config, cancelled=cancelled)
        from .feishu_sync_worker import before_request, request_failed, request_succeeded
        client.before_request = lambda args: before_request(self,args,cancelled or (lambda:self.shutdown.is_set()))
        client.on_failure = lambda args,error: request_failed(self,args,error)
        client.on_success = lambda args: request_succeeded(self,args)
        return client

    def project(self):
        with self.db.connect() as con:
            row = con.execute("SELECT project_id FROM feishu_project WHERE singleton=1").fetchone()
        return next((p for p in self.db.projects() if row and p["id"] == row[0]), None) if row else None

    def policy_list(self, state=None):
        from .feishu_policy import Policy
        return Policy(self).list(state)

    def policy_set(self, source_id, state, expected_revision):
        from .feishu_policy import Policy
        return Policy(self).set(source_id, state, expected_revision)

    def auto_status(self, source_id=None):
        from .feishu_scheduler import status
        return status(self, source_id)

    def auto_start(self, expected_revision, **settings):
        from .feishu_scheduler import start
        return start(self, expected_revision, **settings)

    def auto_stop(self):
        from .feishu_scheduler import stop
        return stop(self)

    def auto_tick(self):
        from .feishu_scheduler import tick
        return tick(self)

    def configure(self, cli, config_dir=None, profile=None):
        previous = self.config()
        path = Path(cli).expanduser()
        directory = Path(config_dir or os.environ.get("LARKSUITE_CLI_CONFIG_DIR") or "~/.lark-cli").expanduser()
        if not path.is_absolute() or not path.is_file() or not directory.is_absolute():
            raise FeishuError("dependency", "CLI和配置目录需要所在电脑的有效绝对路径")
        if os.name == "nt" and path.suffix.lower() != ".exe":
            raise FeishuError("dependency", "Windows请引用官方原生lark-cli.exe，不通过cmd/bat包装执行")
        proposal = {"cli": str(path.resolve()), "config_dir": str(directory.resolve()), "profile": profile,
                    "log_dir": str(self.db.db_path.resolve().parent / "feishu-cli-logs")}
        from .feishu_space_guard import ensure
        ensure(self)
        identity = self._client(proposal).inspect()
        proposal.update(identity)
        proposal["profile"] = profile or identity["app_id"]
        # Verify the explicit profile too: name lookup can differ from a default app.
        self._client(proposal).inspect()
        with self.db.connect() as con:
            con.execute("BEGIN IMMEDIATE")
            current = self.config(con)
            if (current or {}).get("revision") != (previous or {}).get("revision"):
                raise FeishuError("conflict", "检查期间飞书配置已变化，请重新检查后接入")
            if con.execute("SELECT 1 FROM plugin_sources WHERE id='feishu'").fetchone():
                raise FeishuError("conflict", "已有名为feishu的自定义来源，请先处理来源命名冲突")
            project = con.execute("SELECT project_id FROM feishu_project WHERE singleton=1").fetchone()
            if not project:
                pid = con.execute("INSERT INTO projects(name,kind,confirmed) VALUES('飞书','ordinary',1) RETURNING id").fetchone()[0]
                con.execute("INSERT INTO feishu_project VALUES(1,?)", (pid,))
            binding = ("cli", "config_dir", "profile", "account_key", "app_id", "user_id", "brand")
            unchanged = current and all(current.get(k) == proposal.get(k) for k in binding)
            saved_revision=con.execute('SELECT revision FROM feishu_binding_revision WHERE singleton=1').fetchone()[0]
            revision = current["revision"] if unchanged else max(saved_revision,(current or {}).get("revision",0))+1
            con.execute('UPDATE feishu_binding_revision SET revision=MAX(revision,?) WHERE singleton=1',(revision,))
            con.execute("INSERT INTO feishu_configuration VALUES(1,?,?) ON CONFLICT(singleton) DO UPDATE SET revision=excluded.revision,payload=excluded.payload", (revision, _json(proposal)))
            if not unchanged:
                con.execute('UPDATE feishu_sync_control SET enabled=0,revision=revision+1')
                con.execute("UPDATE feishu_tasks SET cancel_requested=1,status='stopped',error='账号配置已变化',finished_at=? WHERE status IN ('pending','running')", (utcnow(),))
                con.execute("UPDATE feishu_sources SET status='account_changed',error='旧账号快照；当前账号不能更新' WHERE account<>? AND active=1", (identity["account_key"],))
        return self.status()

    def status(self, check=False):
        config = self.config()
        with self.db.connect() as con:
            sources = []
            for row in con.execute("SELECT * FROM feishu_sources ORDER BY name,id"):
                source = dict(row)
                counts = con.execute("SELECT COUNT(*),SUM(m.text<>''),SUM(r.coverage NOT IN ('text','readable_text_nodes','card_text')) FROM feishu_message_metadata f JOIN messages m ON m.id=f.id JOIN feishu_retention r ON r.id=f.id WHERE f.source=?", (row["id"],)).fetchone()
                total, done = con.execute("SELECT COUNT(*),SUM(done) FROM feishu_threads WHERE source=?", (row["id"],)).fetchone()
                source.update(messages=counts[0], searchable_messages=counts[1] or 0,
                              unsupported_messages=counts[2] or 0, threads=total, threads_done=done or 0)
                for private in ("cursor", "seen_tokens"):
                    source.pop(private, None)
                sources.append(source)
            tasks = [dict(row) for row in con.execute("SELECT * FROM feishu_tasks ORDER BY created_at DESC LIMIT 20")]
            for task in tasks:
                task["sources"] = json.loads(task["sources"])
                task['work']=[dict(r) for r in con.execute("""SELECT r.source AS source_id,r.mode,r.lower_ms,r.upper_ms,r.audit_upper_ms AS historical_verification_upper_ms,r.completed,r.wait_until,r.result_status,r.error,
                  CASE WHEN s.round_id=r.task THEN s.phase WHEN r.completed THEN 'done' ELSE 'queued' END AS phase,
                  (SELECT COUNT(*) FROM feishu_message_metadata f WHERE f.source=r.source AND f.last_seen_round=r.task) AS committed_messages,
                  (SELECT COUNT(*) FROM feishu_threads t WHERE t.source=r.source AND t.round_id=r.task AND t.done=0) AS pending_threads,
                  q.attempts AS source_retries,q.due AS next_retry_at,q.waiting AS waiting_for_user
                  FROM feishu_sync_round r JOIN feishu_sources s ON s.id=r.source LEFT JOIN feishu_sync_retry q ON q.source=r.source WHERE r.task=?""",(task['id'],))]
        account = {k: config[k] for k in ("account_key", "app_id", "user_id", "user_name", "profile", "brand", "auth_state", "cli_version")} if config else None
        result = {"configured": bool(config), "project": self.project(), "account": account,
                  "archive_path": str(self.db.db_path.resolve()),
                  "cli_reference": {k: config[k] for k in ("cli", "config_dir", "profile")} if config else None,
                  "sources": sources, "tasks": tasks, "update_mode": "manual", "archive_scope": "local"}
        with self.db.connect() as con:
            protected=con.execute('SELECT COUNT(*) FROM feishu_retention WHERE legacy_protected=1').fetchone()[0]
        result['storage']={'rule_version':1,'legacy_protected_messages':protected,
            'entry':'smm feishu storage status；Web 飞书→存储',
            'new_bot_rule':'最多300个Unicode字符；按北京时间日/聊天/独立话题连续至少5条只留首尾',
            'legacy_rule':'已有正文默认保护，主动预览选择apply-retention后才缩减'}
        if check:
            from .feishu_auth import Auth
            result['authorization_check'] = Auth(self).check()
        from .feishu_auth import Auth
        result['auth'] = Auth(self).status()
        result['auto'] = self.auto_status()
        policies = {p['source_id']:p for p in self.policy_list()}
        for item in result['sources']:
            policy=policies.get(item['id'])
            if policy:item.update(sync_policy=policy['state'],policy_revision_token=policy['revision_token'],sync_coverage={k:policy[k] for k in ('main_upper_ms','last_incremental','last_full_upper_ms')},needs_confirmation=bool(policy['needs_confirmation']))
        result['update_mode'] = 'automatic' if result['auto']['enabled'] else 'manual_incremental'
        return result

    def _issue(self, payload):
        archive, key = references.material(self.db)
        return sign({"format": 1, "archive_id": archive, **payload}, key)

    def chats(self, page_token=None, limit=20):
        _size(limit)
        config = self.config()
        client = self._client(config)
        upstream = None
        if page_token:
            payload = references.decode(self.db, page_token)
            if payload.get("kind") != "feishu_directory" or payload.get("account") != config["account_key"] or payload.get("revision") != config["revision"]:
                raise FeishuError("pagination", "会话目录分页已失效，请重新刷新目录")
            upstream = payload.get("token")
        page = client.chats(upstream, limit)
        if page["has_more"] and (not page.get("page_token") or page["page_token"] == upstream):
            raise FeishuError("pagination", "飞书目录没有有效的下一页，未标记完整")
        with self.db.connect() as con:
            con.execute("BEGIN IMMEDIATE")
            if self.config(con)["revision"] != config["revision"]:
                raise FeishuError("conflict", "读取期间接入配置已变化，未保存本页目录")
            for row in page["items"]:
                con.execute("INSERT INTO feishu_directory VALUES(?,?,?,?) ON CONFLICT(account,chat_id) DO UPDATE SET name=excluded.name,kind=excluded.kind", (config["account_key"], row["chat_id"], row["name"], row["kind"]))
        token = self._issue({"kind": "feishu_directory", "account": config["account_key"], "revision": config["revision"], "token": page["page_token"]}) if page["has_more"] else None
        return {"items": page["items"], "has_more": page["has_more"], "page_token": token,
                "coverage": "partial" if page["has_more"] else "page_complete", "account_key": config["account_key"]}

    def add(self, chat_id):
        config = self.config()
        if not config:
            raise FeishuError("unconfigured", "请先接入飞书并刷新会话目录")
        with self.db.connect() as con:
            con.execute("BEGIN IMMEDIATE")
            if self.config(con)["revision"] != config["revision"]:
                raise FeishuError("conflict", "账号配置已变化，请重新刷新目录后选择")
            row = con.execute("SELECT * FROM feishu_directory WHERE account=? AND chat_id=?", (config["account_key"], chat_id)).fetchone()
            if not row:
                raise FeishuError("input", "请使用当前账号会话目录返回的可选会话ID")
            previous = con.execute("SELECT * FROM feishu_sources WHERE account=? AND chat_id=?", (config["account_key"], chat_id)).fetchone()
            if previous:
                source_id = previous["id"]
            else:
                project = con.execute("SELECT project_id FROM feishu_project WHERE singleton=1").fetchone()[0]
                source_id = "fs_" + digest([config["account_key"], chat_id])[:32]
                session = config["account_key"] + ":" + chat_id
                cid = con.execute("INSERT INTO conversations(source,source_session_id,source_path,project_id,title) VALUES('feishu',?,?,?,?) RETURNING id", (session, "feishu://" + session, project, row["name"])).fetchone()[0]
                con.execute("INSERT INTO feishu_sources(id,account,chat_id,name,kind,conversation_id) VALUES(?,?,?,?,?,?)", (source_id, config["account_key"], chat_id, row["name"], row["kind"], cid))
        from .feishu_sync_store import ensure
        with self.db.connect() as con:
            ensure(con)
        return next(s for s in self.status()["sources"] if s["id"] == source_id)

    def remove(self, source_id):
        policy = next((p for p in self.policy_list() if p['source_id'] == source_id), None)
        if not policy:
            raise FeishuError('input', '未知飞书来源，请从policy list取得来源ID')
        self.policy_set(source_id, 'excluded', policy['revision_token'])
        return {'source_id': source_id, 'status': 'removed', 'archive_retained': True, 'project': self.project()}

    def start(self, source_id=None, *, full=False, retry_failed=False, expected_revision=None, automatic=False):
        config = self.config()
        if not config:
            raise FeishuError("unconfigured", "请先接入飞书")
        from .feishu_scheduler import check_space,verify_control
        from .feishu_space_guard import blocked,set_blocked
        with self.db.connect() as con:
            if expected_revision is not None:verify_control(self,con,expected_revision)
            control=con.execute('SELECT * FROM feishu_sync_control WHERE account=?',(config['account_key'],)).fetchone()
        if not automatic and control['blocked'] in {'authorization','identity','dependency','internal'}:
            self._client(config).inspect()
        check_space(self,explicit=not automatic)
        with self.db.connect() as con:
            con.execute("BEGIN IMMEDIATE")
            if expected_revision is not None:verify_control(self,con,expected_revision)
            current=self.config(con)
            if not current or current["revision"] != config["revision"]:
                raise FeishuError("conflict", "账号配置已变化，请重新查看状态后更新")
            sources = [r[0] for r in con.execute("SELECT id FROM feishu_sources WHERE active=1 AND account=? ORDER BY id", (config["account_key"],))]
            from .feishu_sync_store import ensure, permitted
            ensure(con)
            if source_id and not permitted(con, source_id):
                raise FeishuError('policy_blocked', '会话已暂停或排除，请明确改变策略后再更新')
            sources = [sid for sid in sources if permitted(con, sid)]
            if source_id:
                if source_id not in sources:
                    raise FeishuError("identity", "来源未启用或不属于当前活动账号")
                sources = [source_id]
            if full and retry_failed:
                raise FeishuError('input', 'full与retry-failed不能同时使用')
            if retry_failed:
                sources = [sid for sid in sources if con.execute("SELECT 1 FROM feishu_sources WHERE id=? AND status IN ('failed','needs_authorization','partial')", (sid,)).fetchone()]
            if not sources:
                return {'status': 'no_work', 'sources': [], 'skipped_count':len([p for p in con.execute('SELECT p.source FROM feishu_sync_policy p JOIN feishu_sources s ON s.id=p.source WHERE s.account=?',(config['account_key'],))]), 'skipped': [{'source_id': p['source'], 'reason': p['state']} for p in con.execute('SELECT p.* FROM feishu_sync_policy p JOIN feishu_sources s ON s.id=p.source WHERE s.account=?', (config['account_key'],))]}
            control=con.execute('SELECT * FROM feishu_sync_control WHERE account=?',(config['account_key'],)).fetchone()
            recovering=not automatic and (blocked(self) or control['blocked']=='space')
            if recovering:
                con.execute('UPDATE feishu_sync_control SET revision=revision+1 WHERE account=?',(config['account_key'],))
                from .feishu_sync_store import reauthorize_work
                reauthorize_work(con,config,control['revision']+1)
            if not automatic:
                con.execute('UPDATE feishu_sync_control SET blocked=NULL WHERE account=?',(config['account_key'],))
                self._worker_error=None
                for sid in sources:con.execute('UPDATE feishu_sync_retry SET attempts=0,due=NULL,waiting=0 WHERE source=?',(sid,))
            control = con.execute('SELECT * FROM feishu_sync_control WHERE account=?', (config['account_key'],)).fetchone()
            policies = {r['source']: r['revision'] for r in con.execute('SELECT source,revision FROM feishu_sync_policy') if r['source'] in sources}
            mode = 'full' if full else 'incremental'
            requested_upper = int(time.time()) * 1000 + 999
            existing = con.execute("""SELECT t.* FROM feishu_tasks t JOIN feishu_sync_task m ON m.task=t.id
              WHERE t.account=? AND t.config_revision=? AND t.sources=? AND t.cancel_requested=0
              AND t.status IN ('pending','running','failed','partial') AND m.mode=? AND m.control_revision=? AND m.policies=?
              AND (t.upper_ms=? OR (?=1 AND t.status IN ('pending','running'))) ORDER BY t.created_at DESC LIMIT 1""",
              (config['account_key'], config['revision'], _json(sources), mode, control['revision'], _json(policies), requested_upper, int(automatic))).fetchone()
            if existing:
                task_id = existing["id"]
                con.execute("UPDATE feishu_tasks SET status=CASE WHEN status='running' THEN status ELSE 'pending' END,error=NULL,finished_at=NULL WHERE id=?", (task_id,))
                if existing["status"] in {"failed", "partial"}:
                    con.execute('UPDATE feishu_sync_round SET completed=0,error=NULL,wait_until=0 WHERE task=?',(task_id,))
                    con.execute("UPDATE feishu_sources SET phase=CASE WHEN phase='done' AND status='partial' THEN 'missing' ELSE phase END,replays=0 WHERE round_id=?", (task_id,))
                    con.execute("UPDATE feishu_threads SET replays=0 WHERE round_id=?", (task_id,))
                    con.execute("UPDATE feishu_message_metadata SET checked_round=NULL WHERE source_state='unverified' AND source IN (SELECT id FROM feishu_sources WHERE round_id=?)", (task_id,))
            else:
                task_id = uuid4().hex
                con.execute("INSERT INTO feishu_tasks(id,account,config_revision,sources,status,upper_ms,created_at) VALUES(?,?,?,?,'pending',?,?)", (task_id, config["account_key"], config["revision"], _json(sources), requested_upper, utcnow()))
                con.execute('INSERT INTO feishu_sync_task VALUES(?,?,?,?,?)', (task_id, mode, control['revision'], _json(policies), int(automatic)))
                from .feishu_sync import create_round
                task = dict(con.execute('SELECT * FROM feishu_tasks WHERE id=?', (task_id,)).fetchone())
                for sid in sources:
                    create_round(con, task, sid, full=full)
            if recovering:
                try:set_blocked(self,False);con.commit()
                except BaseException:set_blocked(self,True);raise
        if not automatic:self._space_blocked=False
        self.wake.set()
        return self.task(task_id)

    def task(self, task_id):
        with self.db.connect() as con:
            row = con.execute("SELECT * FROM feishu_tasks WHERE id=?", (task_id,)).fetchone()
        if not row:
            raise FeishuError("input", "未知任务ID，请从status取得任务ID")
        return {**dict(row), "sources": json.loads(row["sources"])}

    def stop(self, task_id):
        task = self.task(task_id)
        cfg = self.config()
        if cfg and task['account'] == cfg['account_key'] and task['config_revision'] == cfg['revision']:
            self.auto_stop()
            return {**self.task(task_id), 'stop_scope': 'current_account_messages', 'auto_enabled': False}
        with self.db.connect() as con:
            con.execute("UPDATE feishu_tasks SET cancel_requested=1,status=CASE WHEN status IN ('pending','running') THEN 'stopping' ELSE status END WHERE id=?", (task_id,))
            con.execute("UPDATE feishu_sources SET status='stopped' WHERE round_id=? AND status='running'", (task_id,))
        self.wake.set()
        return self.task(task_id)

    def start_worker(self):
        with self._thread_lock:
            if not self.worker or not self.worker.is_alive():
                self.shutdown.clear()
                from .archive_access import background
                self.worker = threading.Thread(target=lambda: background(self.run_pending,self.shutdown), name="smm-feishu-pull", daemon=True)
                self.worker.start()
        self.wake.set()

    def close(self):
        self.shutdown.set()
        self.wake.set()
        if self.worker:
            self.worker.join(timeout=65)

    def _cancelled(self, task, source=None):
        if self.shutdown.is_set():
            return True
        with self.db.connect() as con:
            row = con.execute("SELECT cancel_requested FROM feishu_tasks WHERE id=?", (task["id"],)).fetchone()
            config = self.config(con)
            if not row or row[0] or not config or config["revision"] != task["config_revision"]:
                return True
            if source:
                from .feishu_sync import valid
                if not valid(con, task, source['id']):
                    return True
                current = con.execute("SELECT active,generation FROM feishu_sources WHERE id=?", (source["id"],)).fetchone()
                if not current or not current[0] or current[1] != source["generation"]:
                    return True
        return False

    def _fence(self, con, task, source):
        from .feishu_sync import valid
        if not valid(con, task, source['id']):
            raise FeishuError('policy_blocked', '会话同步策略已改变，本页未发布')
        current = con.execute("SELECT * FROM feishu_sources WHERE id=?", (source["id"],)).fetchone()
        job = con.execute("SELECT * FROM feishu_tasks WHERE id=?", (task["id"],)).fetchone()
        config = self.config(con)
        if (not current or not current["active"] or current["generation"] != source["generation"]
                or not job or job["cancel_requested"] or not config
                or config["revision"] != task["config_revision"]):
            raise FeishuError("stopped", "来源资格、任务或账号已改变，未提交本页")
        return current

    def _index(self, con, source):
        current = con.execute("SELECT * FROM feishu_sources WHERE id=?", (source["id"],)).fetchone()
        if not current["active"] or not current["visible"]:
            con.execute("DELETE FROM conversation_fts WHERE rowid=?", (source["conversation_id"],))
            return
        from .feishu_scheduler import check_space
        check_space(self,con=con)
        self.db._reindex(con, source["conversation_id"])
        con.execute("UPDATE conversations SET title=? WHERE id=?", (current["name"], source["conversation_id"]))

    def _upsert(self, con, source, raw, task, thread=None, touched=None):
        if not isinstance(raw, dict) or not isinstance(raw.get("message_id"), str) or not raw["message_id"]:
            raise FeishuError("protocol", "飞书消息缺少稳定ID，未推进进度")
        if raw.get("chat_id") and raw["chat_id"] != source["chat_id"]:
            raise FeishuError("protocol", "历史页返回了其他会话消息，未推进进度")
        mid = raw["message_id"]
        old = con.execute("SELECT f.*,m.text FROM feishu_message_metadata f JOIN messages m ON m.id=f.id WHERE f.source=? AND f.message_id=?", (source["id"], mid)).fetchone()
        from .feishu_retention import group_key
        if touched is not None and old:
            touched.add(group_key(old))
        try:
            created_value = raw.get("create_time", old["created_ms"] if old else None)
            updated_value = raw.get("update_time", created_value)
            for value in (created_value, updated_value):
                if type(value) is not int and (not isinstance(value, str) or not value.isascii() or not value.isdecimal()):
                    raise ValueError()
            created, updated = int(created_value), int(updated_value)
            if created < 0 or updated < 0:
                raise ValueError()
        except (TypeError, ValueError, OverflowError) as exc:
            raise FeishuError("protocol", "飞书消息时间无效，未推进进度") from exc
        if created > task["upper_ms"]:
            return
        if type(raw.get("deleted", False)) is not bool:
            raise FeishuError("protocol", "飞书撤回标记类型无效")
        deleted = raw.get("deleted", False)
        kind = str(raw.get("msg_type") or (old["msg_type"] if old else "unknown"))
        body = old["text"] if deleted and old else ("" if deleted else _text({**raw,"msg_type":kind}))
        sender = (raw["sender"] or {}) if "sender" in raw else (json.loads(old["sender"]) if old else {})
        if not isinstance(sender, dict):
            raise FeishuError("protocol", "消息发送者结构无效")
        from .feishu_retention import classify, retained, pruned_raw, RULE_VERSION
        retention = con.execute('SELECT * FROM feishu_retention WHERE id=?', (old['id'],)).fetchone() if old else None
        protected = bool(retention['legacy_protected']) if retention else bool(old)
        author = classify(kind, sender)
        identity_state = ('verified_capture' if 'sender' in raw else 'previous_verified') if author!='unknown' else 'unknown'
        if author=='app' and not protected:
            sender={k:v for k,v in sender.items() if k in {'id','sender_id','id_type','sender_type'} or k=='is_agent' and type(v) is bool}
        coverage = 'text' if kind == 'text' else 'readable_text_nodes' if kind == 'post' else 'not_processed'
        if kind == 'interactive' and not deleted:
            from .feishu_card_text import extract
            body, coverage = extract(raw)
        original_chars = len(body) if coverage in {'text', 'readable_text_nodes', 'card_text'} else None
        full_body = body
        body = retained(body, author, protected=protected)
        retention_state = 'truncated' if len(body) < len(full_body) else 'full'
        prefix = body
        if retention and retention['state']=='omitted' and author=='app' and not protected:
            body = ''
            retention_state = 'omitted'
        if deleted and retention:
            original_chars=retention['original_chars'];retention_state=retention['state']
        root = (raw['root_id'] or None) if 'root_id' in raw else (old['root_id'] if old else None)
        parent = (raw['parent_id'] or None) if 'parent_id' in raw else (old['parent_id'] if old else None)
        thread_id = (raw['thread_id'] or thread) if 'thread_id' in raw else thread or (old['thread_id'] if old else None)
        if thread and thread_id != thread:
            raise FeishuError("protocol", "话题页返回了其他话题的消息")
        if touched is not None:
            touched.add(group_key({'source':source['id'],'created_ms':created,'thread_id':thread_id}))
        state = "recalled" if deleted else "current_at_capture"
        from .feishu_materials import target_details, sync_message
        version = digest([mid, body, created, sender, root, parent, thread_id, kind])
        links = [(kind,token,urls) for (kind,token),urls in target_details(raw).items()]
        upstream_sha256 = digest([mid, raw.get("body"), created, sender, root, parent, thread_id, kind, links])
        stored_raw = pruned_raw(raw,body,links,state=retention_state,original_chars=original_chars) if author=='app' and not protected else raw
        if author=='app' and not protected:
            links = [(k,t,urls) for (k,t),urls in target_details(stored_raw).items()]
        if old:
            old_base = digest([mid, old["text"], old["created_ms"], json.loads(old["sender"]), old["root_id"], old["parent_id"], old["thread_id"], old["msg_type"]])
            old_links=[(kind,token,urls) for (kind,token),urls in target_details(json.loads(old['raw'])).items()]
            if version == old_base and links == old_links:
                version = old["version"]  # Keep pre-010 citations valid on unchanged replay.
            elif links:
                version = digest([version, links])
        elif links:
            version = digest([version, links])
        if retention and retention['upstream_sha256']==upstream_sha256 and old['text']==body:
            version = old['version']
        timestamp = _timestamp(created)
        if old:
            row_id = old["id"]
            con.execute("UPDATE messages SET position=?,role='speaker',text=?,timestamp=? WHERE id=?", (created, body, timestamp, row_id))
        else:
            row_id = con.execute("INSERT INTO messages(id,conversation_id,source_key,position,role,text,timestamp) VALUES((SELECT CAST(value AS INTEGER)+1 FROM settings WHERE key='message_sequence'),?,?,?,'speaker',?,?) RETURNING id", (source["conversation_id"], mid, created, body, timestamp)).fetchone()[0]
        con.execute("""INSERT INTO feishu_message_metadata
          (id,source,message_id,created_ms,updated_ms,msg_type,sender,root_id,parent_id,thread_id,
           source_state,version,raw,last_seen_round,checked_round,captured_at)
          VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
          ON CONFLICT(id) DO UPDATE SET created_ms=excluded.created_ms,updated_ms=excluded.updated_ms,
           msg_type=excluded.msg_type,sender=excluded.sender,root_id=excluded.root_id,parent_id=excluded.parent_id,
           thread_id=excluded.thread_id,source_state=excluded.source_state,version=excluded.version,raw=excluded.raw,
           last_seen_round=excluded.last_seen_round,checked_round=excluded.checked_round,captured_at=excluded.captured_at
        """, (row_id, source["id"], mid, created, updated, kind, _json(sender), root, parent, thread_id,
               state, version, _json(stored_raw), task["id"], task["id"], utcnow()))
        con.execute('''INSERT INTO feishu_retention VALUES(?,?,?,?,?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET
            author_type=excluded.author_type,state=excluded.state,original_chars=excluded.original_chars,
            retained_chars=excluded.retained_chars,upstream_sha256=excluded.upstream_sha256,
            coverage=excluded.coverage,identity_state=excluded.identity_state''',
            (row_id, author, int(protected), retention_state, original_chars, len(body),
             0 if protected else RULE_VERSION, upstream_sha256, coverage, identity_state))
        if retention_state=='omitted' and not deleted:
            con.execute('INSERT OR REPLACE INTO feishu_retention_prefixes VALUES(?,?,?)',(task['id'],row_id,prefix))
        from .archive_codec import intern, snapshot
        con.execute('UPDATE messages SET text=? WHERE id=?',(intern(con,body,force=bool(body)),row_id))
        raw_json=con.execute('SELECT raw FROM feishu_message_metadata WHERE id=?',(row_id,)).fetchone()[0]
        con.execute('UPDATE feishu_message_metadata SET raw=? WHERE id=?',(snapshot(con,raw_json),row_id))
        if not old or old["version"] != version or old["source_state"] != state:
            con.execute("UPDATE feishu_sources SET revision=revision+1 WHERE id=?", (source["id"],))
            from .feishu_knowledge_store import mark_dirty
            mark_dirty(con, source["id"], dates={created,old["created_ms"] if old else created})
        sync_message(con, source, stored_raw)
        if thread_id:
            con.execute("INSERT OR IGNORE INTO feishu_threads(source,thread_id,round_id) VALUES(?,?,?)", (source["id"], thread_id, task["id"]))
        con.execute("UPDATE conversations SET started_at=CASE WHEN started_at IS NULL OR started_at>? THEN ? ELSE started_at END,updated_at=CASE WHEN updated_at IS NULL OR updated_at<? THEN ? ELSE updated_at END WHERE id=?", (timestamp, timestamp, _timestamp(max(created, updated)), _timestamp(max(created, updated)), source["conversation_id"]))

    def _page(self, client, task, source, kind, container):
        with self.db.connect() as con:
            row = con.execute("SELECT * FROM feishu_sources WHERE id=?", (source["id"],)).fetchone() if kind == "chat" else con.execute("SELECT * FROM feishu_threads WHERE source=? AND thread_id=?", (source["id"], container)).fetchone()
        try:
            from .feishu_sync import fetch
            page = fetch(self, client, task, source, kind, container, row)
        except FeishuError as exc:
            if exc.code == "pagination" and row["cursor"] and not row["replays"]:
                with self.db.connect() as con:
                    con.execute("BEGIN IMMEDIATE")
                    self._fence(con, task, source)
                    if kind == "chat":
                        con.execute("UPDATE feishu_sources SET cursor=NULL,seen_tokens='[]',replays=1 WHERE id=?", (source["id"],))
                    else:
                        con.execute("UPDATE feishu_threads SET cursor=NULL,seen_tokens='[]',replays=1 WHERE source=? AND thread_id=?", (source["id"], container))
                        con.execute('DELETE FROM feishu_thread_round WHERE task=? AND source=? AND thread_id=?',(task['id'],source['id'],container))
                return False
            raise
        token = page.get("page_token")
        seen = json.loads(row["seen_tokens"])
        if page["has_more"]:
            if not isinstance(token, str) or not token or token in seen or token == row["cursor"]:
                raise FeishuError("pagination", "历史分页无有效进展，已停止，未标记完整")
            # Different cursors alone do not prove forward progress. A broken
            # upstream can keep returning the same page with fresh tokens.
            ids = page.get('_original_ids', [item.get("message_id") for item in page["items"] if isinstance(item, dict)])
            fingerprint = "messages:" + digest(sorted(str(mid) for mid in ids))
            if fingerprint in seen:
                raise FeishuError("pagination", "历史页持续重复消息且无进展，已停止并保留进度")
            seen.extend([token, fingerprint])
        # Supplement only messages whose previously omitted body is now needed.
        # Network reads are outside the write transaction; publication fences
        # both the source qualification and the input revision afterwards.
        from .feishu_retention_store import restoration_plan
        supplemental,input_revision=self._retention_inputs(client,task,source,page['items'],container if kind=='thread' else None)
        with self.db.connect() as con:
            con.execute("BEGIN IMMEDIATE")
            current_source=self._fence(con, task, source)
            from .feishu_scheduler import check_space
            check_space(self,con=con)
            if current_source['revision']!=input_revision:
                raise FeishuError('conflict','补取期间消息输入已变化，本页未发布，请重试')
            before_revision=current_source['revision']
            touched = set()
            for message in page["items"]+supplemental:
                self._upsert(con, source, message, task, container if kind == "thread" and message in page['items'] else None,touched)
            from .feishu_retention_store import reconcile
            adjusted=reconcile(con,source['id'],task['id'],touched)
            if adjusted:
                from .feishu_segments import publish_current
                publish_current(con,self.db,source['id'],dirty_only=True)
            if kind == "chat":
                con.execute("UPDATE feishu_sources SET cursor=?,seen_tokens=?,phase=?,last_success=? WHERE id=?", (token if page["has_more"] else None, _json(seen), "chat" if page["has_more"] else "threads", utcnow(), source["id"]))
            else:
                con.execute("UPDATE feishu_threads SET cursor=?,seen_tokens=?,done=? WHERE source=? AND thread_id=?", (token if page["has_more"] else None, _json(seen), int(not page["has_more"]), source["id"], container))
                con.execute("UPDATE feishu_sources SET last_success=? WHERE id=?", (utcnow(), source["id"]))
            from .feishu_sync import page_committed
            page_committed(con, task, source, kind, container, page)
            self._index(con, source)
            from .archive_codec import collect
            if adjusted:
                for name in ('conversation_fts','feishu_knowledge_fts'):
                    con.execute(f'INSERT INTO {name}({name}) VALUES(\'optimize\')')
            collect(con)
            con.execute('DELETE FROM feishu_retention_gc WHERE task=?',(task['id'],))
        return not page["has_more"]

    def _retention_inputs(self,client,task,source,items,thread=None):
        from .feishu_retention_store import restoration_plan
        with self.db.connect() as con:
            current=self._fence(con,task,source)
            revision=current['revision']
            needed=restoration_plan(con,source['id'],items,thread)
        supplemental=[]
        for mid in needed:
            try:supplemental.append(client.message(mid))
            except FeishuError as exc:
                if exc.code in {'authorization','permission','identity','network','rate_limit','dependency','stopped'}:raise
                raise FeishuError('retention_missing','原省略消息本轮无法补取，保留原快照；本页未发布') from exc
        return supplemental,revision

    def _run_source(self, task, source):
        with self.db.connect() as con:
            con.execute("BEGIN IMMEDIATE")
            from .feishu_sync import prepare
            prepare(con, task, source['id'])
            source = dict(self._fence(con, task, source))
            from .feishu_sync import round_for
            effective_upper = round_for(con, task['id'], source['id'])['upper_ms']
            task = {**task, 'upper_ms': effective_upper}
            if source["round_id"] == task["id"] and source["phase"] == "done":
                return
            if source["round_id"] != task["id"]:
                con.execute("UPDATE feishu_sources SET round_id=?,phase='chat',cursor=NULL,seen_tokens='[]',replays=0 WHERE id=?", (task["id"], source["id"]))
                automatic = con.execute('SELECT automatic FROM feishu_sync_task WHERE task=?',(task['id'],)).fetchone()
                is_auto_incremental = automatic and automatic[0] and round_for(con,task['id'],source['id'])['mode']=='incremental'
                con.execute("UPDATE feishu_threads SET round_id=?,done=CASE WHEN ? AND EXISTS(SELECT 1 FROM feishu_thread_coverage c WHERE c.source=feishu_threads.source AND c.thread_id=feishu_threads.thread_id AND c.upper_ms IS NOT NULL AND c.next_due>?) THEN 1 ELSE 0 END,cursor=NULL,seen_tokens='[]',replays=0 WHERE source=?", (task['id'],int(bool(is_auto_incremental)),time.time(),source['id']))
            con.execute("UPDATE feishu_sources SET status='running',error=NULL WHERE id=?", (source["id"],))
        client = self._client(cancelled=lambda: self._cancelled(task, source))
        while True:
            if self._cancelled(task, source):
                raise FeishuError("stopped", "飞书任务已停止或来源资格变化")
            with self.db.connect() as con:
                current = con.execute("SELECT * FROM feishu_sources WHERE id=?", (source["id"],)).fetchone()
            if current["phase"] == "chat":
                self._page(client, task, source, "chat", source["chat_id"])
            elif current["phase"] == "threads":
                with self.db.connect() as con:
                    thread = con.execute("SELECT t.thread_id FROM feishu_threads t LEFT JOIN feishu_thread_coverage c ON c.source=t.source AND c.thread_id=t.thread_id LEFT JOIN feishu_thread_turn q ON q.source=t.source AND q.thread_id=t.thread_id WHERE t.source=? AND t.done=0 ORDER BY COALESCE(q.last_turn,0),COALESCE(c.checked_at,0),t.thread_id LIMIT 1", (source["id"],)).fetchone()
                if thread:
                    self._page(client, task, source, "thread", thread[0])
                else:
                    with self.db.connect() as con:
                        con.execute("BEGIN IMMEDIATE")
                        self._fence(con, task, source)
                        con.execute("UPDATE feishu_sources SET phase='missing' WHERE id=?", (source["id"],))
            elif current["phase"] == "missing":
                from .feishu_sync import incremental, round_for
                with self.db.connect() as con:
                    is_incremental = incremental(con, task['id'], source['id'])
                    historical_debt = round_for(con, task['id'], source['id'])['audit_upper_ms'] is not None
                if is_incremental and not historical_debt:
                    with self.db.connect() as con:
                        con.execute('BEGIN IMMEDIATE')
                        self._fence(con, task, source)
                        unknown = con.execute("SELECT COUNT(*) FROM feishu_message_metadata WHERE source=? AND source_state='unverified'", (source['id'],)).fetchone()[0]
                        con.execute("UPDATE feishu_sources SET phase='done',status=?,visible=1,last_success=? WHERE id=?", ('partial' if unknown else 'complete', utcnow(), source['id']))
                        self._index(con, source)
                        from .feishu_sync import finish, advance
                        finish(con, task, source)
                        needs_advance = advance(con, task, source)
                    if needs_advance:
                        return self._run_source(task, source)
                    return
                with self.db.connect() as con:
                    if is_incremental:
                        missing = con.execute("SELECT id,message_id FROM feishu_message_metadata WHERE source=? AND source_state='unverified' AND checked_round IS NOT ? ORDER BY id LIMIT 1",(source['id'],task['id'])).fetchone()
                    else:
                        missing = con.execute("SELECT id,message_id FROM feishu_message_metadata WHERE source=? AND last_seen_round IS NOT ? AND checked_round IS NOT ? ORDER BY id LIMIT 1", (source["id"], task["id"], task["id"])).fetchone()
                if missing:
                    try:
                        raw = client.message(missing["message_id"])
                    except FeishuError as exc:
                        if exc.code in {"network", "rate_limit", "authorization", "identity", "dependency", "stopped", "protocol", "conflict"}:
                            raise
                        with self.db.connect() as con:
                            con.execute("BEGIN IMMEDIATE")
                            self._fence(con, task, source)
                            con.execute("UPDATE feishu_message_metadata SET source_state='unverified',checked_round=? WHERE id=?", (task["id"], missing["id"]))
                            con.execute("UPDATE feishu_sources SET revision=revision+1 WHERE id=?", (source["id"],))
                    else:
                        supplemental,input_revision=self._retention_inputs(client,task,source,[raw])
                        with self.db.connect() as con:
                            con.execute("BEGIN IMMEDIATE")
                            current=self._fence(con, task, source)
                            if current['revision']!=input_revision:
                                raise FeishuError('conflict','补取期间消息已变化，未发布本轮结果')
                            touched=set()
                            for item in [raw]+supplemental:
                                self._upsert(con, source, item, task,touched=touched)
                            from .feishu_retention_store import reconcile
                            adjusted=reconcile(con,source['id'],task['id'],touched)
                            if adjusted:
                                from .feishu_segments import publish_current
                                publish_current(con,self.db,source['id'],dirty_only=True)
                            con.execute("UPDATE feishu_sources SET last_success=? WHERE id=?", (utcnow(), source["id"]))
                            self._index(con, source)
                            from .archive_codec import collect
                            if adjusted:
                                for name in ('conversation_fts','feishu_knowledge_fts'):
                                    con.execute(f'INSERT INTO {name}({name}) VALUES(\'optimize\')')
                            collect(con)
                            con.execute('DELETE FROM feishu_retention_gc WHERE task=?',(task['id'],))
                else:
                    with self.db.connect() as con:
                        con.execute("BEGIN IMMEDIATE")
                        self._fence(con, task, source)
                        unknown = con.execute("SELECT COUNT(*) FROM feishu_message_metadata WHERE source=? AND source_state='unverified'", (source["id"],)).fetchone()[0]
                        status = "partial" if unknown else "complete"
                        con.execute("UPDATE feishu_sources SET phase='done',status=?,last_success=?,last_full=CASE WHEN ?=0 THEN ? ELSE last_full END,visible=CASE WHEN ?=0 THEN 1 ELSE visible END,error=? WHERE id=?", (status, utcnow(), unknown, utcnow(), unknown, "部分旧消息当前不可核验" if unknown else None, source["id"]))
                        self._index(con, source)
                        marker='publish:'+task['id']+':'+source['id']
                        if con.execute('SELECT 1 FROM feishu_retention_gc WHERE task=?',(marker,)).fetchone():
                            from .feishu_segments import publish_current
                            publish_current(con,self.db,source['id'],dirty_only=True)
                            con.execute('DELETE FROM feishu_retention_gc WHERE task=?',(marker,))
                            for name in ('conversation_fts','feishu_knowledge_fts'):
                                con.execute(f'INSERT INTO {name}({name}) VALUES(\'optimize\')')
                        from .archive_codec import collect
                        collect(con)
                        from .feishu_sync import finish, advance
                        finish(con, task, source)
                        needs_advance = advance(con, task, source)
                    if needs_advance:
                        return self._run_source(task, source)
                    return
            else:
                return

    def run_pending(self, *, once=False):
        from .feishu_sync_worker import run_pending
        return run_pending(self, once=once)

    def context(self, reference, page_token=None, limit=20):
        _size(limit)
        payload = references.decode(self.db, reference)
        stamps = payload.get("messages", [])
        if payload.get("source") != "feishu" or len(stamps) != 1 or "feishu_generation" not in payload:
            raise FeishuError("reference", "请使用飞书搜索命中消息自己的单消息reference")
        # Generic citation verification includes source qualification and content version.
        anchor = references.read(self.db, reference)["messages"][0]
        with self.db.connect() as con:
            source = con.execute("SELECT * FROM feishu_sources WHERE conversation_id=?", (payload["conversation_id"],)).fetchone()
            meta = con.execute("SELECT * FROM feishu_message_metadata WHERE id=?", (stamps[0]["id"],)).fetchone()
            target = meta["thread_id"]
            params = [source["id"]]
            where = "f.source=?"
            if target:
                where += " AND f.thread_id=? AND (f.root_id IS NOT NULL OR f.parent_id IS NOT NULL)"
                params.append(target)
                # Root anchors can open the thread's replies; ordinary chat context stays separate.
            else:
                where += " AND f.root_id IS NULL AND f.parent_id IS NULL"
            rows = con.execute("SELECT m.id,f.created_ms,f.message_id FROM feishu_message_metadata f JOIN messages m ON m.id=f.id WHERE " + where + " ORDER BY f.created_ms,f.message_id", params).fetchall()
            ids = [r[0] for r in rows]
            start = ids.index(stamps[0]["id"]) if stamps[0]["id"] in ids else 0
            if page_token:
                token = references.decode(self.db, page_token)
                if (token.get("kind") != "feishu_context" or token.get("anchor") != reference
                        or token.get("revision") != source["revision"] or token.get("generation") != source["generation"]
                        or token.get("limit") != limit):
                    raise FeishuError("pagination", "上下文集合或分页条件已改变，请重新展开")
                start = token.get("offset")
                if type(start) is not int or start < 0 or start > len(ids):
                    raise FeishuError("pagination", "上下文分页位置无效")
            selected = ids[start:start + limit]
            related = set(filter(None, [meta["root_id"], meta["parent_id"]]))
            if target and not meta["root_id"] and not meta["parent_id"]:
                related.add(meta["message_id"])
            related_ids = [r[0] for r in con.execute("SELECT id,message_id FROM feishu_message_metadata WHERE source=? ORDER BY created_ms,message_id", (source["id"],)) if r[1] in related and r[0] not in selected]
        data = self.db.read(source["conversation_id"], include_message_ids=True)
        indexed = {m["_message_id"]: m for m in data["messages"]}
        def messages(wanted):
            out = []
            for mid in wanted:
                if mid in indexed:
                    item = dict(indexed[mid])
                    item["reference"] = references.issue(self.db, source["conversation_id"], [item])
                    item.pop("_message_id", None)
                    item.pop("source_key", None)
                    out.append(item)
            return out
        def token(offset):
            return self._issue({"kind": "feishu_context", "anchor": reference, "revision": source["revision"], "generation": source["generation"], "offset": offset, "limit": limit})
        selected_messages, related_messages = messages(selected), messages(related_ids)
        references.read(self.db, reference)
        with self.db.connect() as con:
            current = con.execute("SELECT revision,generation,active,visible FROM feishu_sources WHERE id=?", (source["id"],)).fetchone()
            if (current["revision"] != source["revision"] or current["generation"] != source["generation"]
                    or not current["active"] or not current["visible"]):
                raise FeishuError("pagination", "上下文集合或来源资格已改变，请重新展开")
        return {"source": "feishu", "source_id": source["id"], "chat_id": source["chat_id"], "thread_id": target,
                "messages": selected_messages, "related_messages": related_messages,
                "missing_related_ids": sorted(related - {m.get("feishu", {}).get("message_id") for m in related_messages + selected_messages}),
                "previous_page_token": token(max(0, start - limit)) if start else None,
                "next_page_token": token(start + limit) if start + limit < len(ids) else None,
                "coverage": "local_snapshot", "source_status": source["status"], "last_full": source["last_full"]}


def source_for(con, conversation_id):
    if not con.execute("SELECT 1 FROM sqlite_master WHERE name='feishu_sources'").fetchone():
        return None
    return con.execute("SELECT * FROM feishu_sources WHERE conversation_id=?", (conversation_id,)).fetchone()


def metadata(con, message_id):
    row = con.execute("""SELECT f.message_id,f.created_ms,f.updated_ms,f.msg_type,f.sender,f.root_id,f.parent_id,
        f.thread_id,f.source_state,f.version,f.captured_at,s.account,s.chat_id,s.name,s.status,s.last_full
        FROM feishu_message_metadata f JOIN feishu_sources s ON s.id=f.source WHERE f.id=?""", (message_id,)).fetchone()
    if not row:
        return None
    result = {"message_id": row["message_id"], "account_key": row["account"], "chat_id": row["chat_id"],
            "chat_name": row["name"], "sender": json.loads(row["sender"]), "create_time_ms": row["created_ms"],
            "update_time_ms": row["updated_ms"], "msg_type": row["msg_type"], "root_id": row["root_id"],
            "parent_id": row["parent_id"], "thread_id": row["thread_id"], "source_state": row["source_state"],
            "captured_at": row["captured_at"], "last_full": row["last_full"], "source_status": row["status"],
            "version": row["version"], "text_coverage": "readable_text_nodes" if row["msg_type"] == "post" else "text" if row["msg_type"] == "text" else "not_processed"}
    from .feishu_retention import metadata as retention_metadata
    result.update(retention_metadata(con, message_id))
    return result
