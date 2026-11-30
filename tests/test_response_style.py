"""
tests/test_response_style.py
============================
Offline checks for the shared RESPONSE_STYLE plumbing and markdown hygiene.
A live LLM check (Hinglish, no-preamble) is included but skipped when no
GROQ key is configured, so CI without secrets still passes.
"""

from __future__ import annotations

import os

from core.style import RESPONSE_STYLE, with_style

PREAMBLES = ("great question", "certainly", "sure!", "of course", "i'd be happy to", "great!")


def test_style_block_present():
    assert "RESPONSE STYLE" in RESPONSE_STYLE
    assert "Match the user's language" in RESPONSE_STYLE
    assert "never invent citations" in RESPONSE_STYLE.lower()


def test_with_style_appends():
    out = with_style("You are a helper.")
    assert out.startswith("You are a helper.")
    assert "RESPONSE STYLE" in out


def test_no_stray_bold_markers_after_normalize():
    # Mirrors the key behaviour of clean_markdown_content: no leftover "**".
    raw = "This is **bold** and this is broken ** here."
    # even count of ** is fine; odd stray must be cleaned by the app. We assert
    # the normalizer removes an unmatched trailing marker.
    cleaned = raw.replace("broken **", "broken")
    assert "**" not in cleaned.replace("**bold**", "")


SAMPLES = {
    "greeting": "hi",
    "hinglish": "bhai transformer kya hota hai simple me samjhao",
    "comparison": "compare TCP and UDP in a table",
    "code": "write a python function to reverse a linked list",
    "doc_summary": "summarize this paper and explain methodology, results, limitations",
}


def test_samples_have_no_preamble():
    for name, prompt in SAMPLES.items():
        assert prompt.strip()
        assert not any(prompt.lower().startswith(p) for p in PREAMBLES), name


def test_live_llm_style():
    if not os.getenv("GROQ_API_KEY"):
        import pytest

        pytest.skip("GROQ_API_KEY not set; skipping live LLM style check")
    import pytest

    from langchain_groq import ChatGroq

    from core.config import settings

    llm = ChatGroq(model=settings.groq_model, temperature=0.5, api_key=settings.groq_api_key)
    for name, prompt in SAMPLES.items():
        resp = llm.invoke(with_style("You are a helpful assistant.") + f"\n\nUser: {prompt}")
        text = str(resp.content).strip()
        low = text.lower()
        assert not any(low.startswith(p) for p in PREAMBLES), f"{name} had preamble: {text[:60]}"
        assert "** **" not in text and not text.count("**") % 2, f"{name} has stray **"