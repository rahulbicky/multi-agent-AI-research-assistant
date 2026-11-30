"""Discovery router — AI Intelligence Hub feeds (papers, news, models, GitHub)."""

from __future__ import annotations

import json
import re

from fastapi import APIRouter, Query
from starlette.concurrency import run_in_threadpool

from backend.schemas import DigestRequest
from core import discovery
from core.config import settings

router = APIRouter(prefix="/api/discovery", tags=["discovery"])

_ANALYZE_SYSTEM = (
    "You are a meticulous research analyst. Extract structured intelligence from a research paper "
    "using ONLY the provided metadata and abstract. Never fabricate. If a field is unknown, use an empty "
    "string. Respond with a single JSON object and nothing else."
)


def _extract_json(text: str) -> dict:
    text = text.strip()
    text = re.sub(r"^```(?:json)?", "", text).strip()
    text = re.sub(r"```$", "", text).strip()
    try:
        return json.loads(text)
    except Exception:  # noqa: BLE001
        match = re.search(r"\{.*\}", text, re.DOTALL)
        if match:
            try:
                return json.loads(match.group(0))
            except Exception:  # noqa: BLE001
                pass
    return {}


def _analyze_paper_sync(paper: dict) -> dict:
    if not settings.groq_api_key:
        return {"error": "GROQ_API_KEY is not configured."}
    try:
        from langchain_core.messages import HumanMessage, SystemMessage
        from langchain_groq import ChatGroq

        llm = ChatGroq(model=settings.groq_model, temperature=0, groq_api_key=settings.groq_api_key)
        human = (
            f"Title: {paper.get('title', '')}\n"
            f"Authors: {paper.get('authors', '')}\n"
            f"Category: {paper.get('category', '')}\n"
            f"URL: {paper.get('url', '')}\n"
            f"Abstract: {paper.get('summary', '')}\n\n"
            "Return JSON with keys: problem, methodology, datasets (array), results, limitations (array), "
            "related_areas (array), one_line_summary."
        )
        resp = llm.invoke([SystemMessage(content=_ANALYZE_SYSTEM), HumanMessage(content=human)])
        return _extract_json(str(resp.content))
    except Exception as exc:  # noqa: BLE001
        return {"error": f"Analysis failed: {exc}"}


@router.get("/categories")
async def categories():
    return {"research_categories": discovery.RESEARCH_CATEGORIES}


@router.get("/papers")
async def papers(
    force: bool = Query(default=False),
    category: str = Query(default=""),
    q: str = Query(default=""),
    sort: str = Query(default="latest"),
    limit: int = Query(default=0, ge=0, le=100),
):
    data = await run_in_threadpool(discovery.get_research_papers, force, False)
    items = list(data.get("items", []))
    if category and category.lower() != "all":
        items = [p for p in items if (p.get("category") or "").lower() == category.lower()]
    if q.strip():
        ql = q.strip().lower()
        items = [
            p for p in items
            if ql in f"{p.get('title','')} {p.get('summary','')} {p.get('authors','')} {p.get('category','')}".lower()
        ]
    if sort == "latest":
        items.sort(key=lambda x: x.get("published_ts", 0.0), reverse=True)
    if limit > 0:
        items = items[:limit]
    return {**data, "items": items}


@router.get("/news")
async def news(
    force: bool = Query(default=False),
    category: str = Query(default=""),
    q: str = Query(default=""),
    official_only: bool = Query(default=False),
):
    data = await run_in_threadpool(discovery.get_global_ai_news, force, False)
    items = list(data.get("items", []))
    if category and category.lower() != "all":
        items = [n for n in items if (n.get("category") or "").lower() == category.lower()]
    if official_only:
        items = [n for n in items if n.get("is_official")]
    if q.strip():
        ql = q.strip().lower()
        items = [
            n for n in items
            if ql in f"{n.get('headline','')} {n.get('summary','')} {n.get('publisher','')} {n.get('organization','')}".lower()
        ]
    return {**data, "items": items}


@router.get("/models")
async def models(force: bool = Query(default=False)):
    return await run_in_threadpool(discovery.get_new_ai_models, force, False)


@router.get("/github")
async def github(force: bool = Query(default=False)):
    return await run_in_threadpool(discovery.get_trending_github_ai, force, False)


@router.get("/all")
async def all_feeds():
    return await run_in_threadpool(discovery.load_all_discovery_feeds, False)


@router.post("/refresh")
async def refresh(feed: str = Query(...)):
    fetchers = {
        "papers": discovery.get_research_papers,
        "news": discovery.get_global_ai_news,
        "models": discovery.get_new_ai_models,
        "github": discovery.get_trending_github_ai,
    }
    fetcher = fetchers.get(feed)
    if not fetcher:
        return {"ok": False, "error": f"Unknown feed '{feed}'"}
    data = await run_in_threadpool(fetcher, True, True)
    return {"ok": True, "feed": data}


@router.post("/summarize")
async def summarize(paper: dict):
    summary = await run_in_threadpool(discovery.summarize_paper_with_groq, paper)
    return {"summary": summary}


@router.post("/analyze")
async def analyze(paper: dict):
    return await run_in_threadpool(_analyze_paper_sync, paper)


@router.post("/digest")
async def digest(req: DigestRequest):
    text = await run_in_threadpool(discovery.generate_daily_ai_digest, req.papers, req.news, req.india)
    return {"digest": text}


@router.get("/search")
async def search(q: str = Query(default=""), limit: int = 24):
    from core import research_store

    items = await run_in_threadpool(research_store.search_discovery_items, q, limit)
    return {"items": items}