"""
agents/general_agent.py
========================
General Chat Agent.

Handles casual conversation, greetings, general knowledge, and everything
that doesn't require specialised tools. Has access to web search and
calculator as optional fallbacks.

MCP tools are injected at graph build time if available.
"""

from __future__ import annotations

import logging

from langchain_core.messages import AIMessage, SystemMessage
from langchain_groq import ChatGroq
from langgraph.prebuilt import ToolNode, tools_condition

from core.config import settings
from core.context import trim_history
from core.state import AgentState
from core.style import with_style
from tools.tools import GENERAL_TOOLS
from tools.mcp_tools import load_mcp_tools

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# System prompt
# ---------------------------------------------------------------------------

GENERAL_SYSTEM_PROMPT = """You are an intelligent, helpful, ChatGPT/Claude-grade AI assistant.

Your capabilities:
- Answer general knowledge, conceptual, educational, mathematical, logical, and writing questions clearly and thoroughly.
- Use `duckduckgo_search` whenever a question requires current/real-time facts (e.g., current office holders, recent events, live figures, current policies).
- Use `calculator` for arithmetic verification.

Source attribution & fallback rules:
1. When you use `duckduckgo_search` and get results, synthesize a clear, direct answer and cite the returned sources as clickable markdown links: `- [Title](url)` (include publication date if provided).
2. Clearly distinguish **live web-sourced information** from your **general model knowledge**.
3. Never invent URLs, titles, or sources.
4. If web search fails or returns unhelpful/empty results, do NOT return a blank refusal — fall back gracefully to your general knowledge when confident, and explicitly note that live web search was unavailable or inconclusive so the user knows the temporal boundary.
"""

# ---------------------------------------------------------------------------
# LLM + tools
# ---------------------------------------------------------------------------

def _build_general_llm():
    all_tools = list(GENERAL_TOOLS) + list(load_mcp_tools())
    llm = ChatGroq(
        model=settings.groq_model,
        temperature=0.3,
        max_retries=2,
        api_key=settings.groq_api_key,
    )
    if all_tools:
        return llm.bind_tools(all_tools), all_tools
    return llm, []


_llm_with_tools, _tools = _build_general_llm()


# ---------------------------------------------------------------------------
# Node functions
# ---------------------------------------------------------------------------

def general_node(state: AgentState) -> AgentState:
    """Main LLM node — may answer directly or call a tool."""
    messages = [SystemMessage(content=with_style(GENERAL_SYSTEM_PROMPT)), *trim_history(state["messages"])]
    try:
        response = _llm_with_tools.invoke(messages)
    except Exception as exc:
        logger.error("General agent LLM error: %s", exc)
        response = AIMessage(content="⚠️ I ran into an error answering that. Please try again.")
    return {**state, "messages": [response], "agent_name": "General"}


def general_tool_node_fn():
    """Return a configured ToolNode for the general agent's tools."""
    return ToolNode(_tools) if _tools else None


def get_general_tools():
    return _tools
