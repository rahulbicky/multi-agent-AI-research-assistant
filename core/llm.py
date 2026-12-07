"""
core/llm.py
===========
Centralized Groq LLM factory with automatic compatible-model fallback,
rate-limit backoff, and bounded retries (no paid external services).
"""

from __future__ import annotations

import logging
import time
from typing import Any, Optional, Sequence

from langchain_groq import ChatGroq

from core.config import settings

logger = logging.getLogger(__name__)

_FALLBACK_TRIGGERS = (
    "429",
    "rate_limit",
    "too many requests",
    "model_not_found",
    "decommissioned",
    "overloaded",
    "service_unavailable",
    "503",
    "502",
    "tool_use_failed",
    "timeout",
)


def get_model_candidates(primary_model: Optional[str] = None) -> list[str]:
    """Return ordered, deduplicated list of compatible Groq models."""
    primary = (primary_model or settings.groq_model or "").strip()
    raw_fallbacks = [
        m.strip()
        for m in (settings.groq_fallback_models or "").split(",")
        if m.strip()
    ]
    candidates: list[str] = []
    for m in [primary, *raw_fallbacks]:
        if m and m not in candidates:
            candidates.append(m)
    return candidates or ["openai/gpt-oss-20b"]


def build_chat_groq(
    *,
    temperature: float = 0.2,
    model: Optional[str] = None,
    max_retries: int = 2,
) -> ChatGroq:
    """Create a bounded ChatGroq client for a given model."""
    return ChatGroq(
        model=model or settings.groq_model,
        temperature=temperature,
        max_retries=max_retries,
        api_key=settings.groq_api_key,
    )


def _should_fallback(exc: Exception) -> bool:
    msg = str(exc).lower()
    return any(tok in msg for tok in _FALLBACK_TRIGGERS)


def invoke_with_fallback(
    messages: list,
    *,
    temperature: float = 0.2,
    tools: Optional[Sequence[Any]] = None,
    primary_model: Optional[str] = None,
    max_retries: int = 1,
    rate_limit_backoff_s: float = 1.5,
) -> tuple[Any, str]:
    """
    Invoke Groq LLM with automatic fallback across compatible Groq models.

    Returns `(response_message, model_used)`.
    """
    candidates = get_model_candidates(primary_model)
    last_exc: Exception | None = None

    for idx, model_name in enumerate(candidates):
        client: Any = build_chat_groq(
            temperature=temperature,
            model=model_name,
            max_retries=max_retries,
        )
        if tools:
            client = client.bind_tools(list(tools))

        try:
            resp = client.invoke(messages)
            if idx > 0:
                logger.info("Groq fallback succeeded using model '%s'", model_name)
            return resp, model_name
        except Exception as exc:
            last_exc = exc
            has_next = idx + 1 < len(candidates)
            if has_next and _should_fallback(exc):
                logger.warning(
                    "Model '%s' failed (%s); falling back to '%s'",
                    model_name,
                    str(exc)[:120],
                    candidates[idx + 1],
                )
                if "429" in str(exc).lower() or "rate_limit" in str(exc).lower():
                    time.sleep(rate_limit_backoff_s)
                continue
            raise

    assert last_exc is not None
    raise last_exc


class FallbackChatModel:
    """Lightweight ChatModel-compatible wrapper using `invoke_with_fallback`."""

    def __init__(
        self,
        *,
        temperature: float = 0.2,
        tools: Optional[Sequence[Any]] = None,
        primary_model: Optional[str] = None,
        max_retries: int = 1,
    ) -> None:
        self.temperature = temperature
        self.tools = list(tools) if tools else None
        self.primary_model = primary_model
        self.max_retries = max_retries
        self.last_model_used: Optional[str] = None

    def invoke(self, messages: list) -> Any:
        resp, model_used = invoke_with_fallback(
            messages,
            temperature=self.temperature,
            tools=self.tools,
            primary_model=self.primary_model,
            max_retries=self.max_retries,
        )
        self.last_model_used = model_used
        return resp
