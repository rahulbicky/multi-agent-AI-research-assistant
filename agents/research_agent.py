"""
agents/research_agent.py
=========================
Research Agent.

Specialises in web research, news, stock prices, financial data, and
fact-checked synthesis. Uses DuckDuckGo (free), Alpha Vantage (optional),
and calculator.

After tool results are collected, a synthesis pass produces a clean,
well-structured answer — reducing hallucination and unsupported claims.
"""

from __future__ import annotations

import logging

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
from langgraph.prebuilt import ToolNode

from core.context import trim_history
from core.llm import FallbackChatModel
from core.state import AgentState
from core.style import with_style
from tools.tools import RESEARCH_TOOLS

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# System prompts
# ---------------------------------------------------------------------------

RESEARCH_SYSTEM_PROMPT = """You are a research assistant with web search access.

You MUST use the duckduckgo_search tool for ANY question about:
- Current office holders (Prime Minister, Chief Minister, President, Mayor, CEO, etc.)
- Political leadership, government appointments, election results
- Latest news, recent events
- Current prices (stocks, fuel, commodities)
- Recent sports results
- Any fact that may have changed since your training

DO NOT answer these from memory — your training data may be outdated.
ALWAYS call duckduckgo_search FIRST, then answer from the search results.

For calculations, use the calculator tool.
For stock prices, use get_stock_price tool.

After you receive tool results, use them to write a clear, accurate answer.
If the search results do not contain the answer, say so honestly.
"""

SYNTHESIS_SYSTEM_PROMPT = """You are a research analyst producing a clear, well-structured final answer.

Tool results are already in the conversation. Each `duckduckgo_search` result includes a title, link, snippet, optional fetched page content, and optional `published` date.

Guidelines:
- Write a direct, accurate, well-structured answer to the user's question using markdown headings and bullet points where helpful.
- Prioritize facts from the returned search results and cite them with clickable markdown links (`[Title](url)`), noting publication dates when available.
- Clearly distinguish **sourced web findings** from **background model knowledge**.
- End with a "**Sources:**" section listing 2–5 relevant results that were ACTUALLY returned by the search tool (with publication dates if present). NEVER invent or guess a URL.
- Do NOT call any more tools.
- Intelligent fallback: If tool results are empty, sparse, or unhelpful, do NOT simply say "I couldn't find reliable information" when you have solid background knowledge — instead, state transparently that live web search returned limited/no results, provide the best-known factual context from your knowledge, and clearly note any uncertainty about recent changes.
"""

# ---------------------------------------------------------------------------
# LLM instances
# ---------------------------------------------------------------------------

_research_llm = FallbackChatModel(
    temperature=0.2,
    tools=RESEARCH_TOOLS,
    max_retries=1,
)

_synthesis_llm = FallbackChatModel(
    temperature=0.2,
    max_retries=1,
)

# ---------------------------------------------------------------------------
# Tool node
# ---------------------------------------------------------------------------

research_tool_node = ToolNode(RESEARCH_TOOLS)


# ---------------------------------------------------------------------------
# Node functions
# ---------------------------------------------------------------------------

def research_node(state: AgentState) -> AgentState:
    """Main research node — decides whether to call tools or synthesise."""
    messages = [SystemMessage(content=with_style(RESEARCH_SYSTEM_PROMPT)), *trim_history(state["messages"])]
    try:
        response = _research_llm.invoke(messages)
    except Exception as exc:
        logger.error("Research agent LLM error: %s", exc)
        response = AIMessage(
            content="⚠️ I ran into an error while starting research on that. Please try again."
        )
    return {**state, "messages": [response], "agent_name": "Research"}


def _to_synthesis_messages(messages) -> list:
    """
    Convert conversation history into plain-text messages for `_synthesis_llm`.

    Groq's tool-less synthesis call can fail with HTTP 400 `tool_use_failed`
    ("Tool choice is none, but model called a tool") when raw `AIMessage(tool_calls=...)`
    and `ToolMessage` objects remain in the prompt. Converting them locally preserves
    all retrieved evidence while leaving `state["messages"]` untouched.
    """
    converted = []
    for m in messages:
        if isinstance(m, ToolMessage):
            name = getattr(m, "name", None) or "tool"
            converted.append(HumanMessage(content=f"[Search / Tool Result from {name}]\n{m.content}"))
        elif isinstance(m, AIMessage) and getattr(m, "tool_calls", None):
            text = (m.content or "").strip()
            if text:
                converted.append(AIMessage(content=text))
        else:
            converted.append(m)
    return converted


def research_synthesis_node(state: AgentState) -> AgentState:
    """
    Synthesis node — runs after tool results are in the conversation.
    Produces a final, clean answer without calling additional tools.
    """
    trimmed = trim_history(state["messages"])
    messages = [SystemMessage(content=with_style(SYNTHESIS_SYSTEM_PROMPT)), *_to_synthesis_messages(trimmed)]
    try:
        response = _synthesis_llm.invoke(messages)
    except Exception as exc:
        if "tool_use_failed" in str(exc):
            logger.warning("Retrying research synthesis after Groq tool_use_failed: %s", exc)
            retry_msgs = [
                *messages,
                HumanMessage(
                    content="Do NOT call any tools or output tool JSON. Write the final markdown answer directly using the search results above."
                ),
            ]
            try:
                response = _synthesis_llm.invoke(retry_msgs)
                return {**state, "messages": [response], "agent_name": "Research"}
            except Exception as retry_exc:
                exc = retry_exc
        logger.error("Research synthesis LLM error: %s", exc)
        response = AIMessage(
            content="⚠️ I found some search results but ran into an error summarising them. Please try again."
        )
    return {**state, "messages": [response], "agent_name": "Research"}


def get_research_tools():
    return RESEARCH_TOOLS
