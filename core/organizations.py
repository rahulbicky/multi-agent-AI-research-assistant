"""
core/organizations.py
=====================
AI Organization Intelligence Tracker.

Monitors leading Space/Scientific Agencies, AI Companies/Labs, and Academic
Research Institutions using OpenAlex publications + official/news RSS feeds.
Persists normalized, deduplicated results in SQLite via `core.research_store`
with a 6-hour TTL and non-blocking background refresh.
"""

from __future__ import annotations

import logging
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from typing import Any, Dict, List

import requests

from core.discovery import (
    _HTTP_HEADERS,
    _clean_text,
    _fetch_rss_feed,
    _normalize_title_key,
    _parse_date_str,
    _read_disk_cache,
    _reconstruct_openalex_abstract,
    _write_disk_cache,
)
from core.research_store import load_discovery_feed, save_discovery_feed

logger = logging.getLogger(__name__)

_ORG_EXECUTOR = ThreadPoolExecutor(max_workers=2, thread_name_prefix="org-feed")
_ORG_LOCK = threading.Lock()
_ORG_REFRESHING = False


def _trigger_bg_org_refresh() -> bool:
    """Start a background organization feed refresh if one is not already running."""
    global _ORG_REFRESHING
    with _ORG_LOCK:
        if _ORG_REFRESHING:
            return False
        _ORG_REFRESHING = True

    def _run() -> None:
        global _ORG_REFRESHING
        try:
            collect_organizations_feed()
        except Exception as exc:  # noqa: BLE001
            logger.warning("Background organization refresh failed: %s", exc)
        finally:
            with _ORG_LOCK:
                _ORG_REFRESHING = False

    _ORG_EXECUTOR.submit(_run)
    return True

ORGANIZATIONS: List[dict] = [
    # Space & Scientific
    {"id": "nasa", "name": "NASA", "group": "Space & Scientific", "query": "NASA artificial intelligence", "oa_query": "NASA machine learning AI", "url": "https://www.nasa.gov/artificial-intelligence/"},
    {"id": "isro", "name": "ISRO", "group": "Space & Scientific", "query": "ISRO artificial intelligence", "oa_query": "ISRO Indian Space Research Organisation AI", "url": "https://www.isro.gov.in/"},
    {"id": "esa", "name": "ESA", "group": "Space & Scientific", "query": "European Space Agency ESA AI", "oa_query": "European Space Agency artificial intelligence", "url": "https://www.esa.int/"},
    # AI Companies & Research Labs
    {"id": "openai", "name": "OpenAI", "group": "AI Companies & Labs", "query": "OpenAI", "oa_query": "OpenAI language model", "rss": "https://openai.com/news/rss.xml", "url": "https://openai.com/research/"},
    {"id": "deepmind", "name": "Google DeepMind", "group": "AI Companies & Labs", "query": "Google DeepMind", "oa_query": "DeepMind artificial intelligence", "rss": "https://deepmind.google/blog/rss.xml", "url": "https://deepmind.google/"},
    {"id": "anthropic", "name": "Anthropic", "group": "AI Companies & Labs", "query": "Anthropic Claude AI", "oa_query": "Anthropic AI safety alignment", "url": "https://www.anthropic.com/research"},
    {"id": "nvidia", "name": "NVIDIA", "group": "AI Companies & Labs", "query": "NVIDIA AI research", "oa_query": "NVIDIA AI GPU deep learning", "rss": "https://blogs.nvidia.com/feed/", "url": "https://www.nvidia.com/en-us/research/"},
    {"id": "microsoft_research", "name": "Microsoft Research", "group": "AI Companies & Labs", "query": "Microsoft Research AI", "oa_query": "Microsoft Research artificial intelligence", "rss": "https://www.microsoft.com/en-us/research/feed/", "url": "https://www.microsoft.com/en-us/research/"},
    {"id": "meta_ai", "name": "Meta AI", "group": "AI Companies & Labs", "query": "Meta AI Llama research", "oa_query": "Meta AI FAIR machine learning", "url": "https://ai.meta.com/research/"},
    # Academic Research
    {"id": "mit", "name": "MIT", "group": "Academic Research", "query": "MIT CSAIL AI research", "oa_query": "MIT CSAIL artificial intelligence", "rss": "https://news.mit.edu/topic/mitartificial-intelligence2-rss.xml", "url": "https://www.csail.mit.edu/"},
    {"id": "stanford", "name": "Stanford University", "group": "Academic Research", "query": "Stanford HAI AI research", "oa_query": "Stanford University artificial intelligence", "url": "https://hai.stanford.edu/"},
    {"id": "cmu", "name": "Carnegie Mellon University", "group": "Academic Research", "query": "Carnegie Mellon AI research", "oa_query": "Carnegie Mellon University machine learning", "url": "https://www.cs.cmu.edu/"},
    {"id": "oxford", "name": "University of Oxford", "group": "Academic Research", "query": "University of Oxford AI research", "oa_query": "University of Oxford artificial intelligence", "url": "https://www.ox.ac.uk/"},
    {"id": "iisc", "name": "IISc", "group": "Academic Research", "query": "IISc Bangalore AI research", "oa_query": "Indian Institute of Science artificial intelligence", "url": "https://iisc.ac.in/"},
    {"id": "iit", "name": "IIT Research Labs", "group": "Academic Research", "query": "IIT AI research India", "oa_query": "Indian Institute of Technology artificial intelligence", "url": "https://www.iitm.ac.in/"},
]

ORG_MAP: Dict[str, dict] = {o["id"]: o for o in ORGANIZATIONS}
ORG_FEED_NAME = "organizations"
ORG_TTL_HOURS = 6.0


def _fetch_org_openalex(oa_query: str, org_name: str, limit: int = 4) -> List[dict]:
    try:
        resp = requests.get(
            "https://api.openalex.org/works",
            params={
                "search": oa_query,
                # Scope to Computer Science (C41008148) or AI (C154945302) so acronyms like ESA/OpenAI never pull unrelated fields
                "filter": "type:article|preprint,concepts.id:C41008148|C154945302",
                "sort": "publication_date:desc",
                "per-page": limit,
            },
            headers=_HTTP_HEADERS,
            timeout=8,
        )
        resp.raise_for_status()
        out: List[dict] = []
        for w in resp.json().get("results", []):
            title = _clean_text(w.get("title") or "", max_len=160)
            url = (w.get("primary_location") or {}).get("landing_page_url") or w.get("id") or ""
            if not title or not url:
                continue
            pub_date, pub_ts = _parse_date_str(w.get("publication_date") or "")
            abstract = _reconstruct_openalex_abstract(w.get("abstract_inverted_index"))
            out.append({
                "title": title,
                "item_type": "publication",
                "organization": org_name,
                "published_date": pub_date,
                "published_ts": pub_ts,
                "summary": _clean_text(abstract, 220) or f"Research publication from {org_name} via OpenAlex.",
                "url": url,
                "source": "OpenAlex",
                "is_official": True,
            })
        return out
    except Exception as exc:
        logger.debug("OpenAlex org fetch failed for %s: %s", org_name, exc)
        return []


def _fetch_org_news(org: dict, limit: int = 4) -> List[dict]:
    items: List[dict] = []
    if org.get("rss"):
        try:
            for row in _fetch_rss_feed(org["rss"], org["name"], limit=limit):
                items.append({
                    "title": row["headline"],
                    "item_type": "announcement",
                    "organization": org["name"],
                    "published_date": row.get("published_date", ""),
                    "published_ts": row.get("published_ts", 0.0),
                    "summary": row.get("summary", ""),
                    "url": row["url"],
                    "source": org["name"],
                    "is_official": True,
                })
        except Exception as exc:
            logger.debug("RSS failed for %s: %s", org["name"], exc)

    if len(items) < 2:
        try:
            from urllib.parse import quote_plus
            g_url = f"https://news.google.com/rss/search?q={quote_plus(org['query'])}&hl=en-US&gl=US&ceid=US:en"
            for row in _fetch_rss_feed(g_url, org["name"], limit=limit):
                items.append({
                    "title": row["headline"],
                    "item_type": "news",
                    "organization": org["name"],
                    "published_date": row.get("published_date", ""),
                    "published_ts": row.get("published_ts", 0.0),
                    "summary": row.get("summary", ""),
                    "url": row["url"],
                    "source": row.get("publisher") or "Google News",
                    "is_official": bool(row.get("is_official")),
                })
        except Exception as exc:
            logger.debug("Google News failed for %s: %s", org["name"], exc)
    return items


def _collect_single_org(org: dict) -> dict:
    raw_items = _fetch_org_openalex(org["oa_query"], org["name"], limit=4) + _fetch_org_news(org, limit=4)
    seen: set[str] = set()
    deduped: List[dict] = []
    for it in raw_items:
        key = _normalize_title_key(it.get("title", ""))
        if not key or key in seen:
            continue
        seen.add(key)
        deduped.append(it)
    deduped.sort(key=lambda x: x.get("published_ts", 0.0), reverse=True)
    return {
        **{k: v for k, v in org.items() if k not in ("query", "oa_query", "rss")},
        "items": deduped[:8],
        "count": len(deduped[:8]),
    }


def collect_organizations_feed() -> dict:
    """Fetch all tracked organizations in parallel and persist to SQLite."""
    results: List[dict] = []
    errors: List[str] = []
    with ThreadPoolExecutor(max_workers=6) as ex:
        futs = {ex.submit(_collect_single_org, org): org["id"] for org in ORGANIZATIONS}
        for fut in as_completed(futs):
            oid = futs[fut]
            try:
                results.append(fut.result())
            except Exception as exc:
                errors.append(f"{oid}: {exc}")

    # Preserve canonical order & add title/name for SQLite discovery_items storage
    by_id = {r["id"]: r for r in results}
    ordered = [{**by_id[o["id"]], "title": by_id[o["id"]]["name"]} for o in ORGANIZATIONS if o["id"] in by_id]

    now_dt = datetime.now(timezone.utc)
    now_iso = now_dt.isoformat()
    now_epoch = time.time()
    payload = {
        "feed_name": ORG_FEED_NAME,
        "last_updated_iso": now_iso,
        "last_updated_epoch": now_epoch,
        "refresh_interval_hours": ORG_TTL_HOURS,
        "sources_used": ["OpenAlex", "Official Blogs/RSS", "Google News"],
        "errors": errors,
        "items": ordered,
    }
    try:
        _write_disk_cache(ORG_FEED_NAME, payload)
        save_discovery_feed(
            feed_type=ORG_FEED_NAME,
            items=ordered,
            last_updated_iso=now_iso,
            last_updated_epoch=now_epoch,
            refresh_interval_hours=ORG_TTL_HOURS,
            sources_used=payload["sources_used"],
            last_error="; ".join(errors[:3]),
        )
    except Exception as exc:
        logger.warning("Could not persist organizations feed: %s", exc)
    return payload


def get_organizations_feed(force_refresh: bool = False, blocking: bool = False) -> dict:
    """Return cached organization intelligence; refresh in background or blocking if requested."""
    stored = None
    try:
        stored = load_discovery_feed(ORG_FEED_NAME) or _read_disk_cache(ORG_FEED_NAME)
    except Exception:
        stored = _read_disk_cache(ORG_FEED_NAME)

    expired = True
    if stored and stored.get("last_updated_epoch"):
        expired = (time.time() - float(stored["last_updated_epoch"])) > (ORG_TTL_HOURS * 3600)

    if not force_refresh and stored and not expired:
        return {**stored, "from_cache": True}

    if blocking or (not stored and force_refresh):
        return collect_organizations_feed()

    if stored:
        # Return stale cache immediately while refreshing in background
        _trigger_bg_org_refresh()
        return {**stored, "from_cache": True, "stale": True}

    # First-time empty fallback: return registry skeleton immediately + kick off background fill
    _trigger_bg_org_refresh()
    return {
        "feed_name": ORG_FEED_NAME,
        "last_updated_iso": "",
        "last_updated_epoch": 0,
        "refresh_interval_hours": ORG_TTL_HOURS,
        "sources_used": [],
        "errors": [],
        "items": [{**{k: v for k, v in o.items() if k not in ("query", "oa_query", "rss")}, "items": [], "count": 0} for o in ORGANIZATIONS],
        "refreshing": True,
    }


def get_organization_detail(org_id: str) -> dict | None:
    if org_id not in ORG_MAP:
        return None
    feed = get_organizations_feed(force_refresh=False, blocking=False)
    for item in feed.get("items", []):
        if item.get("id") == org_id:
            return item
    return _collect_single_org(ORG_MAP[org_id])
