"""
frontend/doc_intel.py
=====================
Document Intelligence actions for the right rail: Summary, Extract Text,
Key Findings, Citations. Uses the existing per-thread FAISS retriever and the
configured Groq model. Results are cached per (user, thread, file, action) in
session state so reruns are cheap. No fake data — empty/again gracefully.
"""

from __future__ import annotations

import html
import logging
from typing import List

import streamlit as st
from langchain_core.documents import Document
from langchain_groq import ChatGroq

from core.config import settings
from tools.tools import get_retriever

logger = logging.getLogger(__name__)

_CACHE_KEY = "_doc_intel_cache"


def _llm():
    return ChatGroq(model=settings.groq_model, temperature=0.2, api_key=settings.groq_api_key)


def _retrieve(user_id: str, thread_id: str, query: str) -> List[Document]:
    try:
        retriever = get_retriever(user_id=user_id, thread_id=thread_id)
        return retriever.invoke(query)
    except Exception as exc:  # noqa: BLE001
        logger.warning("doc_intel retrieve failed: %s", exc)
        return []


def _cached(user_id: str, thread_id: str, filename: str, action: str):
    cache = st.session_state.setdefault(_CACHE_KEY, {})
    return cache.get(f"{user_id}:{thread_id}:{filename}:{action}")


def _store(user_id: str, thread_id: str, filename: str, action: str, value: str) -> None:
    st.session_state.setdefault(_CACHE_KEY, {})[f"{user_id}:{thread_id}:{filename}:{action}"] = value


def _context(docs: List[Document], limit: int = 6000) -> str:
    parts = []
    total = 0
    for d in docs:
        text = (d.page_content or "").strip()
        if not text:
            continue
        parts.append(text)
        total += len(text)
        if total > limit:
            break
    return "\n\n".join(parts)


def extract_text(user_id: str, thread_id: str, filename: str) -> str:
    """Return a text preview of the document's indexed chunks."""
    key = _cached(user_id, thread_id, filename, "extract")
    if key is not None:
        return key
    docs = _retrieve(user_id, thread_id, filename or "document")
    text = _context(docs)
    text = text[:8000] + ("…" if len(text) > 8000 else "")
    _store(user_id, thread_id, filename, "extract", text)
    return text


def _summarize(user_id: str, thread_id: str, filename: str, instruction: str, action: str) -> str:
    cached = _cached(user_id, thread_id, filename, action)
    if cached is not None:
        return cached
    docs = _retrieve(user_id, thread_id, filename or "document")
    context = _context(docs)
    if not context.strip():
        return "No indexed content found for this document in this conversation."
    prompt = (
        f"You are analyzing the document '{filename}'. Use ONLY the context below.\n"
        f"Task: {instruction}\n\nContext:\n{context}\n\nAnswer in clean Markdown."
    )
    try:
        resp = _llm().invoke(prompt)
        out = str(resp.content).strip()
    except Exception as exc:  # noqa: BLE001
        out = f"⚠️ Could not analyze document: {exc}"
    _store(user_id, thread_id, filename, action, out)
    return out


def summary(user_id: str, thread_id: str, filename: str) -> str:
    return _summarize(user_id, thread_id, filename, "Write a concise 3-5 bullet summary of the key points.", "summary")


def key_findings(user_id: str, thread_id: str, filename: str) -> str:
    return _summarize(user_id, thread_id, filename, "Extract the key findings, results and conclusions as a bullet list.", "findings")


def citations(user_id: str, thread_id: str, filename: str) -> str:
    """List real source references (filename + page) found in the document."""
    cached = _cached(user_id, thread_id, filename, "citations")
    if cached is not None:
        return cached
    docs = _retrieve(user_id, thread_id, filename or "document")
    seen = []
    for d in docs:
        src = (d.metadata or {}).get("source") or filename
        page = (d.metadata or {}).get("page")
        entry = f"{src} (p.{page})" if page else src
        if entry not in seen:
            seen.append(entry)
    out = "\n".join(f"{i+1}. {html.escape(e)}" for i, e in enumerate(seen)) or "No citations found."
    _store(user_id, thread_id, filename, "citations", out)
    return out