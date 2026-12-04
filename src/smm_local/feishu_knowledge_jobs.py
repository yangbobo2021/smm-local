"""Persisted, explicitly requested knowledge jobs in the existing user service."""
import json
import threading
from pathlib import Path

from .core import utcnow
from .feishu_cli import FeishuError
from .feishu_knowledge import Knowledge
from .feishu_knowledge_store import dumps
from .feishu_materials import sync_message
from .feishu_segments import organize
from .support import _service_lock


class KnowledgeJobs:
    def __init__(self, db, feishu=None):
        self.knowledge = Knowledge(db, feishu)
        self.db = db
        self.shutdown = threading.Event()
        self.worker = None
        self.lock = threading.Lock()

    def start_worker(self):
        with self.lock:
            if self.worker is None or not self.worker.is_alive():
                self.shutdown.clear()
                from .archive_access import background
                self.worker = threading.Thread(target=lambda: background(self.run_pending,self.shutdown), name="smm-feishu-knowledge", daemon=True)
                self.worker.start()

    def close(self):
        self.shutdown.set()
        if self.worker:
            self.worker.join(timeout=2)

    def cancelled(self, task):
        if self.shutdown.is_set():
            return True
        with self.db.connect() as con:
            current = con.execute("SELECT cancel_requested FROM feishu_knowledge_tasks WHERE id=?", (task["id"],)).fetchone()
            cfg = self.knowledge.feishu.config(con)
            return not current or bool(current[0]) or not cfg or cfg["revision"] != task["config_revision"]

    def run_pending(self, once=False):
        try:
            with _service_lock(Path(str(self.db.db_path)+".feishu-knowledge.lock")):
                while not self.shutdown.is_set():
                    with self.db.connect() as con:
                        task = con.execute("SELECT * FROM feishu_knowledge_tasks WHERE status IN ('pending','running') AND cancel_requested=0 ORDER BY created_at LIMIT 1").fetchone()
                        cfg = self.knowledge.feishu.config(con)
                        dirty = con.execute("""SELECT d.source FROM feishu_knowledge_dirty d
                            JOIN feishu_sources s ON s.id=d.source
                            WHERE s.active=1 AND s.visible=1 AND s.account=?
                            AND NOT EXISTS(SELECT 1 FROM feishu_knowledge_tasks t
                                WHERE t.kind='organize' AND t.status='failed' AND t.account=s.account
                                AND t.config_revision=?
                                AND json_extract(t.progress,'$._failed_revisions.'||s.id)=s.revision)
                            ORDER BY d.source LIMIT 1""", ((cfg or {}).get('account_key',''),(cfg or {}).get('revision',0))).fetchone()
                    if not task and dirty:
                        with self.db.connect() as con:
                            source = self.knowledge.source(con, dirty[0])
                            controls = self.knowledge.controls(con, source)
                        try:
                            self.knowledge.start("organize", dirty[0], require_dirty=True, **controls)
                        except FeishuError:
                            if once:
                                return
                        continue
                    if not task:
                        if once:
                            return
                        self.shutdown.wait(.2)
                        continue
                    task = dict(task)
                    with self.db.connect() as con:
                        con.execute("UPDATE feishu_knowledge_tasks SET status='running' WHERE id=? AND cancel_requested=0", (task["id"],))
                    errors = []
                    pending=False
                    progress = json.loads(task["progress"])
                    fences = json.loads(task["fences"])
                    try:
                        for sid in json.loads(task["sources"]):
                            if self.cancelled(task):
                                break
                            if progress.get(sid) == "complete":
                                continue
                            try:
                                with self.db.connect() as con:
                                    con.execute("BEGIN IMMEDIATE")
                                    source = self.knowledge.source(con, sid)
                                    self.knowledge.fence(con, source, fences[sid])
                                    if task['kind']=='materials':
                                        for row in con.execute("SELECT raw FROM feishu_message_metadata WHERE source=?", (sid,)).fetchall():
                                            sync_message(con, source, json.loads(row[0]))
                                if task["kind"] == "organize":
                                    organize(self.knowledge, sid, fences[sid], cancelled=lambda: self.cancelled(task))
                                else:
                                    from .feishu_cloud import capture_source
                                    capture_source(self, task, source, fences[sid])
                                progress[sid] = "complete"
                            except Exception as exc:
                                error = exc if isinstance(exc, FeishuError) else FeishuError("internal", "资料处理失败，已保留可恢复状态")
                                if task['kind']=='organize' and error.code=='organize_pending':
                                    progress.pop(sid,None);pending=True
                                    continue
                                errors.append({"source_id":sid, **error.result()})
                                progress[sid] = "failed"
                                if task['kind']=='organize':
                                    with self.db.connect() as con:
                                        live=con.execute('SELECT revision FROM feishu_sources WHERE id=?',(sid,)).fetchone()
                                    if live:
                                        progress.setdefault('_failed_revisions',{})[sid]=live[0]
                            with self.db.connect() as con:
                                con.execute("UPDATE feishu_knowledge_tasks SET progress=? WHERE id=?", (dumps(progress), task["id"]))
                    except Exception:
                        errors.append({"code": "internal", "message": "任务处理失败，已保留检查点"})
                    if self.shutdown.is_set():
                        return  # Persist running work for the next actual service process.
                    state = "stopped" if self.cancelled(task) else "failed" if errors else "pending" if pending else "complete"
                    with self.db.connect() as con:
                        con.execute("UPDATE feishu_knowledge_tasks SET status=?,finished_at=?,error=? WHERE id=?", (state, None if state=="pending" else utcnow(), dumps(errors) if errors else None, task["id"]))
                    if once:
                        return
        except RuntimeError:
            return  # The other process owning this archive drains the same queue.
