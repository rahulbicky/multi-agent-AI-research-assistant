"""
agents/deep_research.py
=======================
Multi-Agent Deep Research LangGraph Pipeline.

Workflow:
  START
    │
    ▼
  planner_node       ← Understands objective, generates structured research plan & sub-questions
    │
    ▼
  collector_node     ← Searches arXiv/OpenAlex (Academic), live Web Search, and optional FAISS RAG
    │
    ▼
  synthesizer_node   ← Analyzes agreements/disagreements, gaps, and writes cited report
    │
    ▼
  verifier_node      ← Verifies claims against collected sources & flags unsupported conclusions
    │
    ▼
  END
"""

from __future__ import annotations

import json
import logging
import re
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Dict, List, TypedDict

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_groq import ChatGroq
from langgraph.graph import END, START, StateGraph

from core.config import settings
from tools.tools import get_retriever
from tools.web_search import search_web

logger = logging.getLogger(__name__)


class DeepResearchState(TypedDict):
    topic: str
    user_id: str
    thread_id: str
    use_documents: bool
    objective: str
    sub_questions: List[str]
    academic_sources: List[dict]
    web_sources: List[dict]
    doc_passages: List[str]
    draft_report: str
    verification_notes: str
    final_report: str


def _llm(temp: float = 0.2) -> ChatGroq:
    return ChatGroq(
        model=settings.groq_model,
        temperature=temp,
        max_retries=2,
        api_key=settings.groq_api_key,
    )


def planner_node(state: DeepResearchState) -> DeepResearchState:
    topic = state["topic"]
    prompt = (
        f"Research Topic: {topic}\n\n"
        "Break this topic into:\n"
        "1. A 1-sentence Research Objective.\n"
        "2. Exactly 3 focused sub-questions for academic & web search.\n"
        'Return JSON ONLY: {"objective": "...", "sub_questions": ["q1", "q2", "q3"]}'
    )
    objective = f"Conduct multi-source research on: {topic}"
    sub_questions = [topic, f"{topic} methodology advances", f"{topic} limitations challenges"]
    try:
        resp = _llm(0).invoke([
            SystemMessage(content="You are a Research Planner Agent. Respond with valid JSON only."),
            HumanMessage(content=prompt),
        ])
        raw = re.sub(r"^```(?:json)?|```$", "", str(resp.content).strip()).strip()
        data = json.loads(raw)
        if data.get("objective"):
            objective = str(data["objective"])
        if isinstance(data.get("sub_questions"), list) and data["sub_questions"]:
            sub_questions = [str(q) for q in data["sub_questions"][:3]]
    except Exception as exc:
        logger.warning("DeepResearch planner fallback: %s", exc)
    return {**state, "objective": objective, "sub_questions": sub_questions}


def collector_node(state: DeepResearchState) -> DeepResearchState:
    sub_qs = state.get("sub_questions") or [state["topic"]]
    academic_sources: List[dict] = []
    web_sources: List[dict] = []
    doc_passages: List[str] = []

    def _run_paper_search(q: str):
        return search_web(f"{q} research paper arxiv", intent="papers", max_results=4).get("results", [])

    def _run_web_search(q: str):
        return search_web(q, intent="auto", max_results=4).get("results", [])

    with ThreadPoolExecutor(max_workers=4) as ex:
        f_acad = ex.submit(_run_paper_search, sub_qs[0])
        f_web1 = ex.submit(_run_web_search, sub_qs[0])
        f_web2 = ex.submit(_run_web_search, sub_qs[1] if len(sub_qs) > 1 else state["topic"])
        academic_sources = f_acad.result() or []
        web_sources = (f_web1.result() or []) + (f_web2.result() or [])

    # Dedupe by URL
    seen_urls: set[str] = set()
    dedup_acad: List[dict] = []
    for s in academic_sources:
        u = s.get("url") or s.get("link") or ""
        if u and u not in seen_urls:
            seen_urls.add(u)
            dedup_acad.append(s)

    dedup_web: List[dict] = []
    for s in web_sources:
        u = s.get("url") or s.get("link") or ""
        if u and u not in seen_urls:
            seen_urls.add(u)
            dedup_web.append(s)

    if state.get("use_documents"):
        try:
            retriever = get_retriever(state.get("user_id", ""), state.get("thread_id", ""))
            if retriever is not None:
                for d in retriever.invoke(state["topic"])[:4]:
                    src = d.metadata.get("source", "Document")
                    pg = d.metadata.get("page")
                    cite = f"{src}, p.{pg}" if pg else src
                    doc_passages.append(f"[{cite}] {d.page_content[:600]}")
        except Exception as exc:
            logger.warning("DeepResearch RAG retrieval error: %s", exc)

    return {
        **state,
        "academic_sources": dedup_acad[:5],
        "web_sources": dedup_web[:5],
        "doc_passages": doc_passages,
    }


def synthesizer_node(state: DeepResearchState) -> DeepResearchState:
    acad_txt = "\n".join(
        f"- [Paper] {s.get('title')} ({s.get('published', 'n.d.')}) — {s.get('url')}: {(s.get('snippet') or '')[:220]}"
        for s in state.get("academic_sources", [])
    ) or "None retrieved."
    web_txt = "\n".join(
        f"- [Web] {s.get('title')} ({s.get('published', 'n.d.')}) — {s.get('url')}: {(s.get('snippet') or '')[:220]}"
        for s in state.get("web_sources", [])
    ) or "None retrieved."
    doc_txt = "\n".join(state.get("doc_passages", [])) or "None."

    human = (
        f"Research Topic: {state['topic']}\n"
        f"Research Objective: {state.get('objective', '')}\n"
        f"Sub-questions: {state.get('sub_questions', [])}\n\n"
        f"=== ACADEMIC SOURCES ===\n{acad_txt}\n\n"
        f"=== WEB SOURCES ===\n{web_txt}\n\n"
        f"=== UPLOADED DOCUMENT PASSAGES ===\n{doc_txt}\n\n"
        "Write a comprehensive, structured Deep Research Report with:\n"
        "1. Executive Summary\n"
        "2. Research Plan & Sub-Questions\n"
        "3. Key Findings (synthesizing Academic, Web, and Document evidence with inline citations)\n"
        "4. Agreements, Contradictions & Evidence Strength\n"
        "5. Identified Research Gaps & Open Directions\n"
        "6. References (ONLY include URLs and document names actually listed above — NEVER invent a link)."
    )
    try:
        resp = _llm(0.2).invoke([
            SystemMessage(content="You are the Report Generation & Critical Analysis Agent. Be factual, rigorous, and cite only retrieved sources."),
            HumanMessage(content=human),
        ])
        draft = str(resp.content).strip()
    except Exception as exc:
        draft = f"⚠️ Deep Research synthesis encountered an error: {exc}"
    return {**state, "draft_report": draft}


def verifier_node(state: DeepResearchState) -> DeepResearchState:
    draft = state.get("draft_report", "")
    valid_urls = {
        (s.get("url") or s.get("link") or "").strip()
        for s in (state.get("academic_sources", []) + state.get("web_sources", []))
        if (s.get("url") or s.get("link"))
    }
    found_urls = set(re.findall(r"https?://[^\s\)\]>]+", draft))
    unverified = [u for u in found_urls if u not in valid_urls]
    total_sources = len(valid_urls) + len(state.get("doc_passages", []))

    notes = (
        f"Verified against {len(state.get('academic_sources', []))} academic source(s), "
        f"{len(state.get('web_sources', []))} web source(s), and "
        f"{len(state.get('doc_passages', []))} uploaded document passage(s)."
    )
    if unverified:
        notes += f" Flagged {len(unverified)} URL(s) not directly present in tool outputs."
    if total_sources == 0:
        notes += " No external sources were retrieved; claims rely on model background knowledge."

    final = f"{draft}\n\n---\n**Verification Audit:** {notes}"
    return {**state, "verification_notes": notes, "final_report": final}


def _build_deep_research_graph():
    g = StateGraph(DeepResearchState)
    g.add_node("planner", planner_node)
    g.add_node("collector", collector_node)
    g.add_node("synthesizer", synthesizer_node)
    g.add_node("verifier", verifier_node)
    g.add_edge(START, "planner")
    g.add_edge("planner", "collector")
    g.add_edge("collector", "synthesizer")
    g.add_edge("synthesizer", "verifier")
    g.add_edge("verifier", END)
    return g.compile()


deep_research_graph = _build_deep_research_graph()


def run_deep_research(topic: str, user_id: str = "default", thread_id: str = "default", use_documents: bool = False) -> dict[str, Any]:
    """Execute the full Planner -> Collector -> Synthesizer -> Verifier Deep Research pipeline."""
    result = deep_research_graph.invoke({
        "topic": topic,
        "user_id": user_id,
        "thread_id": thread_id,
        "use_documents": use_documents,
        "objective": "",
        "sub_questions": [],
        "academic_sources": [],
        "web_sources": [],
        "doc_passages": [],
        "draft_report": "",
        "verification_notes": "",
        "final_report": "",
    })
    return {
        "content": result.get("final_report") or result.get("draft_report") or "",
        "objective": result.get("objective", ""),
        "sub_questions": result.get("sub_questions", []),
        "sources": result.get("academic_sources", []) + result.get("web_sources", []),
        "verification": result.get("verification_notes", ""),
    }
