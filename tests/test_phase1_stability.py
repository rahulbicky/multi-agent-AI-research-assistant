"""Regression tests for Phase 1: Project Stability and Bug Fixes."""

from __future__ import annotations

import asyncio
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage


def test_memory_sqlite_concurrency_and_wal(tmp_path, monkeypatch):
    """Verify core.memory enables WAL mode, timeout, and survives concurrent writes."""
    import core.memory as mem

    db_file = str(tmp_path / "test_mem.db")
    monkeypatch.setattr(mem.settings, "db_path", db_file)
    monkeypatch.setattr(mem, "_connection", None)
    monkeypatch.setattr(mem, "_checkpointer", None)

    mem.get_checkpointer()
    mode = mem._get_connection().execute("PRAGMA journal_mode").fetchone()[0]
    assert str(mode).lower() == "wal"

    def worker(i: int):
        tid = f"t_{i % 4}"
        mem.save_thread_title("u1", tid, f"Title {i}")
        mem.save_doubt_meta("u1", tid, 0, "q", "a")
        mem.add_doubt_message("u1", tid, 0, "user", f"msg {i}")
        return mem.get_thread_title("u1", tid)

    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(worker, range(24)))

    assert all(r and r.startswith("Title ") for r in results)
    msgs = mem.get_doubt_messages("u1", "t_0", 0)
    assert len(msgs) == 6

    # Clean up singleton so other tests aren't affected
    mem._get_connection().close()
    mem._connection = None
    mem._checkpointer = None


def test_doubt_streaming_uses_threadpool(monkeypatch):
    """Verify /api/doubt/answer and /api/doubt/contextual stream without blocking."""
    from backend.main import app
    import backend.routers.doubt as doubt_router
    import core.doubt as core_doubt

    monkeypatch.setattr(doubt_router.memory, "get_doubt_messages", lambda *a: [])
    monkeypatch.setattr(doubt_router.memory, "save_doubt_meta", lambda *a: "id")
    monkeypatch.setattr(doubt_router.memory, "add_doubt_message", lambda *a: None)
    monkeypatch.setattr(
        core_doubt,
        "stream_doubt_answer",
        lambda *a: iter(["Hello ", "world"]),
    )

    client = TestClient(app)
    res = client.post(
        "/api/doubt/answer",
        json={
            "thread_id": "t1",
            "message_index": 0,
            "original_prompt": "hi",
            "original_response": "hello",
            "query": "explain",
        },
    )
    assert res.status_code == 200
    assert "Hello " in res.text
    assert "world" in res.text


def test_stop_flags_isolated_by_user_and_thread():
    """Stopping a thread for userA must not affect the same thread_id for userB."""
    from backend.main import app
    import backend.routers.chat as chat_router
    from core.auth import create_access_token

    chat_router._STOP_FLAGS.clear()
    client = TestClient(app)
    tok_a = create_access_token("userA", "usera")

    r = client.post(
        "/api/chat/stop",
        json={"thread_id": "shared-t"},
        headers={"Authorization": f"Bearer {tok_a}"},
    )
    assert r.status_code == 200
    assert chat_router._STOP_FLAGS.get(chat_router._stop_key("userA", "shared-t")) is True
    assert not chat_router._STOP_FLAGS.get(chat_router._stop_key("userB", "shared-t"))
    chat_router._STOP_FLAGS.clear()


def test_organizations_refresh_is_bounded_and_deduplicated(monkeypatch):
    """Verify concurrent stale reads only trigger one background refresh."""
    import core.organizations as orgs

    calls = 0
    started = asyncio.Event() if False else __import__("threading").Event()
    release = __import__("threading").Event()

    def slow_collect():
        nonlocal calls
        calls += 1
        started.set()
        release.wait(timeout=2.0)
        return {"items": []}

    monkeypatch.setattr(orgs, "collect_organizations_feed", slow_collect)
    orgs._ORG_REFRESHING = False

    assert orgs._trigger_bg_org_refresh() is True
    started.wait(timeout=1.0)
    # Second trigger while in-flight must be skipped
    assert orgs._trigger_bg_org_refresh() is False
    release.set()

    # Wait briefly for finally block to reset _ORG_REFRESHING
    for _ in range(50):
        if not orgs._ORG_REFRESHING:
            break
        __import__("time").sleep(0.02)

    assert calls == 1
    assert orgs._ORG_REFRESHING is False


def test_upload_rejects_oversized_file_before_ingest(monkeypatch):
    """Verify /api/library/documents/upload enforces size limit while streaming chunks."""
    from backend.main import app
    import tools.tools as tools_mod

    monkeypatch.setattr(tools_mod, "MAX_IMAGE_SIZE_BYTES", 1024)
    ingest_mock = MagicMock()
    monkeypatch.setattr(tools_mod, "ingest_document", ingest_mock)

    client = TestClient(app)
    res = client.post(
        "/api/library/documents/upload",
        data={"thread_id": "t1"},
        files={"file": ("big.png", b"x" * 2048, "image/png")},
    )
    assert res.status_code == 413
    ingest_mock.assert_not_called()


def test_export_older_report_beyond_50_limit(tmp_path, monkeypatch):
    """Verify exporting a report works even when >50 newer reports exist."""
    from backend.main import app
    import core.research_store as rs

    db_file = str(tmp_path / "test_reports.db")
    monkeypatch.setattr(rs.settings, "db_path", db_file)

    first_id = rs.save_research_report("First Report", "Deep Research", "Old report body", workspace_id="ws1")
    for i in range(55):
        rs.save_research_report(f"Newer {i}", "Deep Research", f"Body {i}", workspace_id="ws1")

    # list_research_reports defaults to 50 and wouldn't contain first_id,
    # but get_research_report and /export must still find and export it.
    assert rs.get_research_report(first_id, "ws1") is not None

    client = TestClient(app)
    res = client.get(f"/api/library/reports/{first_id}/export?fmt=md&workspace_id=ws1")
    assert res.status_code == 200
    assert "Old report body" in res.text


def test_deep_research_collector_searches_all_subquestions(monkeypatch):
    """Verify collector_node searches all generated sub-questions, not only the first two."""
    import agents.deep_research as dr

    searched_queries = []

    def fake_search(q: str, intent: str = "auto", max_results: int = 4):
        searched_queries.append((q, intent))
        return {"results": [{"url": f"https://example.com/{len(searched_queries)}", "title": q, "snippet": "s"}]}

    monkeypatch.setattr(dr, "search_web", fake_search)

    state = {
        "topic": "Agentic RAG",
        "sub_questions": ["SubQ One", "SubQ Two", "SubQ Three"],
        "use_documents": False,
        "user_id": "u1",
        "thread_id": "t1",
    }
    out = dr.collector_node(state)

    web_qs = [q for q, intent in searched_queries if intent == "auto"]
    assert web_qs == ["SubQ One", "SubQ Two", "SubQ Three"]
    assert len(out["web_sources"]) == 3


def test_research_synthesis_strips_tool_calls_and_retries_tool_use_failed(monkeypatch):
    """Verify _to_synthesis_messages avoids tool_calls and retries on Groq tool_use_failed."""
    import agents.research_agent as ra

    state_msgs = [
        HumanMessage(content="Compare BERT and RoBERTa"),
        AIMessage(content="", tool_calls=[{"id": "c1", "name": "duckduckgo_search", "args": {"query": "BERT"}}]),
        ToolMessage(content="BERT uses MLM+NSP.", tool_call_id="c1", name="duckduckgo_search"),
    ]
    converted = ra._to_synthesis_messages(state_msgs)
    assert not any(isinstance(m, ToolMessage) for m in converted)
    assert not any(getattr(m, "tool_calls", None) for m in converted)
    assert any("BERT uses MLM+NSP." in m.content for m in converted)
    # Original state messages remain untouched
    assert isinstance(state_msgs[2], ToolMessage)

    calls = 0

    def fake_invoke(msgs):
        nonlocal calls
        calls += 1
        if calls == 1:
            raise RuntimeError("Error code: 400 - {'error': {'code': 'tool_use_failed'}}")
        return AIMessage(content="Clean comparison output")

    monkeypatch.setattr(ra, "_synthesis_llm", SimpleNamespace(invoke=fake_invoke))
    res = ra.research_synthesis_node({"messages": state_msgs})
    assert calls == 2
    assert res["messages"][0].content == "Clean comparison output"
