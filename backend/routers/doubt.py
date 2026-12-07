"""Doubt router — the isolated Contextual Doubt Window (separate from main chat)."""

from __future__ import annotations

import json
from typing import AsyncGenerator

from fastapi import APIRouter, Depends
from sse_starlette.sse import EventSourceResponse
from starlette.concurrency import iterate_in_threadpool, run_in_threadpool

from backend.deps import get_user_id
from backend.schemas import ContextualFloatRequest, DoubtAnswerRequest
from core import doubt, memory
from core.config import settings

router = APIRouter(prefix="/api/doubt", tags=["doubt"])


@router.get("/{thread_id}/{message_index}")
async def get_doubt(thread_id: str, message_index: int, user_id: str = Depends(get_user_id)):
    meta = await run_in_threadpool(memory.get_doubt_meta, user_id, thread_id, message_index)
    messages = await run_in_threadpool(memory.get_doubt_messages, user_id, thread_id, message_index)
    return {"meta": meta, "messages": messages}


@router.delete("/{thread_id}/{message_index}")
async def clear_doubt(thread_id: str, message_index: int, user_id: str = Depends(get_user_id)):
    await run_in_threadpool(memory.clear_doubt_messages, user_id, thread_id, message_index)
    return {"ok": True}


async def _stream_doubt(user_id: str, req: DoubtAnswerRequest) -> AsyncGenerator[dict, None]:
    history = await run_in_threadpool(memory.get_doubt_messages, user_id, req.thread_id, req.message_index)
    history_payload = [{"role": m["role"], "content": m["content"]} for m in history]

    # Ensure meta exists so the panel can be restored later.
    await run_in_threadpool(
        memory.save_doubt_meta, user_id, req.thread_id, req.message_index, req.original_prompt, req.original_response
    )
    await run_in_threadpool(memory.add_doubt_message, user_id, req.thread_id, req.message_index, "user", req.query)

    def produce():
        try:
            for chunk in doubt.stream_doubt_answer(
                req.original_prompt, req.original_response, history_payload, req.query
            ):
                yield chunk
        except Exception as exc:  # noqa: BLE001
            yield f"⚠️ Unable to answer doubt: {exc}"

    full = []
    try:
        async for chunk in iterate_in_threadpool(produce()):
            full.append(chunk)
            yield {"event": "token", "data": json.dumps({"content": chunk})}
    finally:
        answer = "".join(full)
        await run_in_threadpool(
            memory.add_doubt_message, user_id, req.thread_id, req.message_index, "assistant", answer
        )
    yield {"event": "done", "data": json.dumps({"content": "".join(full)})}


@router.post("/answer")
async def answer(req: DoubtAnswerRequest, user_id: str = Depends(get_user_id)):
    return EventSourceResponse(_stream_doubt(user_id, req))


async def _stream_contextual(user_id: str, req: ContextualFloatRequest) -> AsyncGenerator[dict, None]:
    """Stream a page-aware answer for the Global Floating Chat Window without touching main chat."""
    from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
    from langchain_groq import ChatGroq

    rag_context = ""
    if req.float_thread_id:
        try:
            from tools.tools import get_retriever
            retriever = await run_in_threadpool(get_retriever, user_id, req.float_thread_id)
            if retriever is not None:
                docs = await run_in_threadpool(retriever.invoke, req.query)
                if docs:
                    snippets = []
                    for d in docs[:4]:
                        src = d.metadata.get("source", "uploaded file")
                        pg = d.metadata.get("page")
                        cite = f"{src}, p.{pg}" if pg else src
                        snippets.append(f"[{cite}]\n{d.page_content[:900]}")
                    rag_context = "\n\n---\n\n".join(snippets)
        except Exception:
            rag_context = ""

    ctx_parts = [f"Current Page: {req.page_title} ({req.page_id})"]
    if req.item_title:
        ctx_parts.append(f"Selected {req.item_type or 'Item'}: {req.item_title}")
    if req.item_url:
        ctx_parts.append(f"Source URL: {req.item_url}")
    if req.item_content:
        ctx_parts.append(f"Page/Item Content:\n{req.item_content[:3500]}")
    if rag_context:
        ctx_parts.append(f"Uploaded File Context:\n{rag_context}")

    system_prompt = (
        "You are the Global Contextual AI Assistant in the Multi-Agent AI Research Platform.\n"
        "You help the user understand whatever page, paper, news article, scheme, report, or uploaded file "
        "they are currently viewing — without altering their main conversation.\n\n"
        "=== ACTIVE CONTEXT ===\n"
        + "\n".join(ctx_parts)
        + "\n\n=== RULES ===\n"
        "1. Answer clearly and concisely using clean GitHub-flavored markdown.\n"
        "2. Ground your answer in the Active Context above when relevant. If the user asks about page content "
        "that was NOT provided in Active Context, be honest and say you don't see that specific item selected yet.\n"
        "3. Cite uploaded filenames/pages if answering from Uploaded File Context.\n"
    )

    lc_msgs = [SystemMessage(content=system_prompt)]
    for m in req.history[-8:]:
        role = m.get("role", "user")
        content = (m.get("content") or "").strip()
        if not content:
            continue
        lc_msgs.append(HumanMessage(content=content) if role == "user" else AIMessage(content=content))
    lc_msgs.append(HumanMessage(content=req.query))

    llm = ChatGroq(
        model=settings.groq_model,
        temperature=0.3,
        max_retries=2,
        api_key=settings.groq_api_key,
    )

    def _produce_contextual():
        for chunk in llm.stream(lc_msgs):
            text = getattr(chunk, "content", "") or ""
            if text:
                yield text

    full: list[str] = []
    try:
        async for text in iterate_in_threadpool(_produce_contextual()):
            full.append(text)
            yield {"event": "token", "data": json.dumps({"content": text})}
    except Exception as exc:  # noqa: BLE001
        err = f"⚠️ Unable to answer right now: {exc}"
        full.append(err)
        yield {"event": "token", "data": json.dumps({"content": err})}

    yield {"event": "done", "data": json.dumps({"content": "".join(full)})}


@router.post("/contextual")
async def contextual_answer(req: ContextualFloatRequest, user_id: str = Depends(get_user_id)):
    return EventSourceResponse(_stream_contextual(user_id, req))