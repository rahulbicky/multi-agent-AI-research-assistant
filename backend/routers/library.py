"""Library router — saved papers, bookmarks, reports, notes, uploaded documents."""

from __future__ import annotations

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from starlette.concurrency import run_in_threadpool

from backend.deps import get_user_id, get_workspace_id
from backend.schemas import SaveLibraryItemRequest, SaveNoteRequest, UpdateNoteRequest
from core import research_store

router = APIRouter(prefix="/api/library", tags=["library"])


# ── Saved items (papers / bookmarks / models / repos / news / india) ──────────
@router.get("/items")
async def list_items(item_type: str | None = None, q: str = "", workspace_id: str = Depends(get_workspace_id)):
    items = await run_in_threadpool(research_store.list_library_items, item_type, workspace_id, q)
    return {"items": items}


@router.post("/items")
async def save_item(req: SaveLibraryItemRequest, workspace_id: str = Depends(get_workspace_id)):
    lib_id = await run_in_threadpool(
        research_store.save_to_library, req.item, req.item_type, workspace_id, req.notes
    )
    return {"ok": True, "lib_id": lib_id}


@router.post("/items/{lib_id}/note")
async def update_item_note(lib_id: str, req: UpdateNoteRequest, workspace_id: str = Depends(get_workspace_id)):
    ok = await run_in_threadpool(research_store.update_library_note, lib_id, req.notes, workspace_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Library item not found")
    return {"ok": True}


@router.delete("/items/{lib_id}")
async def remove_item(lib_id: str, workspace_id: str = Depends(get_workspace_id)):
    ok = await run_in_threadpool(research_store.remove_from_library, lib_id, workspace_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Library item not found")
    return {"ok": True}


@router.get("/check")
async def check(title: str, url: str = "", item_type: str = "paper", workspace_id: str = Depends(get_workspace_id)):
    present = await run_in_threadpool(research_store.is_in_library, title, url, item_type, "", workspace_id)
    return {"in_library": present}


# ── Reports ──────────────────────────────────────────────────────────────────
@router.get("/reports")
async def reports(report_type: str | None = None, workspace_id: str = Depends(get_workspace_id)):
    items = await run_in_threadpool(research_store.list_research_reports, report_type, workspace_id, 100)
    return {"reports": items}


@router.delete("/reports/{report_id}")
async def delete_report(report_id: str, workspace_id: str = Depends(get_workspace_id)):
    ok = await run_in_threadpool(research_store.delete_research_report, report_id, workspace_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Report not found")
    return {"ok": True}


@router.get("/reports/{report_id}/export")
async def export_report(
    report_id: str,
    fmt: str = Query(default="md", pattern="^(md|pdf|docx)$"),
    workspace_id: str = Depends(get_workspace_id),
):
    from fastapi.responses import Response
    from core import export as export_mod

    target = await run_in_threadpool(research_store.get_research_report, report_id, workspace_id)
    if not target:
        raise HTTPException(status_code=404, detail="Report not found")

    title = target.get("title") or "Research Report"
    content = target.get("content") or ""
    msgs = [{"role": "assistant", "content": content}]
    if fmt == "pdf":
        data = await run_in_threadpool(export_mod.export_to_pdf, msgs, title)
        return Response(
            content=data,
            media_type="application/pdf",
            headers={"Content-Disposition": f'attachment; filename="{report_id}.pdf"'},
        )
    if fmt == "docx":
        data = await run_in_threadpool(export_mod.export_to_docx, msgs, title)
        return Response(
            content=data,
            media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            headers={"Content-Disposition": f'attachment; filename="{report_id}.docx"'},
        )
    md_text = f"# {title}\n\n{content}"
    return Response(
        content=md_text.encode("utf-8"),
        media_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{report_id}.md"'},
    )


# ── Notes ────────────────────────────────────────────────────────────────────
@router.get("/notes")
async def notes(workspace_id: str = Depends(get_workspace_id)):
    items = await run_in_threadpool(research_store.list_research_notes, workspace_id)
    return {"notes": items}


@router.post("/notes")
async def save_note(req: SaveNoteRequest, workspace_id: str = Depends(get_workspace_id)):
    note_id = await run_in_threadpool(
        research_store.save_research_note, req.title, req.content, req.tags, req.linked_url, req.note_id, workspace_id
    )
    return {"ok": True, "note_id": note_id}


@router.delete("/notes/{note_id}")
async def delete_note(note_id: str, workspace_id: str = Depends(get_workspace_id)):
    ok = await run_in_threadpool(research_store.delete_research_note, note_id, workspace_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Note not found")
    return {"ok": True}


# ── Uploaded documents (FAISS / RAG) ─────────────────────────────────────────
@router.get("/documents")
async def documents(thread_id: str | None = None, user_id: str = Depends(get_user_id)):
    if thread_id:
        from tools.tools import get_retriever_meta

        docs = await run_in_threadpool(get_retriever_meta, user_id, thread_id)
        return {"documents": docs}
    docs = await run_in_threadpool(research_store.list_all_uploaded_documents, user_id)
    return {"documents": docs}


@router.post("/documents/upload")
async def upload_document(
    file: UploadFile = File(...),
    thread_id: str = Form(...),
    user_id: str = Depends(get_user_id),
    workspace_id: str = Depends(get_workspace_id),
):
    from pathlib import Path
    from tools.tools import (
        IMAGE_EXTS,
        MAX_FILE_SIZE_BYTES,
        MAX_IMAGE_SIZE_BYTES,
        ingest_document,
    )

    ext = Path(file.filename or "").suffix.lstrip(".").lower()
    max_bytes = MAX_IMAGE_SIZE_BYTES if ext in IMAGE_EXTS else MAX_FILE_SIZE_BYTES
    chunk_size = 1024 * 1024  # 1 MiB
    buf = bytearray()
    while True:
        chunk = await file.read(chunk_size)
        if not chunk:
            break
        if len(buf) + len(chunk) > max_bytes:
            limit_mb = max_bytes // (1024 * 1024)
            raise HTTPException(
                status_code=413,
                detail=f"File exceeds the maximum allowed size of {limit_mb} MB.",
            )
        buf.extend(chunk)

    data = bytes(buf)
    try:
        meta = await run_in_threadpool(ingest_document, data, user_id, thread_id, file.filename)
    except ValueError as exc:
        return {"ok": False, "error": str(exc)}
    await run_in_threadpool(
        research_store.log_activity, "document_upload", file.filename or "document", f"{meta.get('chunks', 0)} chunks", "library", workspace_id
    )
    return {"ok": True, "meta": meta}