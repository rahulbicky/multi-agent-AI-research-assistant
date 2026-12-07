"""
agents/supervisor.py
====================
Supervisor / Router Agent.

Classifies the user's latest message into one of four routing targets:
  general | research | rag | coding

Uses ChatGroq for classification — no hardcoded keyword rules.
Falls back to "general" on any error so the system never crashes.
"""

from __future__ import annotations

import logging
import re
from typing import Optional

from langchain_core.messages import HumanMessage, SystemMessage

from core.config import settings
from core.context import recent_exchange_summary
from core.llm import FallbackChatModel
from core.state import AgentState

logger = logging.getLogger(__name__)

VALID_ROUTES = {"general", "research", "rag", "coding", "collaborative"}
_GREETING_RE = re.compile(r"^\s*(?:hi|hello|hey|good\s+(?:morning|afternoon|evening)|thanks?|thank\s+you)[!.\s]*$", re.IGNORECASE)

# ---------------------------------------------------------------------------
# Routing model — light, fast, temperature=0 for deterministic routing
# ---------------------------------------------------------------------------

_router_llm = FallbackChatModel(
    temperature=0,
    primary_model=settings.groq_router_model or settings.groq_model,
    max_retries=1,
)

# ---------------------------------------------------------------------------
# Classification prompt
# ---------------------------------------------------------------------------

SUPERVISOR_SYSTEM_PROMPT = """You are an intelligent query router for a multi-agent AI assistant.
Classify the user's message into EXACTLY ONE of these four specialist agents:

  general   - General knowledge, conceptual explanations, mathematics, logical reasoning,
               writing assistance, education/learning, casual conversation, AND straightforward
               current-fact lookups (e.g., "What is machine learning?", "Explain Transformer
               architecture", "Who is the current Prime Minister of India?", "What is 24 * 17?").
               The General Agent has web search and calculator tools for factual lookups.

  research  - Deep multi-source research, latest news/industry developments, recent AI breakthroughs,
               literature/paper comparisons, stock/market analysis, and multi-step investigations
               (e.g., "Latest developments in Agentic AI?", "What is happening in global AI research?",
               "Latest AI developments in India", "Compare RLHF vs DPO").

  rag       - Questions about uploaded documents, PDFs, DOCX, TXT, MD, CSV, XLSX, PPTX, code files,
               or uploaded images (e.g., "Explain this uploaded PDF", "Summarize the document",
               "Compare these two uploaded papers", "Describe this uploaded image", "What does page 4 say?").

  coding    - Programming, code generation, debugging, refactoring, algorithms, data structures,
               SQL/shell scripts, or code review (e.g., "Write a Python binary search program",
               "Debug this Python function", "Explain time complexity of quicksort").

  collaborative - Complex cross-domain research tasks that explicitly require combining MULTIPLE
               capabilities in one turn: e.g., analyzing uploaded documents AND comparing with latest
               external web/arXiv research, OR conducting multi-source research AND writing an
               implementation/benchmark script.

ROUTING RULES:
- Do NOT send simple factual or conceptual questions to 'research' or 'collaborative' — use 'general'.
- Use 'research' for single-domain web/academic research; use 'rag' for pure uploaded-document questions.
- Use 'collaborative' ONLY when the query genuinely spans multiple domains (e.g. uploaded docs + live research, or research + code implementation).
- Respond with EXACTLY ONE WORD: general, research, rag, coding, or collaborative. No punctuation or explanation.
"""


def _extract_route(raw: str) -> Optional[str]:
    """
    Parse the router LLM's reply into one of VALID_ROUTES.

    Tolerant of extra punctuation/words the model may add (e.g. "research.",
    "Category: research") — looks for an exact match first, then falls back
    to searching for a valid route word anywhere in the reply.
    """
    cleaned = raw.strip().lower().strip(" .:!\"'`")
    if cleaned in VALID_ROUTES:
        return cleaned
    for route in VALID_ROUTES:
        if route in cleaned:
            return route
    return None


def supervisor_node(state: AgentState) -> AgentState:
    """
    Inspect the last human message and route to the correct agent.

    If `preferred_agent` is explicitly set (from UI tool selection), validate
    and honor it deterministically; otherwise classify with Groq.
    Sets state["next_agent"] to one of: general | research | rag | coding
    """
    preferred = (state.get("preferred_agent") or "").strip().lower()
    if preferred in VALID_ROUTES:
        logger.info("Supervisor honored explicit tool mode → %s", preferred)
        return {**state, "next_agent": preferred, "preferred_agent": None}

    messages = state.get("messages", [])

    # Find the last human message for classification
    last_human = ""
    for msg in reversed(messages):
        if isinstance(msg, HumanMessage):
            last_human = msg.content if isinstance(msg.content, str) else str(msg.content)
            break

    if not last_human:
        logger.debug("Supervisor: no human message found, defaulting to general")
        return {**state, "next_agent": "general"}

    # Lightweight fast-path for trivial greetings/thanks (avoids router LLM latency)
    if _GREETING_RE.match(last_human):
        logger.info("Supervisor fast-path greeting → general")
        return {**state, "next_agent": "general"}

    # A short slice of recent turns helps route follow-up questions
    # ("what about last year?") that only make sense with context.
    context = recent_exchange_summary(messages)
    has_docs = False
    try:
        from tools.tools import get_retriever
        uid = state.get("user_id", "")
        tid = state.get("thread_id", "")
        if uid and tid:
            has_docs = get_retriever(uid, tid) is not None
    except Exception:
        has_docs = False

    prompt_messages = [SystemMessage(content=SUPERVISOR_SYSTEM_PROMPT)]
    if has_docs:
        prompt_messages.append(
            SystemMessage(
                content=(
                    "Session state: The user has uploaded document(s) or image(s) in this thread. "
                    "If the message refers to the uploaded file(s), PDF, image, methodology, limitations, "
                    "or asks to summarize/compare them, route to 'rag'."
                )
            )
        )
    if context:
        prompt_messages.append(
            SystemMessage(content=f"Recent conversation context (for reference only):\n{context}")
        )
    prompt_messages.append(HumanMessage(content=last_human))

    # Try once, and retry once more on an unparseable (not a failed-call) reply.
    for attempt in range(2):
        try:
            response = _router_llm.invoke(prompt_messages)
        except Exception as exc:
            logger.error("Supervisor classification error: %s — defaulting to general", exc)
            return {**state, "next_agent": "general"}

        route = _extract_route(str(response.content))
        if route:
            logger.info("Supervisor routed '%s...' → %s", last_human[:60], route)
            return {**state, "next_agent": route}

        logger.warning(
            "Supervisor returned unparseable route '%s' (attempt %d/2)",
            response.content, attempt + 1,
        )

    logger.warning("Supervisor could not classify '%s...', defaulting to general", last_human[:60])
    return {**state, "next_agent": "general"}


# ---------------------------------------------------------------------------
# Routing function (used as conditional edge in graph.py)
# ---------------------------------------------------------------------------

def route_to_agent(state: AgentState) -> str:
    """Return the next node name based on state["next_agent"]."""
    return state.get("next_agent", "general")
