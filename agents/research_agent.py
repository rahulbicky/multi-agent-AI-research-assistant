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

from langchain_core.messages import AIMessage, SystemMessage, ToolMessage
from langchain_groq import ChatGroq
from langgraph.prebuilt import ToolNode

from core.config import settings
from core.context import trim_history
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

_research_llm = ChatGroq(
    model=settings.groq_model,
    temperature=0.2,
    max_retries=2,
    api_key=settings.groq_api_key,
).bind_tools(RESEARCH_TOOLS)

_synthesis_llm = ChatGroq(
    model=settings.groq_model,
    temperature=0.2,
    max_retries=2,
    api_key=settings.groq_api_key,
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


def research_synthesis_node(state: AgentState) -> AgentState:
    """
    Synthesis node — runs after tool results are in the conversation.
    Produces a final, clean answer without calling additional tools.
    """
    messages = [SystemMessage(content=with_style(SYNTHESIS_SYSTEM_PROMPT)), *trim_history(state["messages"])]
    try:
        response = _synthesis_llm.invoke(messages)
    except Exception as exc:
        logger.error("Research synthesis LLM error: %s", exc)
        response = AIMessage(
            content="⚠️ I found some search results but ran into an error summarising them. Please try again."
        )
    return {**state, "messages": [response], "agent_name": "Research"}


def get_research_tools():
    return RESEARCH_TOOLS
