"""Chat router — token streaming, agent/tool status, sources, stop/regenerate/edit.

Streams the compiled LangGraph via ``stream_mode="messages"`` and translates the
(message_chunk, metadata) tuples into structured Server-Sent Events:

    event: agent   {"agent": "Research"}
    event: tool    {"tool": "duckduckgo_search", "status": "running", "label": "..."}
    event: token   {"content": "..."}
    event: sources {"web": [...], "documents": {...}}
    event: done    {"agent": "Research"}
    event: error   {"message": "..."}
"""

from __future__ import annotations

import asyncio
import json
import logging
from typing import AsyncGenerator

from fastapi import APIRouter, Depends
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from sse_starlette.sse import EventSourceResponse
from starlette.concurrency import iterate_in_threadpool, run_in_threadpool

from backend.deps import get_user_id
from backend.schemas import (
    ChatTurnRequest,
    EditMessageRequest,
    FeedbackRequest,
    RegenerateRequest,
    StopRequest,
)
from core import memory
from core.graph import chatbot

logger = logging.getLogger("backend.chat")
router = APIRouter(prefix="/api/chat", tags=["chat"])

TOOL_STATUS_LABELS = {
    "duckduckgo_search": "Searching the web",
    "search_tool": "Searching the web",
    "rag_tool": "Retrieving document passages",
    "calculator": "Verifying calculations",
    "get_stock_price": "Fetching market data",
}
TOOL_ACTIVITY_TEXT = {
    "duckduckgo_search": "Research Agent searching web",
    "search_tool": "Research Agent searching web",
    "rag_tool": "RAG Agent retrieving documents",
    "calculator": "Running calculation check",
    "get_stock_price": "Research Agent fetching stock data",
}
NODE_ACTIVITY_TEXT = {
    "research_node": ("Research", "Research Agent analyzing request"),
    "rag_node": ("RAG", "RAG Agent retrieving documents"),
    "coding_node": ("Coding", "Coding Agent processing"),
    "general_node": ("General", "General Agent responding"),
    "collaborative_node": ("Collaborative", "Coordinating multi-agent research"),
    "research_synthesis": ("Research", "Preparing final response"),
}
AGENT_LABELS = {
    "General": "General",
    "Research": "Research",
    "RAG": "Document RAG",
    "Coding": "Coding",
    "Collaborative": "Multi-Agent",
}

# Per-(user_id, thread_id) stop flags (in-memory).
_STOP_FLAGS: dict[str, bool] = {}


def _stop_key(user_id: str, thread_id: str) -> str:
    return f"{user_id}:{thread_id}"


def _tool_label(tool_name: str) -> str:
    return TOOL_STATUS_LABELS.get(tool_name, f"Running {tool_name}")


def _parse_tool_payload(raw) -> dict | None:
    if not isinstance(raw, str):
        return None
    try:
        payload = json.loads(raw)
        return payload if isinstance(payload, dict) else None
    except (ValueError, TypeError):
        return None


def _sse(event: str, data: dict) -> dict:
    return {"event": event, "data": json.dumps(data)}


async def _stream_turn(
    user_id: str,
    thread_id: str,
    prompt: str,
    mode: str = "auto",
) -> AsyncGenerator[dict, None]:
    """Yield SSE events for a single graph turn."""
    config = memory.make_config(user_id, thread_id)
    stop_key = _stop_key(user_id, thread_id)
    _STOP_FLAGS[stop_key] = False

    web_sources: list[dict] = []
    doc_sources: dict[str, set] = {}
    agent_name = "General"
    first_token = True
    seen_nodes: set[str] = set()
    active_tools: set[str] = set()
    last_status: tuple[str, str] | None = None

    def emit_status(phase: str, agent: str, label: str) -> dict | None:
        nonlocal last_status
        key = (phase, label)
        if last_status == key:
            return None
        last_status = key
        return _sse("status", {"phase": phase, "agent": agent, "label": label})

    preferred_agent = None if mode == "auto" else mode
    initial_ev = emit_status("routing", "Supervisor", "Supervisor routing request")
    if initial_ev:
        yield initial_ev

    graph_stream = chatbot.stream(
        {
            "messages": [HumanMessage(content=prompt)],
            "user_id": user_id,
            "thread_id": thread_id,
            "next_agent": None,
            "preferred_agent": preferred_agent,
            "agent_name": None,
            "documents": None,
        },
        config=config,
        stream_mode="messages",
    )

    try:
        async for message_chunk, metadata in iterate_in_threadpool(graph_stream):
            if _STOP_FLAGS.get(stop_key):
                break

            node = metadata.get("langgraph_node", "") if isinstance(metadata, dict) else ""
            if node == "supervisor":
                continue

            if node and node not in seen_nodes:
                seen_nodes.add(node)
                info = NODE_ACTIVITY_TEXT.get(node)
                if info:
                    mapped_agent, activity_label = info
                    if mapped_agent != agent_name or node.endswith("_node"):
                        agent_name = mapped_agent
                        yield _sse("agent", {"agent": agent_name, "label": AGENT_LABELS.get(agent_name, agent_name)})
                    ev = emit_status(
                        "synthesizing" if node == "research_synthesis" else "agent",
                        agent_name,
                        activity_label,
                    )
                    if ev:
                        yield ev

            # Detect tool call initiation before ToolMessage completes
            if isinstance(message_chunk, AIMessage):
                tcalls = list(getattr(message_chunk, "tool_calls", None) or [])
                tchunks = list(getattr(message_chunk, "tool_call_chunks", None) or [])
                for tc in [*tcalls, *tchunks]:
                    tname = tc.get("name") if isinstance(tc, dict) else getattr(tc, "name", None)
                    if tname and tname not in active_tools:
                        active_tools.add(tname)
                        yield _sse("tool", {"tool": tname, "status": "running", "label": _tool_label(tname)})
                        act = TOOL_ACTIVITY_TEXT.get(tname)
                        if act:
                            ev = emit_status("tool", agent_name, act)
                            if ev:
                                yield ev

            if isinstance(message_chunk, ToolMessage):
                tool_name = getattr(message_chunk, "name", "tool")
                if tool_name not in active_tools:
                    active_tools.add(tool_name)
                    yield _sse("tool", {"tool": tool_name, "status": "running", "label": _tool_label(tool_name)})

                payload = _parse_tool_payload(message_chunk.content)
                if payload:
                    if payload.get("error"):
                        yield _sse("tool", {"tool": tool_name, "status": "error", "detail": payload["error"]})
                    elif tool_name in ("duckduckgo_search", "search_tool") and payload.get("results"):
                        for r in payload["results"][:5]:
                            if r.get("title") and r.get("link"):
                                entry = {"title": r["title"], "link": r["link"]}
                                if entry not in web_sources:
                                    web_sources.append(entry)
                        yield _sse("tool", {"tool": tool_name, "status": "done", "detail": f"Found {len(payload['results'])} result(s)"})
                    elif tool_name == "rag_tool" and payload.get("passages"):
                        for p in payload["passages"]:
                            src = p.get("source") or "Document"
                            doc_sources.setdefault(src, set())
                            if p.get("page"):
                                doc_sources[src].add(p["page"])
                        yield _sse("tool", {"tool": tool_name, "status": "done", "detail": f"Retrieved {len(payload['passages'])} passage(s)"})
                    else:
                        yield _sse("tool", {"tool": tool_name, "status": "done"})
                else:
                    yield _sse("tool", {"tool": tool_name, "status": "done"})
                active_tools.discard(tool_name)
                continue

            if isinstance(message_chunk, AIMessage) and message_chunk.content:
                tool_calls = getattr(message_chunk, "tool_calls", [])
                if tool_calls and not str(message_chunk.content).strip():
                    continue
                if first_token:
                    first_token = False
                    ev = emit_status("finalizing", agent_name, "Preparing final response")
                    if ev:
                        yield ev
                yield _sse("token", {"content": str(message_chunk.content)})

        # Final agent name from graph state.
        try:
            final_state = await run_in_threadpool(chatbot.get_state, config)
            agent_name = final_state.values.get("agent_name", agent_name) or agent_name
        except Exception:  # noqa: BLE001
            pass

        documents = {src: sorted(pages) for src, pages in doc_sources.items()}
        if web_sources or documents:
            yield _sse("sources", {"web": web_sources, "documents": documents})
        yield _sse("done", {"agent": agent_name, "label": AGENT_LABELS.get(agent_name, agent_name)})

    except Exception as exc:  # noqa: BLE001
        logger.exception("Graph stream error")
        yield _sse("error", {"message": f"Something went wrong while generating a response: {exc}"})
    finally:
        _STOP_FLAGS.pop(stop_key, None)
        try:
            graph_stream.close()
        except Exception:  # noqa: BLE001
            pass


def _ensure_title(user_id: str, thread_id: str, prompt: str) -> None:
    try:
        if not memory.get_thread_title(user_id, thread_id):
            memory.save_thread_title(user_id, thread_id, prompt.strip()[:120] or "New conversation")
    except Exception:  # noqa: BLE001
        pass


@router.post("/stream")
async def stream_chat(req: ChatTurnRequest, user_id: str = Depends(get_user_id)):
    """Stream a chat turn as Server-Sent Events."""
    prompt = req.message.strip()
    if not prompt:
        return EventSourceResponse(_stream_turn(user_id, req.thread_id, "", req.mode))
    _ensure_title(user_id, req.thread_id, prompt)
    try:
        memory.touch_thread(user_id, req.thread_id)
    except Exception:  # noqa: BLE001
        pass
    return EventSourceResponse(_stream_turn(user_id, req.thread_id, prompt, req.mode))


@router.post("/regenerate")
async def regenerate(req: RegenerateRequest, user_id: str = Depends(get_user_id)):
    """Rewind the last human turn and re-run it."""
    prompt = await run_in_threadpool(memory.rewind_for_regeneration, user_id, req.thread_id)
    if not prompt:
        return EventSourceResponse(_stream_turn(user_id, req.thread_id, "", req.mode))
    return EventSourceResponse(_stream_turn(user_id, req.thread_id, prompt, req.mode))


@router.post("/edit")
async def edit_message(req: EditMessageRequest, user_id: str = Depends(get_user_id)):
    """Rewind to an earlier human message and re-run with edited content."""
    ok = await run_in_threadpool(
        memory.rewind_for_edit, user_id, req.thread_id, req.user_message_index
    )
    prompt = req.message.strip()
    if not ok or not prompt:
        return EventSourceResponse(_stream_turn(user_id, req.thread_id, "", req.mode))
    return EventSourceResponse(_stream_turn(user_id, req.thread_id, prompt, req.mode))


@router.post("/stop")
async def stop_generation(req: StopRequest, user_id: str = Depends(get_user_id)):
    """Signal the active stream for a (user, thread) to stop."""
    _STOP_FLAGS[_stop_key(user_id, req.thread_id)] = True
    return {"stopped": True, "thread_id": req.thread_id}


@router.post("/feedback")
async def feedback(req: FeedbackRequest, user_id: str = Depends(get_user_id)):
    value = None if req.feedback == "none" else req.feedback
    if value is None:
        # No "clear" primitive exists; store a neutral marker by deleting via empty feedback.
        memory.save_message_feedback(user_id, req.thread_id, req.message_index, "")
    else:
        memory.save_message_feedback(user_id, req.thread_id, req.message_index, value)
    return {"ok": True}


@router.get("/feedback/{thread_id}/{message_index}")
async def get_feedback(thread_id: str, message_index: int, user_id: str = Depends(get_user_id)):
    return {"feedback": memory.get_message_feedback(user_id, thread_id, message_index)}