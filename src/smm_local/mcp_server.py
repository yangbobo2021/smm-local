"""MCP stdio adapter over the same archive API."""

from __future__ import annotations

import argparse
import json
import os
from typing import Literal
from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations
from pydantic import StrictInt

from .core import Archive, shared_db_path
from .federation import configure_and_start, read_archive, search_archive
from .service import Action, control_source, maintain
from .documents import Documents
from .document_search import search as document_search,read as document_read
from .document_sync import hub_projects,hub_sources,combined_listing


def create_mcp(archive: Archive | None = None) -> FastMCP:
    db = archive or Archive(shared_db_path())
    server = FastMCP("smm-local")
    from .archive_access import ArchiveBusy
    try:
        documents=Documents(db)
    except ArchiveBusy:
        documents=None
    def local_documents():
        nonlocal documents
        if documents is None:documents=Documents(db)
        return documents
    readonly = ToolAnnotations(readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False)

    @server.tool(annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=False, openWorldHint=False))
    def manage_sync(action: Action, source: str | None = None) -> dict:
        """Manage local SMM sync. status starts/reuses the service and returns its state; open opens its status page; sync runs one sync; pause persists a pause for automatic sync; resume reenables it. A manual sync leaves the pause setting unchanged."""
        try:
            return maintain(db, action, source)
        except (OSError, RuntimeError, ValueError) as exc:
            return {"ok": False, "error": str(exc)}

    @server.tool(annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=False, openWorldHint=False))
    def set_source_enabled(source: str, enabled: bool) -> dict:
        """Enable or disable a registered local conversation source by ID."""
        return control_source(db, source, enabled)

    @server.tool(annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=False, openWorldHint=True))
    def configure_hub(address: str, device_name: str, token_file: str | None = None) -> dict:
        """Configure Hub lookup and this computer's name. New connections do not upload dialogue until a Web/CLI upload choice. Use a credential file, never its contents in chat."""
        return configure_and_start(db, address, device_name, token_file)

    @server.tool(annotations=readonly)
    def search_conversations(query: str, scope: str = "all", project_id: int | None = None, limit: int = 5, current_session_id: str | None = None, current_source: str | None = None, include_current: bool = False, local: bool = False, hub_project_id: StrictInt | None = None) -> str:
        """Search local and configured Hub candidates together, reranked locally; unuploaded local conversations participate. Project scope uses Hub direct links online, only the requested local project on Hub failure; local=true uses local links. Pass the returned reference to read_conversation for exact evidence. Previews default to 600 characters."""
        current_id = current_session_id or os.environ.get("CODEX_THREAD_ID") or os.environ.get("CODEX_SESSION_ID") or os.environ.get("CLAUDE_SESSION_ID")
        source = current_source or ("codex" if os.environ.get("CODEX_THREAD_ID") or os.environ.get("CODEX_SESSION_ID") else "claude-code" if os.environ.get("CLAUDE_SESSION_ID") else None)
        size = int(os.environ.get("SMM_SEARCH_PREVIEW_CHARS", "600"))
        return json.dumps(search_archive(db, query, local=local, scope=scope, project_id=project_id, hub_project_id=hub_project_id, limit=limit, current_session_id=current_id, current_source=source, include_current=include_current, preview_chars=size), ensure_ascii=False)

    @server.tool(annotations=readonly)
    def read_conversation(conversation_id: int | None = None, start: int | None = None, end: int | None = None,
                          hub_id: str | None = None, hub_message_id: int | None = None,
                          reference: str | None = None) -> str:
        """Read original messages using the exact search reference. Old integer/hub_id/message_id calls remain supported; never reuse another archive's numeric ID."""
        return json.dumps(read_archive(db, conversation_id, start=start, end=end, hub_id=hub_id,
                                       hub_message_id=hub_message_id, reference=reference), ensure_ascii=False)

    @server.tool(annotations=readonly)
    def list_projects(include_hub: bool = False) -> str:
        """List project IDs, source paths, direct links, and conversation counts. include_hub=true returns both lists with per-endpoint coverage and an unavailable reason; the default Local array is unchanged."""
        return json.dumps(combined_listing(db) if include_hub else db.projects(), ensure_ascii=False)

    @server.tool(annotations=readonly)
    def list_feishu_sources() -> str:
        """Read cached Feishu account/project/source/task state. No upstream calls or login. Configure and select chats, use one-shot incremental sync or explicitly enable auto updates; all entrances respect persistent sync/paused/excluded choices. One local project."""
        from .feishu import Feishu
        return json.dumps(Feishu(db).status(), ensure_ascii=False)

    @server.tool(annotations=readonly)
    def get_feishu_sync_status(source_id: str | None = None) -> str:
        """Read cached auto configuration, persistent policies, message/thread coverage, lag and blockers. Optional source_id comes from policy list. Never starts pulls, changes choices or authorizes; manage explicitly via smm feishu CLI."""
        from .feishu import Feishu
        return json.dumps(Feishu(db).auto_status(source_id),ensure_ascii=False)

    @server.tool(annotations=readonly)
    def get_feishu_storage_status() -> str:
        """Read local Feishu space, retention, legacy protection and maintenance tasks.
        No upstream CLI, background pull, preview, optimization or deletion.
        Explicit storage preview/optimize/stop are available only in Web/CLI.
        """
        from .feishu_storage import Storage
        return json.dumps(Storage(db).status(),ensure_ascii=False)

    @server.tool(annotations=readonly)
    def read_feishu_context(reference: str, page_token: str | None = None, limit: StrictInt = 20) -> str:
        """Expand saved Feishu context using a single matched message reference. Default 20, range 1–50. Use returned previous/next tokens with the same limit. Roots/parents are separate related messages; missing coverage is explicit. Never fetches Feishu or attachments."""
        from .feishu import Feishu
        return json.dumps(Feishu(db).context(reference, page_token, limit), ensure_ascii=False)

    @server.tool(annotations=readonly)
    def search_feishu_knowledge(query: str, scope: str = 'project', project_id: StrictInt | None = None,
                               local: bool = False, limit: StrictInt = 5) -> str:
        """Search saved Beijing-calendar days, Feishu Docx, Sheets and Bitable together. Default Feishu project; other roots use direct project links. Never fetches/organizes upstream content. Use each result's reference for exact reading."""
        from .feishu_knowledge import Knowledge
        return json.dumps(Knowledge(db).search(query,scope,project_id,local,limit),ensure_ascii=False)

    @server.tool(annotations=readonly)
    def read_feishu_knowledge(reference: str, page_token: str | None = None, limit: StrictInt = 20,
                             start: StrictInt | None = None, end: StrictInt | None = None, view: str = 'text',
                             table_id: str | None = None, row_start: StrictInt | None = None,
                             row_end: StrictInt | None = None, column_start: StrictInt | None = None,
                             column_end: StrictInt | None = None, associations_page_token: str | None = None) -> str:
        """Read exact saved day/message, cloud document or table from its signed reference. Days paginate 1–50 messages; text uses character windows, table rows/columns are 1-based end-exclusive. Bitable returns stable record/field IDs. No upstream calls or original-file export."""
        from .feishu_knowledge import Knowledge
        return json.dumps(Knowledge(db).read(reference,page_token,limit,start,end,view,table_id,row_start,row_end,column_start,column_end,associations_page_token),ensure_ascii=False)

    @server.tool(annotations=readonly)
    def list_feishu_materials(source_id: str | None = None) -> str:
        """List saved associated cloud materials including unread/failed/partial states and source controls. No discovery, authorization, refresh or content processing. Enable and refresh explicitly using Web/CLI."""
        from .feishu_knowledge import Knowledge
        return json.dumps(Knowledge(db).materials(source_id),ensure_ascii=False)

    @server.tool(annotations=readonly)
    def resolve_project(cwd: str) -> str:
        """Find the configured project for a working directory or its nearest parent."""
        return json.dumps(db.resolve_project(cwd), ensure_ascii=False)

    @server.tool(annotations=readonly)
    def list_document_sources(hub: bool = False, include_hub: bool = False) -> str:
        """List explicitly configured Local sources by default. include_hub=true returns both endpoints with coverage and an unavailable reason while preserving Local results. hub=true requests only Hub. No scan or sync. Configure with Web or smm documents; supports captured Markdown/TXT, Word, Excel and PDF snapshots; optional processing is configured at the creating endpoint."""
        return json.dumps(combined_listing(db, sources=True) if include_hub else hub_sources(db) if hub else local_documents().sources(), ensure_ascii=False)

    @server.tool(annotations=readonly)
    def search_documents(query: str, scope: str = 'all', project_id: StrictInt | None = None, limit: StrictInt = 5, local: bool = False, hub_project_id: StrictInt | None = None) -> str:
        """Search captured local and Hub documents with a common direct project range and local reranking. local=true uses local links; hub_project_id selects an explicit remote root. Never scans files. Results include capture version, coverage and a signed reference; use read_document for evidence."""
        return json.dumps(document_search(db,query, scope=scope, project_id=project_id, hub_project_id=hub_project_id,limit=limit,local=local), ensure_ascii=False)

    @server.tool(annotations=readonly)
    def read_document(reference: str, start: StrictInt | None = None, end: StrictInt | None = None,
                      view: Literal['text', 'table', 'original-info'] = 'text', table_id: str | None = None,
                      row_start: StrictInt | None = None, row_end: StrictInt | None = None,
                      column_start: StrictInt | None = None, column_end: StrictInt | None = None) -> str:
        """Read the exact saved snapshot: text uses the signed hit window or Unicode [start,end), max16000; table uses its table_id and optional 1-based exclusive row/column windows with source headers. original-info returns saved original metadata, not bytes or a file-writing action. Old content/processing versions or invalid qualifications require a new search. Never reads the source or runs processing."""
        return json.dumps(document_read(db,reference, start=start, end=end, view=view, table_id=table_id, row_start=row_start, row_end=row_end, column_start=column_start, column_end=column_end), ensure_ascii=False)

    return server


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--db", help="覆盖档案路径（用于独立测试实例）")
    args = parser.parse_args()
    from .archive_access import ArchiveBusy
    path=args.db or shared_db_path()
    try:
        archive=Archive(path)
    except ArchiveBusy:
        archive=Archive(path,initialize=False)
    create_mcp(archive).run(transport="stdio")


if __name__ == "__main__":
    main()
