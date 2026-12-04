"""Local Web UI and JSON API."""

from __future__ import annotations

import threading
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from importlib.resources import files
from typing import Callable, Literal

from fastapi import BackgroundTasks, Body, FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, StreamingResponse, Response
from pydantic import BaseModel, Field, ConfigDict, StrictInt

from .core import Archive, shared_db_path, utcnow
from .federation import (HubUnavailable, push_pending, upload_status, choose_upload, upload_control,
                         search_archive, read_archive, hub_config, project_status, _request)
from .upload import LocalUpload
from .project_control import change as change_project
from . import references
from .documents import Documents
from .managed_documents import ManagedDocuments
from .managed_document_uploads import ManagedDocumentUploads
from .document_sync import DocumentSync, schedule as schedule_documents, hub_projects, hub_sources, combined_listing
from .document_search import search as search_documents,read as read_document,original as original_document
from .feishu import Feishu
from .feishu_knowledge_jobs import KnowledgeJobs
from .feishu_cli import FeishuError
from .feishu_storage_jobs import StorageJobs
from .archive_access import ArchiveBusy, background


class FeishuStoragePreview(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    apply_retention: bool = False


class FeishuStorageOptimize(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    preview_token: str


class FeishuPage(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    page_token: str | None = None
    limit: StrictInt = Field(default=20, ge=1, le=50)


class FeishuAdd(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    chat_id: str


class FeishuSync(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    source_id: str | None = None
    expected_revision: str = Field(max_length=4096)
    full: bool = False
    retry_failed: bool = False


class FeishuStop(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    task_id: str


class FeishuContext(FeishuPage):
    reference: str


class DocumentConfig(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    project_ids: list[StrictInt] = Field(default_factory=list)
    exclude: list[str] = Field(default_factory=list)
    recursive: bool = True


class DocumentAdd(DocumentConfig):
    path: str


class DocumentRefresh(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    source_id: str | None = None


class DocumentQuery(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    query: str
    scope: str = 'all'
    project_id: StrictInt | None = None
    limit: StrictInt = 5
    hub_project_id: StrictInt | None = None
    local: bool = False


class DocumentPolicy(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    project_key: str
    enabled: bool
    expected_hub_id: str
    expected_generation: StrictInt


class DocumentSyncRequest(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    project_key: str | None = None


class LibraryCreate(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    project_id: StrictInt
    project_key: str | None = None
    name: str
    content_base64: str
    submission_id: str


class LibraryUpdate(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    project_id: StrictInt
    project_key: str | None = None
    expected_version: StrictInt
    expected_revision: StrictInt
    content_base64: str
    submission_id: str


class LibraryRemove(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    project_id: StrictInt
    project_key: str | None = None
    expected_version: StrictInt
    expected_revision: StrictInt
    expected_processing_version: StrictInt | None = None
    capture_id: str | None = None
    expected_attempt_id: str | None = None
    submission_id: str | None = None


class DocumentRead(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    reference: str
    start: StrictInt | None = None
    end: StrictInt | None = None
    view: Literal['text','table','original-info'] = 'text'
    table_id: str | None = None
    row_start: StrictInt | None = None
    row_end: StrictInt | None = None
    column_start: StrictInt | None = None
    column_end: StrictInt | None = None


class DocumentOriginal(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    reference: str


class SearchRequest(BaseModel):
    query: str
    scope: str = "all"
    project_id: int | None = None
    limit: int = Field(default=5, ge=1, le=50)
    current_session_id: str | None = None
    current_source: str | None = None
    include_current: bool = False
    local: bool = False
    hub_project_id: StrictInt | None = None


class FeishuKnowledgeControl(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    source_id: str | None = None
    account_key: str
    configuration_revision: StrictInt
    source_generation: StrictInt | None = None
    policy_revision: StrictInt | None = None


class FeishuMaterialChoice(FeishuKnowledgeControl):
    source_id: str
    enabled: bool


class FeishuKnowledgeSearch(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    query: str
    scope: Literal['all', 'project'] = 'project'
    project_id: StrictInt | None = None
    local: bool = False
    limit: StrictInt = 5


class FeishuKnowledgeRead(DocumentRead):
    page_token: str | None = None
    limit: StrictInt = 20
    associations_page_token: str | None = None


class MapRequest(BaseModel):
    path: str
    project_id: int
    confirmation: str | None = None


class LinkRequest(BaseModel):
    one: int
    other: int
    linked: bool = True


class MergeRequest(BaseModel):
    source_id: int
    target_id: int
    confirmation: str | None = None


class UploadChoice(BaseModel):
    mode: str
    project_ids: list[int] = Field(default_factory=list)
    expected_generation: int | None = None


class ReconcileRequest(BaseModel):
    use: str | None = None
    expected_hub_revision: int | None = Field(default=None, ge=0, strict=True)
    expected_local_generation: int | None = Field(default=None, ge=0, strict=True)


class AssignRequest(BaseModel):
    conversation_id: int
    project_id: int
    confirmation: str | None = None


class ReadRequest(BaseModel):
    conversation_id: int | None = None
    reference: str | None = None
    start: int | None = None
    end: int | None = None
    hub_id: str | None = None
    hub_message_id: int | None = None


class RenameRequest(BaseModel):
    name: str


class SettingsRequest(BaseModel):
    codex_root: str | None = None
    claude_root: str | None = None
    sync_interval_seconds: int | None = None


class PauseRequest(BaseModel):
    paused: bool


@dataclass
class SyncJob:
    source: str | None = None
    covered: frozenset[str] = frozenset()
    automatic: bool = False
    done: threading.Event = field(default_factory=threading.Event)
    result: dict | None = None


def create_app(archive: Archive | None = None, *, auto_sync: bool = True,
               sync_on_start: bool = True, service_token: str | None = None,
               shutdown: Callable[[], None] | None = None) -> FastAPI:
    db = archive or Archive(shared_db_path())
    references.material(db)
    documents = Documents(db)
    library = ManagedDocuments(db)
    native_uploads = ManagedDocumentUploads(library)
    feishu = Feishu(db)
    knowledge_jobs = KnowledgeJobs(db, feishu)
    knowledge = knowledge_jobs.knowledge
    storage_jobs = StorageJobs(db)
    stop = threading.Event()
    run_lock = threading.Lock()
    active: SyncJob | None = None
    pending: dict[str | None, SyncJob] = {}

    def run_sync(job: SyncJob) -> None:
        nonlocal active
        try:
            try:
                result = db.sync_all(job.source, eligible=job.covered)
            except Exception as exc:
                result = {"finished_at": utcnow(), "errors": [{"error": str(exc)}]}
            try:
                remote = push_pending(db)
                if remote is not None:
                    result["hub"] = remote
            except (HubUnavailable, OSError, ValueError) as exc:
                result["hub"] = {"pending": True, "reason": str(exc)}
            try:result['documents']=DocumentSync(db).sync(control_only=job.automatic and db.get_settings()['sync_paused'])
            except (OSError,ValueError,RuntimeError,HubUnavailable) as exc:result['documents']={'pending':True,'errors':[str(exc)]}
            db.record_sync_result(result)
        except Exception as exc:
            result["errors"].append({"error": f"无法保存同步结果：{exc}"})
        finally:
            with run_lock:
                job.result = result
                active = None
                job.done.set()
                while pending and not stop.is_set():
                    next_job = pending.pop(next(iter(pending)))
                    if next_job.automatic and db.get_settings()["sync_paused"]:
                        next_job.done.set()
                        continue
                    launch(next_job)
                    break

    def launch(job: SyncJob) -> None:
        nonlocal active
        job.covered = frozenset(name for name, source in db.configured_sources().items()
                                if source["enabled"] or name == job.source)
        active = job
        threading.Thread(target=run_sync, args=(job,), daemon=True).start()

    def start_sync(*, automatic: bool = False, source: str | None = None,
                   queue: bool = False) -> tuple[bool, SyncJob | None]:
        # The caller holds run_lock so checking pause and scheduling are atomic.
        if stop.is_set() or (automatic and db.get_settings()["sync_paused"]):
            return False, None
        if active is not None:
            if (active.source == source or (active.source is None and source in active.covered)
                    or (automatic and not queue)):
                return False, active
            if None in pending and source is not None:
                job = pending[None]
            else:
                job = pending.setdefault(source, SyncJob(source, automatic=automatic))
            if not automatic:
                job.automatic = False
            return False, job
        job = SyncJob(source, automatic=automatic)
        launch(job)
        return True, job

    def loop() -> None:
        while not stop.wait(int(db.get_settings()["sync_interval_seconds"])):
            if db.get_settings()["sync_paused"]:
                try:
                    push_pending(db, control_only=True)
                    DocumentSync(db).sync(control_only=True)
                except (HubUnavailable, OSError, RuntimeError, ValueError):
                    pass
                continue
            with run_lock:
                start_sync(automatic=True)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        stop.clear()
        feishu.start_worker()  # Resume permitted work and the explicitly enabled persistent scheduler.
        knowledge_jobs.start_worker()
        storage_jobs.start_worker()
        processing_worker = threading.Thread(target=lambda: background(native_uploads.run_pending,stop), name="smm-document-resume", daemon=True)
        processing_worker.start()
        worker = None
        if auto_sync:
            if sync_on_start:
                with run_lock:
                    start_sync(automatic=True)
            worker = threading.Thread(target=lambda: background(loop,stop), name="smm-source-sync", daemon=True)
            worker.start()
        try:
            yield
        finally:
            feishu.close()
            knowledge_jobs.close()
            storage_jobs.close()
            with run_lock:
                stop.set()
                pending.clear()
                job = active
            processing_worker.join(timeout=2)
            if worker:
                worker.join(timeout=2)
            if job:
                job.done.wait(5)

    app = FastAPI(title="SMM Local", lifespan=lifespan)

    @app.middleware("http")
    async def document_request_limit(request: Request, call_next):
        if request.method in {"POST", "PUT", "DELETE"} and request.url.path.startswith(
            "/api/documents/"
        ):
            chunks = []
            size = 0
            async for chunk in request.stream():
                size += len(chunk)
                if size > 16 * 1024 * 1024:
                    from fastapi.responses import JSONResponse
                    return JSONResponse(
                        {"detail": "文档写请求超过16MiB"}, status_code=413
                    )
                chunks.append(chunk)
            request._body = b"".join(chunks)
        return await call_next(request)

    @app.exception_handler(HubUnavailable)
    async def hub_unavailable(request: Request, exc: HubUnavailable):
        from fastapi.responses import JSONResponse
        return JSONResponse(status_code=503, content={"detail": str(exc)})

    @app.exception_handler(ValueError)
    async def value_error_handler(request, exc: ValueError):
        return __import__("fastapi").responses.JSONResponse(status_code=400, content={"detail": str(exc)})

    @app.exception_handler(ArchiveBusy)
    async def archive_busy_handler(request, exc):
        return __import__('fastapi').responses.JSONResponse(status_code=503,
            content={'detail':str(exc),'error':{'code':'archive_busy','message':str(exc)}})

    @app.exception_handler(FeishuError)
    async def feishu_error(request, exc: FeishuError):
        statuses = {"identity": 409, "conflict": 409, "pagination": 409,
                    "authorization": 401, "permission": 403, "network": 503, "rate_limit": 429}
        return __import__("fastapi").responses.JSONResponse(
            status_code=statuses.get(exc.code, 400), content={"detail": str(exc), "error": exc.result()})

    @app.get("/", response_class=HTMLResponse)
    def index():
        return files("smm_local").joinpath("static/index.html").read_text(encoding="utf-8")

    @app.get("/feishu-sync.js")
    def feishu_sync_script():
        return Response(files("smm_local").joinpath("static/feishu-sync.js").read_text(encoding="utf-8"), media_type="text/javascript")

    @app.get("/api/status")
    def status():
        with run_lock:
            running = active is not None
        info = db.status()
        sources = db.source_status(info["by_source"])
        return {**info, "upload": upload_status(db), "sync": {"running": running, "paused": info["settings"]["sync_paused"],
                                 "last_result": db.last_sync_result(), "sources": sources}}

    @app.post("/api/sync")
    def sync(wait: bool = False, source: str | None = None):
        with run_lock:
            if source is not None:
                sources = db.configured_sources()
                if source not in sources:
                    raise HTTPException(404, "未知对话来源")
                if not sources[source]["enabled"]:
                    raise HTTPException(409, "来源已停用")
            started, job = start_sync(source=source)
        if job is None:
            raise HTTPException(503, "同步服务正在停止")
        if wait and job.done.wait(15):
            return {"started": started, "running": False, "result": job.result}
        return {"started": started, "running": True, "result": None}

    def require_local_control(request: Request) -> None:
        if service_token is None or request.headers.get("X-SMM-Service") == service_token:
            return
        if (request.url.hostname not in {"127.0.0.1", "::1", "localhost"}
                or request.headers.get("Origin") != f"{request.url.scheme}://{request.url.netloc}"
                or request.headers.get("X-SMM-UI") != "1"):
            raise HTTPException(403, "请从本机状态页执行此操作")

    def feishu_input(request, *, control=False):
        if request.query_params:
            raise FeishuError("input", "此飞书入口不接受额外查询参数或身份覆盖")
        if control:
            require_local_control(request)

    from .feishu_sync_api import register as register_feishu_sync
    register_feishu_sync(app,feishu,feishu_input)

    @app.get("/api/feishu/status")
    def feishu_status(request: Request):
        feishu_input(request)
        result = feishu.status()
        state = knowledge.materials()
        result['knowledge'] = {k: state[k] for k in ('sources', 'tasks', 'update_mode')}
        return result

    @app.post("/api/feishu/check")
    def feishu_check(request: Request):
        feishu_input(request, control=True)
        return feishu.status(check=True)

    @app.post("/api/feishu/chats")
    def feishu_chats(body: FeishuPage, request: Request):
        feishu_input(request, control=True)
        return feishu.chats(body.page_token, body.limit)

    @app.post("/api/feishu/sources")
    def feishu_add(body: FeishuAdd, request: Request):
        feishu_input(request, control=True)
        return feishu.add(body.chat_id)

    @app.delete("/api/feishu/sources/{source_id}")
    def feishu_remove(source_id: str, request: Request):
        feishu_input(request, control=True)
        return feishu.remove(source_id)

    @app.post("/api/feishu/sync")
    def feishu_sync(body: FeishuSync, request: Request):
        feishu_input(request, control=True)
        task = feishu.start(body.source_id,full=body.full,retry_failed=body.retry_failed,expected_revision=body.expected_revision)
        feishu.start_worker()
        return task

    @app.post("/api/feishu/stop")
    def feishu_stop(body: FeishuStop, request: Request):
        feishu_input(request, control=True)
        if body.task_id.startswith('st_'):
            return storage_jobs.stop(body.task_id)
        return knowledge.stop(body.task_id)

    @app.get('/api/feishu/storage/status')
    def feishu_storage_status(request: Request):
        feishu_input(request)
        return storage_jobs.storage.status()

    @app.post('/api/feishu/storage/preview')
    def feishu_storage_preview(body: FeishuStoragePreview, request: Request):
        feishu_input(request, control=True)
        return storage_jobs.storage.preview(apply_retention=body.apply_retention)

    @app.post('/api/feishu/storage/optimize')
    def feishu_storage_optimize(body: FeishuStorageOptimize, request: Request):
        feishu_input(request, control=True)
        task=storage_jobs.start(body.preview_token)
        storage_jobs.start_worker()
        return task

    @app.get('/api/feishu/storage/task/{task_id}')
    def feishu_storage_task(task_id: str, request: Request):
        feishu_input(request)
        return storage_jobs.storage.task(task_id)

    @app.post('/api/feishu/storage/task/{task_id}/cleanup')
    def feishu_storage_cleanup(task_id: str, request: Request):
        feishu_input(request, control=True)
        task=storage_jobs.retry_cleanup(task_id)
        storage_jobs.start_worker()
        return task

    @app.get('/api/feishu/materials')
    def feishu_material_list(request: Request):
        feishu_input(request)
        return knowledge.materials()

    @app.post('/api/feishu/materials')
    def feishu_material_set(body: FeishuMaterialChoice, request: Request):
        feishu_input(request, control=True)
        return knowledge.set_policy(**body.model_dump())

    @app.post('/api/feishu/organize')
    def feishu_organize(body: FeishuKnowledgeControl, request: Request):
        feishu_input(request, control=True)
        result = knowledge.start('organize', **body.model_dump())
        knowledge_jobs.start_worker()
        return result

    @app.post('/api/feishu/materials/refresh')
    def feishu_material_refresh(body: FeishuKnowledgeControl, request: Request):
        feishu_input(request, control=True)
        result = knowledge.start('materials', **body.model_dump())
        knowledge_jobs.start_worker()
        return result

    @app.post('/api/feishu/knowledge/search')
    def feishu_knowledge_search(body: FeishuKnowledgeSearch, request: Request):
        feishu_input(request)
        return knowledge.search(**body.model_dump())

    @app.post('/api/feishu/knowledge/read')
    def feishu_knowledge_read(body: FeishuKnowledgeRead, request: Request):
        feishu_input(request)
        return knowledge.read(**body.model_dump())

    @app.post("/api/feishu/context")
    def feishu_context(body: FeishuContext, request: Request):
        feishu_input(request)
        return feishu.context(**body.model_dump())

    @app.put("/api/sources/{source}/enabled")
    def enable_source(source: str, request: Request, enabled: bool = Body(embed=True)):
        require_local_control(request)
        with run_lock:
            db.set_source_enabled(source, enabled)
        return {"id": source, "enabled": enabled}

    @app.put("/api/sync/pause")
    def pause(req: PauseRequest, request: Request):
        require_local_control(request)
        with run_lock:
            db.set_settings(sync_paused=req.paused)
            if not req.paused:
                start_sync(automatic=True, queue=True)
            return {"paused": req.paused, "running": active is not None}

    if service_token is not None:
        @app.get("/api/service", include_in_schema=False)
        def service(request: Request):
            if request.headers.get("X-SMM-Service") != service_token:
                raise HTTPException(404)
            return {"service": "smm-local"}

        @app.put("/api/service/stop", include_in_schema=False)
        def stop_service(request: Request):
            if shutdown is None or request.headers.get("X-SMM-Service") != service_token:
                raise HTTPException(404)
            shutdown()
            return {"stopping": True}

    def document_call(function, *args, **kwargs):
        try:
            return function(*args, **kwargs)
        except (OSError, ValueError) as exc:
            raise HTTPException(400, str(exc)) from exc

    def document_mutation(function, *args, **kwargs):
        result=document_call(function,*args,**kwargs)
        try:schedule_documents(db)
        except (OSError,ValueError,RuntimeError,HubUnavailable):pass
        return result

    @app.get('/api/documents/sync-status')
    def document_sync_status():return document_call(DocumentSync(db).status)

    @app.post('/api/documents/sync-policy')
    def document_policy(body: DocumentPolicy):return document_call(DocumentSync(db).choose, **body.model_dump())

    @app.post('/api/documents/sync')
    def document_sync(body: DocumentSyncRequest):return document_call(DocumentSync(db).sync, **body.model_dump())

    @app.post('/api/documents/uploads')
    def document_upload_begin(body: dict = Body(...)):
        return document_call(native_uploads.begin, body)

    @app.put('/api/documents/uploads/{upload_id}/parts/{index}')
    async def document_upload_part(upload_id: str, index: int, request: Request):
        return document_call(native_uploads.part, upload_id, index, await request.body(), request.headers.get('X-Chunk-SHA256'))

    @app.post('/api/documents/uploads/{upload_id}/commit')
    def document_upload_commit(upload_id: str, background_tasks: BackgroundTasks, body: dict = Body(...)):
        result = document_call(native_uploads.commit, upload_id, body)
        background_tasks.add_task(native_uploads.run_pending)
        return result

    @app.get('/api/documents/library')
    def library_list(project_id: int | None = None):
        return document_call(library.list, project_id)

    @app.post('/api/documents/library')
    def library_create(body: LibraryCreate):
        return document_mutation(library.create, **body.model_dump())

    @app.put('/api/documents/library/{document_id}')
    def library_update(document_id: str, body: LibraryUpdate):
        return document_mutation(library.update, document_id, **body.model_dump())

    @app.delete('/api/documents/library/{document_id}')
    def library_remove(document_id: str, body: LibraryRemove):
        return document_mutation(library.remove, document_id, **body.model_dump())

    @app.get('/api/documents/sources')
    def document_sources(hub: bool = False):
        return document_call(hub_sources,db) if hub else documents.sources()

    @app.post('/api/documents/sources')
    def document_add(body: DocumentAdd):
        return document_mutation(documents.add, **body.model_dump())

    @app.put('/api/documents/sources/{source_id}')
    def document_set(source_id: str, body: DocumentConfig):
        return document_mutation(documents.set, source_id, **body.model_dump())

    @app.delete('/api/documents/sources/{source_id}')
    def document_remove(source_id: str):
        return document_mutation(documents.remove, source_id)

    @app.get('/api/documents/files')
    def document_files(source_id: str | None = None):
        return document_call(documents.files, source_id)

    @app.post('/api/documents/refresh')
    def document_refresh(body: DocumentRefresh):
        return document_mutation(documents.refresh, body.source_id)

    @app.post('/api/documents/original')
    def document_original(body: DocumentOriginal):
        raw=document_call(original_document,db,body.reference)
        def chunks():
            for offset in range(0,len(raw),65536):yield raw[offset:offset+65536]
        return StreamingResponse(chunks(),media_type='application/octet-stream',headers={'Content-Disposition':'attachment; filename="captured-original"','Content-Length':str(len(raw))})

    @app.post('/api/documents/search')
    def document_search(body: DocumentQuery):
        return document_call(search_documents, db, **body.model_dump())

    @app.post('/api/documents/read')
    def document_read(body: DocumentRead):
        return document_call(read_document, db, **body.model_dump())

    @app.post('/api/projects')
    def project_create(body: RenameRequest):
        return document_call(db.create_project, body.name)

    @app.get("/api/projects")
    def projects(include_hub: bool = False):
        local=project_status(db)
        return document_call(combined_listing, db, local=local) if include_hub else local

    @app.get("/api/upload")
    def upload_info():
        return upload_status(db)

    @app.put("/api/upload")
    def set_upload(req: UploadChoice, request: Request):
        require_local_control(request)
        return choose_upload(db, req.mode, req.project_ids, req.expected_generation)

    @app.post("/api/upload/reconcile")
    def reconcile_upload(req: ReconcileRequest, request: Request):
        require_local_control(request)
        if req.use is not None and (req.expected_hub_revision is None or req.expected_local_generation is None):
            raise ValueError("请提供刚查看的 hub.revision 和 local.generation，再确认对账")
        return upload_control(db).reconcile(_request, use=req.use, expected_hub_revision=req.expected_hub_revision,
                                           expected_local_generation=req.expected_local_generation)

    @app.post("/api/upload/prepare-restore")
    def prepare_local_restore(request: Request):
        require_local_control(request)
        config = hub_config(db)
        controller = LocalUpload(db, config, config["bound_hub_id"]) if config.get("bound_hub_id") else upload_control(db)
        return controller.prepare_restore()

    @app.post("/api/projects/global")
    def global_project(request: Request):
        require_local_control(request)
        return db.ensure_global_project()

    @app.post("/api/projects/assign")
    def assign_project(req: AssignRequest, request: Request):
        require_local_control(request)
        return change_project(db, "assign", {"conversation_id": req.conversation_id, "target_id": req.project_id},
                              req.confirmation, always_preview=True)

    @app.post("/api/projects/map")
    def map_path(req: MapRequest, request: Request):
        require_local_control(request)
        return {"ok": True, **change_project(db, "map", {"path": req.path, "target_id": req.project_id}, req.confirmation)}

    @app.post("/api/projects/link")
    def link(req: LinkRequest):
        db.link_projects(req.one, req.other, req.linked)
        return {"ok": True}

    @app.post("/api/projects/merge")
    def merge(req: MergeRequest, request: Request):
        require_local_control(request)
        return {"ok": True, **change_project(db, "merge", {"source_id": req.source_id, "target_id": req.target_id}, req.confirmation)}

    @app.post("/api/projects/{project_id}/rename")
    def rename(project_id: int, req: RenameRequest):
        db.rename_project(project_id, req.name)
        return {"ok": True}

    @app.post("/api/search")
    def search(req: SearchRequest):
        return search_archive(db, **req.model_dump())

    @app.post("/api/read")
    def read_reference(req: ReadRequest):
        return read_archive(db, **req.model_dump())

    @app.get("/api/conversations/{conversation_id}")
    def read(conversation_id: int, start: int | None = None, end: int | None = None):
        return db.read(conversation_id, start=start, end=end)

    @app.get("/api/settings")
    def settings():
        return db.get_settings()

    @app.put("/api/settings")
    def set_settings(req: SettingsRequest):
        return db.set_settings(**req.model_dump())

    return app


def __getattr__(name: str):
    if name == "app":
        return create_app()
    raise AttributeError(name)
