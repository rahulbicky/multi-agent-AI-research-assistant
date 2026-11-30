"""Conversations router — thread listing, search, rename, delete, restore, export."""

from __future__ import annotations

import json
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from starlette.concurrency import run_in_threadpool

from backend.deps import get_user_id
from backend.schemas import RenameThreadRequest
from core import export, memory
from core.graph import chatbot

router = APIRouter(prefix="/api/conversations", tags=["conversations"])


def _extract_tool_sources(
    tool_msg: ToolMessage,
    web_sources: list[dict],
    doc_sources: dict[str, set],
) -> None:
    """Accumulate web/document citations from a ToolMessage into source collections."""
    raw = tool_msg.content
    if not isinstance(raw, str):
        return
    try:
        payload = json.loads(raw)
    except (ValueError, TypeError):
        return
    if not isinstance(payload, dict):
        return

    tool_name = getattr(tool_msg, "name", "")
    if tool_name in ("duckduckgo_search", "search_tool") and payload.get("results"):
        for r in payload["results"][:5]:
            if r.get("title") and r.get("link"):
                entry = {"title": r["title"], "link": r["link"]}
                if entry not in web_sources:
                    web_sources.append(entry)
    elif tool_name == "rag_tool" and payload.get("passages"):
        for p in payload["passages"]:
            src = p.get("source") or "Document"
            doc_sources.setdefault(src, set())
            if p.get("page"):
                doc_sources[src].add(p["page"])


@router.get("")
async def list_conversations(user_id: str = Depends(get_user_id)):
    threads = await run_in_threadpool(memory.load_all_threads_detailed, user_id)
    return {"threads": threads}


@router.get("/search")
async def search_conversations(q: str = Query(default=""), user_id: str = Depends(get_user_id)):
    ids = await run_in_threadpool(memory.search_user_threads, user_id, q)
    titles = await run_in_threadpool(memory.load_all_thread_titles, user_id)
    results = [{"thread_id": tid, "title": titles.get(tid) or "Chat"} for tid in ids]
    return {"results": results}


@router.get("/{thread_id}/messages")
async def get_messages(thread_id: str, user_id: str = Depends(get_user_id)):
    """Restore a thread's messages, feedback, citations, doubts, and uploaded docs."""
    config = memory.make_config(user_id, thread_id)
    try:
        state = await run_in_threadpool(chatbot.get_state, config)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=404, detail=f"Thread not found: {exc}") from exc

    raw = state.values.get("messages", [])
    agent = state.values.get("agent_name", "General")
    restored: list[dict] = []
    pending_web: list[dict] = []
    pending_docs: dict[str, set] = {}

    for m in raw:
        if isinstance(m, HumanMessage):
            pending_web = []
            pending_docs = {}
            c = str(m.content or "").strip()
            if c and (not restored or restored[-1]["role"] != "user" or restored[-1]["content"] != c):
                restored.append({
                    "id": getattr(m, "id", None) or f"msg_{uuid.uuid4().hex[:12]}",
                    "role": "user",
                    "content": c,
                    "agent_name": None,
                })
        elif isinstance(m, ToolMessage):
            _extract_tool_sources(m, pending_web, pending_docs)
        elif isinstance(m, AIMessage) and m.content:
            tool_calls = getattr(m, "tool_calls", [])
            c = str(m.content or "").strip()
            if tool_calls and not c:
                continue
            if c and (not restored or restored[-1]["role"] != "assistant" or restored[-1]["content"] != c):
                msg_idx = len(restored)
                fb = await run_in_threadpool(memory.get_message_feedback, user_id, thread_id, msg_idx)
                doubt_msgs = await run_in_threadpool(memory.get_doubt_messages, user_id, thread_id, msg_idx)
                docs_bundle = {src: sorted(pages) for src, pages in pending_docs.items()}
                sources = (
                    {"web": list(pending_web), "documents": docs_bundle}
                    if (pending_web or docs_bundle)
                    else None
                )
                restored.append({
                    "id": getattr(m, "id", None) or f"msg_{uuid.uuid4().hex[:12]}",
                    "role": "assistant",
                    "content": c,
                    "agent_name": agent,
                    "feedback": fb if fb in ("like", "dislike") else None,
                    "doubt_count": len(doubt_msgs),
                    "sources": sources,
                })

    title = await run_in_threadpool(memory.get_thread_title, user_id, thread_id)
    try:
        from tools.tools import get_retriever_meta

        docs = await run_in_threadpool(get_retriever_meta, user_id, thread_id)
    except Exception:  # noqa: BLE001
        docs = []

    return {
        "thread_id": thread_id,
        "title": title or "Chat",
        "messages": restored,
        "agent_name": agent,
        "documents": docs,
    }


@router.post("/{thread_id}/rename")
async def rename(thread_id: str, req: RenameThreadRequest, user_id: str = Depends(get_user_id)):
    try:
        await run_in_threadpool(memory.save_thread_title, user_id, thread_id, req.title)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"ok": True, "title": req.title}


@router.delete("/{thread_id}")
async def delete(thread_id: str, user_id: str = Depends(get_user_id)):
    # Remove the thread's FAISS index too (best-effort).
    try:
        from tools.tools import delete_vector_store

        await run_in_threadpool(delete_vector_store, user_id, thread_id)
    except Exception:  # noqa: BLE001
        pass
    ok = await run_in_threadpool(memory.delete_thread, user_id, thread_id)
    return {"ok": ok}


@router.get("/{thread_id}/export")
async def export_conversation(
    thread_id: str,
    fmt: str = Query(default="md", pattern="^(md|txt)$"),
    user_id: str = Depends(get_user_id),
):
    data = await get_messages(thread_id, user_id)
    messages = data["messages"]
    title = data["title"]
    content = export.export_to_markdown(messages, title) if fmt == "md" else export.export_to_txt(messages, title)
    safe = "".join(c for c in title if c.isalnum() or c in (" ", "-", "_")).strip() or "conversation"
    return {
        "filename": f"{safe}.{fmt}",
        "content": content,
        "media_type": "text/markdown" if fmt == "md" else "text/plain",
    }