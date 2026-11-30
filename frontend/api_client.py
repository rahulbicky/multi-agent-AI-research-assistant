"""
frontend/api_client.py
======================
Thin HTTP/SSE client for the Streamlit UI → FastAPI backend.

Keeps the Streamlit process light: imports only httpx + streamlit (no
langchain / langgraph / torch / faiss). All AI/data work happens in the API.

Configure via env: API_URL (default http://127.0.0.1:8000/api), INTERNAL_TOKEN.
"""

from __future__ import annotations

import json
import os
from typing import Any, Iterator

import httpx
import streamlit as st

API_URL = os.getenv("API_URL", "http://127.0.0.1:8000/api").rstrip("/")
_INTERNAL_TOKEN = os.getenv("INTERNAL_TOKEN")


@st.cache_resource
def client() -> httpx.Client:
    headers = {"X-Internal-Token": _INTERNAL_TOKEN} if _INTERNAL_TOKEN else {}
    return httpx.Client(
        base_url=API_URL,
        timeout=httpx.Timeout(10.0, read=None),
        headers=headers,
    )


def health() -> bool:
    try:
        r = client().get("/health")
        return r.status_code == 200
    except Exception:
        return False


def ready() -> bool:
    try:
        return client().get("/ready").status_code == 200
    except Exception:
        return False


def list_threads() -> list[dict[str, Any]]:
    r = client().get("/conversations")
    r.raise_for_status()
    return r.json().get("threads", [])


def chat_stream(
    thread_id: str,
    message: str,
    mode: str = "auto",
    preferred_agent: str | None = None,
) -> Iterator[tuple[str, dict[str, Any]]]:
    """Yield (event, data) tuples from the SSE chat endpoint as they arrive."""
    payload: dict[str, Any] = {"thread_id": thread_id, "message": message, "mode": mode}
    if preferred_agent and preferred_agent != "auto":
        payload["preferred_agent"] = preferred_agent
    event = "message"
    with client().stream("POST", "/chat/stream", json=payload, headers={"Accept": "text/event-stream"}) as resp:
        for raw in resp.iter_lines():
            if not raw:
                continue
            if raw.startswith("event:"):
                event = raw[len("event:"):].strip()
            elif raw.startswith("data:"):
                data = raw[len("data:"):].strip()
                try:
                    yield event, json.loads(data) if data else {}
                except json.JSONDecodeError:
                    yield event, {"raw": data}