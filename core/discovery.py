"""
core/discovery.py
=================
Automated Research Discovery, Global AI News, Models/GitHub Trends & India AI Engine.

Responsibilities:
- Fetch latest AI research papers (arXiv API, OpenAlex API, optional Semantic Scholar API)
- Fetch recent Global AI news (TechCrunch AI, MIT Tech Review, OpenAI, Google AI Blog, HuggingFace, Google News)
- Fetch live trending AI models (Hugging Face Hub API) & open-source AI repos (GitHub Search API)
- Provide source-verified India AI Discovery registry (IndiaAI, PIB, MeitY, C-DAC, IITs/IISc, BHASHINI)
- Fetch live official India AI Updates (IndiaAI Portal, PIB, MeitY, AIR / DD News)
- Persist feeds cleanly in SQLite (`core.research_store`) + JSON mirror (`data/feeds_cache`)
- Never block Streamlit startup on external HTTP requests; support non-blocking background updates
- Provide on-demand Groq summarization cached in SQLite (never fabricates papers, news, or stats)
"""

from __future__ import annotations

import html
import json
import logging
import re
import threading
import time
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

import requests
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_groq import ChatGroq

from core.config import settings
from core.research_store import (
    load_discovery_feed,
    save_discovery_feed,
    update_item_groq_summary,
)

logger = logging.getLogger(__name__)

_HTTP_HEADERS = {
    "User-Agent": "MultiAgentAIResearchAssistant/1.0 (https://github.com/rahulbicky/multi-agent-AI-research-assistant)"
}
_REQUEST_TIMEOUT = 8

_CACHE_LOCK = threading.Lock()
_MEM_CACHE: Dict[str, dict] = {}
_BG_IN_FLIGHT: set[str] = set()
_BG_EXECUTOR = ThreadPoolExecutor(max_workers=4, thread_name_prefix="feed_worker")

RESEARCH_CATEGORIES = [
    "All",
    "Agentic AI",
    "Large Language Models",
    "RAG and GraphRAG",
    "Computer Vision",
    "NLP",
    "Robotics",
    "Reinforcement Learning",
    "Multimodal AI",
    "AI Safety and Alignment",
    "Machine Learning",
]

INDIA_DISCOVERY_FILTERS = [
    "All",
    "Government AI Policies",
    "IndiaAI Mission",
    "Government Schemes",
    "AI Research Initiatives",
    "India's AI Achievements",
    "AI Education & Skills",
    "Indian AI Startups",
    "Future AI Roadmap",
]


# ---------------------------------------------------------------------------
# Text, Date, and Deduplication Helpers
# ---------------------------------------------------------------------------

def _clean_text(raw: str, max_len: int = 240) -> str:
    """Strip HTML tags, normalize whitespace, and clip cleanly on word boundary."""
    if not raw:
        return ""
    unescaped = html.unescape(raw)
    no_tags = re.sub(r"<[^>]+>", " ", unescaped)
    normalized = re.sub(r"\s+", " ", no_tags).strip()
    if len(normalized) <= max_len:
        return normalized
    clipped = normalized[:max_len].rsplit(" ", 1)[0].rstrip(" ,.;:")
    return f"{clipped}…"


def _normalize_title_key(title: str) -> str:
    """Canonical key for deduplicating near-identical titles across sources."""
    return re.sub(r"[^a-z0-9]", "", (title or "").lower())


def _parse_date_str(raw: str) -> tuple[str, float]:
    """Parse ISO-8601 or RFC-2822 publication date into ('YYYY-MM-DD', timestamp)."""
    if not raw:
        return ("", 0.0)
    raw = raw.strip()
    try:
        iso_clean = raw.replace("Z", "+00:00")
        dt = datetime.fromisoformat(iso_clean)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return (dt.strftime("%Y-%m-%d"), dt.timestamp())
    except ValueError:
        pass
    m = re.match(r"^(\d{4}-\d{2}-\d{2})", raw)
    if m:
        try:
            dt = datetime.strptime(m.group(1), "%Y-%m-%d").replace(tzinfo=timezone.utc)
            return (m.group(1), dt.timestamp())
        except ValueError:
            pass
    try:
        dt = parsedate_to_datetime(raw)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return (dt.strftime("%Y-%m-%d"), dt.timestamp())
    except Exception:
        return ("", 0.0)


def format_last_updated(iso_ts: str) -> str:
    """Format stored ISO timestamp for concise UI display."""
    if not iso_ts:
        return "Not fetched yet"
    try:
        dt = datetime.fromisoformat(iso_ts)
        return dt.astimezone().strftime("%d %b %Y, %I:%M %p")
    except Exception:
        return str(iso_ts)[:19]


def _classify_paper_category(title: str, abstract: str, raw_tags: list[str] | None = None) -> str:
    """Classify a paper into one of the supported AI research categories."""
    blob = f"{title} {abstract} {' '.join(raw_tags or [])}".lower()
    if any(k in blob for k in ("safety", "alignment", "red-teaming", "red teaming", "jailbreak", "guardrail", "interpretability", "hallucination")):
        return "AI Safety and Alignment"
    if any(k in blob for k in ("graphrag", "graph rag", "retrieval-augmented", "retrieval augmented", "rag ", "vector retrieval")):
        return "RAG and GraphRAG"
    if any(k in blob for k in ("reinforcement learning", "rlhf", "policy gradient", "q-learning", "actor-critic", "reward model", "mdp")):
        return "Reinforcement Learning"
    if any(k in blob for k in ("robot", "manipulation", "embodied", "locomotion", "autonomous driving", "navigation", "cs.ro")):
        return "Robotics"
    if any(k in blob for k in ("agentic", "multi-agent", "ai agent", "llm agent", "tool-use", "tool use", "autonomous workflow", "orchestration", "cs.ma")):
        return "Agentic AI"
    if any(k in blob for k in ("multimodal", "vision-language", "vlm", "audio-visual", "video generation", "text-to-video", "text-to-image")):
        return "Multimodal AI"
    if any(k in blob for k in ("computer vision", "object detection", "segmentation", "3d reconstruction", "image synthesis", "cs.cv")):
        return "Computer Vision"
    if any(k in blob for k in ("natural language", "nlp", "translation", "tokeniz", "summariz", "named entity", "cs.cl")):
        return "NLP"
    if any(k in blob for k in ("large language model", "llm", "transformer", "gpt", "fine-tuning", "instruction tuning")):
        return "Large Language Models"
    return "Machine Learning"


# ---------------------------------------------------------------------------
# SQLite + Disk + Memory TTL Cache (Non-Blocking Aware)
# ---------------------------------------------------------------------------

def _cache_file_path(feed_name: str) -> Path:
    cache_dir = Path(settings.feed_cache_dir)
    cache_dir.mkdir(parents=True, exist_ok=True)
    safe_name = re.sub(r"[^a-zA-Z0-9_\-]", "_", feed_name)
    return cache_dir / f"{safe_name}.json"


def _read_disk_cache(feed_name: str) -> Optional[dict]:
    path = _cache_file_path(feed_name)
    if not path.exists():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data, dict) and isinstance(data.get("items"), list):
            return data
    except Exception as exc:
        logger.warning("Failed reading cache for '%s': %s", feed_name, exc)
    return None


def _write_disk_cache(feed_name: str, payload: dict) -> None:
    path = _cache_file_path(feed_name)
    try:
        tmp_path = path.with_suffix(".tmp")
        tmp_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
        tmp_path.replace(path)
    except Exception as exc:
        logger.warning("Failed writing cache for '%s': %s", feed_name, exc)


def _is_expired(payload: Optional[dict], ttl_hours: float) -> bool:
    if not payload or not payload.get("items"):
        return True
    updated_epoch = float(payload.get("last_updated_epoch") or 0.0)
    if updated_epoch <= 0:
        return True
    return (time.time() - updated_epoch) >= (max(0.05, float(ttl_hours)) * 3600.0)


def _load_stored_payload(feed_name: str, ttl_hours: float) -> Optional[dict]:
    """Read fastest available cached payload across memory -> SQLite -> disk JSON."""
    with _CACHE_LOCK:
        cached = _MEM_CACHE.get(feed_name)
    if cached and cached.get("items"):
        return cached

    db_payload = load_discovery_feed(feed_name)
    if db_payload and db_payload.get("items"):
        with _CACHE_LOCK:
            _MEM_CACHE[feed_name] = db_payload
        return db_payload

    disk_payload = _read_disk_cache(feed_name)
    if disk_payload and disk_payload.get("items"):
        # Seed SQLite once from existing disk JSON so DB stays in sync
        try:
            save_discovery_feed(
                feed_type=feed_name,
                items=disk_payload["items"],
                last_updated_iso=disk_payload.get("last_updated_iso", ""),
                last_updated_epoch=float(disk_payload.get("last_updated_epoch") or 0.0),
                refresh_interval_hours=ttl_hours,
                sources_used=disk_payload.get("sources_used") or [],
                last_error="",
            )
            hydrated = load_discovery_feed(feed_name) or disk_payload
        except Exception as exc:
            logger.debug("Could not seed SQLite cache for '%s': %s", feed_name, exc)
            hydrated = disk_payload
        with _CACHE_LOCK:
            _MEM_CACHE[feed_name] = hydrated
        return hydrated
    return None


def _run_fetch_and_persist(feed_name: str, ttl_hours: float, fetcher: Callable[[], dict], cached: Optional[dict] = None) -> dict:
    try:
        fresh = fetcher()
        items = fresh.get("items") or []
        errors = fresh.get("errors") or []
        sources_used = fresh.get("sources_used") or []

        if items:
            now_dt = datetime.now(timezone.utc)
            now_iso = now_dt.isoformat()
            now_epoch = now_dt.timestamp()
            save_discovery_feed(
                feed_type=feed_name,
                items=items,
                last_updated_iso=now_iso,
                last_updated_epoch=now_epoch,
                refresh_interval_hours=ttl_hours,
                sources_used=sources_used,
                last_error="; ".join(errors[:2]) if errors else "",
            )
            hydrated = load_discovery_feed(feed_name)
            payload = hydrated or {
                "feed_name": feed_name,
                "last_updated_iso": now_iso,
                "last_updated_epoch": now_epoch,
                "refresh_interval_hours": ttl_hours,
                "sources_used": sources_used,
                "errors": errors,
                "items": items,
            }
            with _CACHE_LOCK:
                _MEM_CACHE[feed_name] = payload
                _write_disk_cache(feed_name, payload)
            return {**payload, "from_cache": False, "stale": False, "refreshing": False}

        if cached and cached.get("items"):
            return {
                **cached,
                "from_cache": True,
                "stale": True,
                "refreshing": False,
                "errors": errors or ["Live source returned no items; showing cached data."],
            }
        return {
            "feed_name": feed_name,
            "last_updated_iso": "",
            "last_updated_epoch": 0.0,
            "refresh_interval_hours": ttl_hours,
            "sources_used": sources_used,
            "errors": errors or ["No items returned from sources."],
            "items": [],
            "from_cache": False,
            "stale": False,
            "refreshing": False,
        }
    except Exception as exc:
        logger.warning("Feed '%s' refresh failed: %s", feed_name, exc)
        if cached and cached.get("items"):
            return {
                **cached,
                "from_cache": True,
                "stale": True,
                "refreshing": False,
                "errors": [str(exc)],
            }
        return {
            "feed_name": feed_name,
            "last_updated_iso": "",
            "last_updated_epoch": 0.0,
            "refresh_interval_hours": ttl_hours,
            "sources_used": [],
            "errors": [str(exc)],
            "items": [],
            "from_cache": False,
            "stale": False,
            "refreshing": False,
        }
    finally:
        with _CACHE_LOCK:
            _BG_IN_FLIGHT.discard(feed_name)


def trigger_background_refresh(feed_name: str, ttl_hours: float, fetcher: Callable[[], dict]) -> bool:
    """Schedule non-blocking background collection if not already running for `feed_name`."""
    with _CACHE_LOCK:
        if feed_name in _BG_IN_FLIGHT:
            return False
        _BG_IN_FLIGHT.add(feed_name)
        cached = _MEM_CACHE.get(feed_name)
    _BG_EXECUTOR.submit(_run_fetch_and_persist, feed_name, ttl_hours, fetcher, cached)
    return True


def is_feed_refreshing(feed_name: str) -> bool:
    with _CACHE_LOCK:
        return feed_name in _BG_IN_FLIGHT


def get_cached_feed(
    feed_name: str,
    ttl_hours: float,
    fetcher: Callable[[], dict],
    force_refresh: bool = False,
    blocking: bool = True,
) -> dict:
    """
    Retrieve feed data with SQLite + disk + memory caching and TTL refresh.

    When `blocking=False` and cache is expired or missing, returns cached/empty data
    immediately and runs collection asynchronously in the background without blocking startup.
    """
    cached = _load_stored_payload(feed_name, ttl_hours)

    if not force_refresh and cached and not _is_expired(cached, ttl_hours):
        return {**cached, "from_cache": True, "stale": False, "refreshing": is_feed_refreshing(feed_name)}

    if not force_refresh and not blocking:
        started = trigger_background_refresh(feed_name, ttl_hours, fetcher)
        if cached and cached.get("items"):
            return {
                **cached,
                "from_cache": True,
                "stale": True,
                "refreshing": started or is_feed_refreshing(feed_name),
            }
        return {
            "feed_name": feed_name,
            "last_updated_iso": "",
            "last_updated_epoch": 0.0,
            "refresh_interval_hours": ttl_hours,
            "sources_used": [],
            "errors": [],
            "items": [],
            "from_cache": False,
            "stale": False,
            "refreshing": True,
        }

    with _CACHE_LOCK:
        _BG_IN_FLIGHT.add(feed_name)
    return _run_fetch_and_persist(feed_name, ttl_hours, fetcher, cached)


# ---------------------------------------------------------------------------
# Latest 10 AI Research Papers (arXiv + OpenAlex + Semantic Scholar)
# ---------------------------------------------------------------------------

def _fetch_arxiv_papers() -> List[dict]:
    url = "https://export.arxiv.org/api/query"
    params = {
        "search_query": (
            '(all:"large language model" OR all:"agentic" OR all:"AI agent" '
            'OR all:"retrieval augmented" OR all:"multimodal" OR all:"reinforcement learning" '
            'OR all:"robotics") '
            'AND (cat:cs.AI OR cat:cs.CL OR cat:cs.LG OR cat:cs.CV OR cat:cs.RO OR cat:cs.MA)'
        ),
        "start": 0,
        "max_results": 25,
        "sortBy": "submittedDate",
        "sortOrder": "descending",
    }
    resp = requests.get(url, params=params, headers=_HTTP_HEADERS, timeout=_REQUEST_TIMEOUT)
    resp.raise_for_status()

    root = ET.fromstring(resp.text)
    ns = {"a": "http://www.w3.org/2005/Atom", "arxiv": "http://arxiv.org/schemas/atom"}
    papers: List[dict] = []

    for entry in root.findall("a:entry", ns):
        title = _clean_text(entry.findtext("a:title", "", ns), max_len=160)
        summary = _clean_text(entry.findtext("a:summary", "", ns), max_len=280)
        raw_url = (entry.findtext("a:id", "", ns) or "").strip()
        if raw_url.startswith("http://"):
            raw_url = "https://" + raw_url[len("http://"):]
        pub_raw = entry.findtext("a:published", "", ns)
        pub_date, pub_ts = _parse_date_str(pub_raw)

        author_names = [
            (a.findtext("a:name", "", ns) or "").strip()
            for a in entry.findall("a:author", ns)
        ]
        author_names = [a for a in author_names if a]
        authors_str = f"{', '.join(author_names[:3])} et al." if len(author_names) > 3 else (", ".join(author_names) if author_names else "Unknown")

        tags = [c.attrib.get("term", "") for c in entry.findall("a:category", ns)]
        category = _classify_paper_category(title, summary, tags)

        if title and raw_url and summary:
            pdf_url = raw_url.replace("/abs/", "/pdf/") + ".pdf" if "/abs/" in raw_url else ""
            papers.append({
                "title": title,
                "authors": authors_str,
                "published_date": pub_date,
                "published_ts": pub_ts,
                "category": category,
                "summary": summary,
                "url": raw_url,
                "pdf_url": pdf_url,
                "source": "arXiv",
            })
    return papers


def _reconstruct_openalex_abstract(inv_idx: Optional[dict]) -> str:
    if not isinstance(inv_idx, dict) or not inv_idx:
        return ""
    words_by_pos: Dict[int, str] = {}
    for word, positions in inv_idx.items():
        if isinstance(positions, list):
            for pos in positions:
                if isinstance(pos, int):
                    words_by_pos[pos] = word
    if not words_by_pos:
        return ""
    ordered = [words_by_pos[i] for i in sorted(words_by_pos)[:85]]
    return _clean_text(" ".join(ordered), max_len=280)


def _fetch_openalex_papers() -> List[dict]:
    today_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    url = "https://api.openalex.org/works"
    params = {
        "search": "large language model agentic AI retrieval augmented robotics reinforcement learning multimodal",
        "filter": f"from_publication_date:2025-01-01,to_publication_date:{today_str},has_abstract:true",
        "sort": "publication_date:desc",
        "per-page": 15,
    }
    resp = requests.get(url, params=params, headers=_HTTP_HEADERS, timeout=_REQUEST_TIMEOUT)
    resp.raise_for_status()
    data = resp.json()

    papers: List[dict] = []
    for work in data.get("results", []):
        title = _clean_text(work.get("title") or "", max_len=160)
        summary = _reconstruct_openalex_abstract(work.get("abstract_inverted_index"))
        raw_url = work.get("doi") or (work.get("primary_location") or {}).get("landing_page_url") or work.get("id") or ""
        pub_date, pub_ts = _parse_date_str(work.get("publication_date") or "")

        authorships = work.get("authorships") or []
        author_names = [((a.get("author") or {}).get("display_name") or "").strip() for a in authorships]
        author_names = [a for a in author_names if a]
        authors_str = f"{', '.join(author_names[:3])} et al." if len(author_names) > 3 else (", ".join(author_names) if author_names else "OpenAlex Authors")

        topic_name = ((work.get("primary_topic") or {}).get("display_name") or "")
        category = _classify_paper_category(title, summary, [topic_name])

        if title and raw_url and summary:
            papers.append({
                "title": title,
                "authors": authors_str,
                "published_date": pub_date,
                "published_ts": pub_ts,
                "category": category,
                "summary": summary,
                "url": raw_url,
                "source": "OpenAlex",
            })
    return papers


def _fetch_semantic_scholar_papers() -> List[dict]:
    url = "https://api.semanticscholar.org/graph/v1/paper/search"
    headers = dict(_HTTP_HEADERS)
    if settings.semantic_scholar_api_key:
        headers["x-api-key"] = settings.semantic_scholar_api_key

    params = {
        "query": "large language model AI agent retrieval augmented",
        "limit": 10,
        "fields": "title,authors,publicationDate,abstract,url,year",
    }
    resp = requests.get(url, params=params, headers=headers, timeout=_REQUEST_TIMEOUT)
    if resp.status_code == 429:
        raise RuntimeError("Semantic Scholar rate-limited (HTTP 429)")
    resp.raise_for_status()
    data = resp.json()

    papers: List[dict] = []
    for item in data.get("data", []):
        title = _clean_text(item.get("title") or "", max_len=160)
        summary = _clean_text(item.get("abstract") or "", max_len=280)
        raw_url = (item.get("url") or "").strip()
        pub_raw = item.get("publicationDate") or (f"{item['year']}-01-01" if item.get("year") else "")
        pub_date, pub_ts = _parse_date_str(pub_raw)
        author_names = [(a.get("name") or "").strip() for a in (item.get("authors") or []) if a.get("name")]
        authors_str = f"{', '.join(author_names[:3])} et al." if len(author_names) > 3 else (", ".join(author_names) if author_names else "Unknown")

        category = _classify_paper_category(title, summary)
        if title and raw_url and summary:
            papers.append({
                "title": title,
                "authors": authors_str,
                "published_date": pub_date,
                "published_ts": pub_ts,
                "category": category,
                "summary": summary,
                "url": raw_url,
                "source": "Semantic Scholar",
            })
    return papers


def _fetch_research_papers_combined() -> dict:
    sources = {
        "arXiv": _fetch_arxiv_papers,
        "OpenAlex": _fetch_openalex_papers,
        "Semantic Scholar": _fetch_semantic_scholar_papers,
    }
    all_papers: List[dict] = []
    sources_used: List[str] = []
    errors: List[str] = []

    with ThreadPoolExecutor(max_workers=3) as pool:
        futures = {pool.submit(fn): name for name, fn in sources.items()}
        for fut in as_completed(futures):
            name = futures[fut]
            try:
                res = fut.result()
                if res:
                    all_papers.extend(res)
                    sources_used.append(name)
            except Exception as exc:
                logger.warning("Research feed source '%s' unavailable: %s", name, exc)
                errors.append(f"{name}: {exc}")

    all_papers.sort(key=lambda x: float(x.get("published_ts") or 0.0), reverse=True)
    seen_titles: set[str] = set()
    seen_urls: set[str] = set()
    deduped: List[dict] = []

    for paper in all_papers:
        t_key = _normalize_title_key(paper["title"])
        u_key = paper["url"].rstrip("/").lower()
        if not t_key or t_key in seen_titles or u_key in seen_urls:
            continue
        seen_titles.add(t_key)
        seen_urls.add(u_key)
        deduped.append(paper)
        if len(deduped) >= 10:
            break

    return {"items": deduped, "sources_used": sources_used, "errors": errors}


def get_research_papers(force_refresh: bool = False, blocking: bool = True) -> dict:
    """Return latest 10 deduplicated AI research papers with 6-hour default cache."""
    return get_cached_feed(
        feed_name="research_papers",
        ttl_hours=settings.research_feed_refresh_hours,
        fetcher=_fetch_research_papers_combined,
        force_refresh=force_refresh,
        blocking=blocking,
    )


# ---------------------------------------------------------------------------
# Top 10 Global AI News
# ---------------------------------------------------------------------------

_OFFICIAL_NEWS_PUBLISHERS = frozenset({
    "OpenAI", "Google DeepMind", "Google AI Blog", "Anthropic", "NVIDIA",
    "Microsoft Research", "Meta AI", "Hugging Face", "Stanford AI", "MIT CSAIL",
})


def _infer_news_org(headline: str, publisher: str) -> str:
    blob = f"{publisher} {headline}".lower()
    for org in (
        "OpenAI", "Google DeepMind", "Anthropic", "NVIDIA", "Microsoft Research",
        "Meta AI", "Hugging Face", "Stanford", "MIT", "Google",
    ):
        if org.lower() in blob:
            return org
    return publisher or "AI News"


def _classify_news_topic(headline: str, summary: str) -> str:
    blob = f"{headline} {summary}".lower()
    if any(k in blob for k in ("safety", "alignment", "red team", "guardrail", "risk")):
        return "AI Safety"
    if any(k in blob for k in ("regulation", "policy", "act", "governance", "law", "compliance", "eu ai")):
        return "AI Regulations & Policies"
    if any(k in blob for k in ("gpu", "chip", "datacenter", "data center", "infrastructure", "compute", "nvidia", "blackwell")):
        return "AI Infrastructure"
    if any(k in blob for k in ("startup", "funding", "raises", "seed", "series a", "series b", "valuation")):
        return "AI Startups"
    if any(k in blob for k in ("open-source", "open source", "open weights", "hugging face", "apache", "mit license", "github")):
        return "Open-Source AI"
    if any(k in blob for k in ("model", "gpt", "claude", "gemini", "llama", "mistral", "deepseek", "qwen", "release", "launch")):
        return "New AI Models"
    if any(k in blob for k in ("research", "paper", "benchmark", "breakthrough", "reasoning", "science")):
        return "Research Breakthroughs"
    if any(k in blob for k in ("tool", "sdk", "api", "framework", "agent", "ide", "copilot")):
        return "AI Tools & Tech"
    return "AI Industry"


def _fetch_rss_feed(url: str, default_publisher: str, limit: int = 8) -> List[dict]:
    resp = requests.get(url, headers=_HTTP_HEADERS, timeout=_REQUEST_TIMEOUT)
    resp.raise_for_status()
    root = ET.fromstring(resp.content)

    atom_ns = "{http://www.w3.org/2005/Atom}"
    items = root.findall(".//item")
    is_atom = False
    if not items:
        items = root.findall(f".//{atom_ns}entry")
        is_atom = True

    parsed: List[dict] = []
    for entry in items[:limit]:
        if is_atom:
            headline = _clean_text(entry.findtext(f"{atom_ns}title", ""), max_len=145)
            link_el = entry.find(f"{atom_ns}link")
            link = (link_el.attrib.get("href", "") if link_el is not None else "").strip()
            pub_raw = entry.findtext(f"{atom_ns}updated", "") or entry.findtext(f"{atom_ns}published", "")
            raw_desc = entry.findtext(f"{atom_ns}summary", "") or entry.findtext(f"{atom_ns}content", "")
            publisher = default_publisher
        else:
            headline = _clean_text(entry.findtext("title", ""), max_len=145)
            link = (entry.findtext("link", "") or "").strip()
            pub_raw = entry.findtext("pubDate", "")
            raw_desc = entry.findtext("description", "")
            src_el = entry.find("source")
            publisher = (src_el.text.strip() if src_el is not None and src_el.text else default_publisher)

            if default_publisher == "Google News" and publisher and headline.endswith(f" - {publisher}"):
                headline = headline[: -len(f" - {publisher}")].strip()

        pub_date, pub_ts = _parse_date_str(pub_raw)
        summary = _clean_text(raw_desc, max_len=210)
        if not summary or _normalize_title_key(summary).startswith(_normalize_title_key(headline)[:32]):
            summary = f"Reported by {publisher} on {pub_date or 'recent coverage'}."

        if headline and link:
            is_official = (
                publisher in _OFFICIAL_NEWS_PUBLISHERS
                or any(d in link.lower() for d in ("openai.com", "deepmind.google", "blog.google", "anthropic.com", "huggingface.co", "blogs.nvidia.com", "microsoft.com/en-us/research", "ai.meta.com"))
            )
            parsed.append({
                "headline": headline,
                "publisher": publisher,
                "organization": _infer_news_org(headline, publisher),
                "is_official": is_official,
                "category": _classify_news_topic(headline, summary),
                "published_date": pub_date,
                "published_ts": pub_ts,
                "summary": summary,
                "url": link,
            })
    return parsed


def _fetch_global_ai_news_combined() -> dict:
    feed_specs = [
        ("TechCrunch AI", "https://techcrunch.com/category/artificial-intelligence/feed/", "TechCrunch", 6),
        ("MIT Technology Review", "https://www.technologyreview.com/topic/artificial-intelligence/feed", "MIT Technology Review", 5),
        ("OpenAI News", "https://openai.com/news/rss.xml", "OpenAI", 4),
        ("Google AI Blog", "https://blog.google/technology/ai/rss/", "Google AI Blog", 4),
        ("Hugging Face Blog", "https://huggingface.co/blog/feed.xml", "Hugging Face", 4),
        (
            "Google News AI",
            "https://news.google.com/rss/search?q=(%22AI+model%22+OR+%22large+language+model%22+OR+OpenAI+OR+Anthropic+OR+%22Google+DeepMind%22+OR+%22AI+research%22)+when:14d&hl=en-US&gl=US&ceid=US:en",
            "Google News",
            8,
        ),
    ]

    all_news: List[dict] = []
    sources_used: List[str] = []
    errors: List[str] = []

    with ThreadPoolExecutor(max_workers=6) as pool:
        futures = {
            pool.submit(_fetch_rss_feed, url, pub, lim): name
            for name, url, pub, lim in feed_specs
        }
        for fut in as_completed(futures):
            name = futures[fut]
            try:
                res = fut.result()
                if res:
                    all_news.extend(res)
                    sources_used.append(name)
            except Exception as exc:
                logger.warning("Global news source '%s' unavailable: %s", name, exc)
                errors.append(f"{name}: {exc}")

    all_news.sort(key=lambda x: float(x.get("published_ts") or 0.0), reverse=True)
    seen_keys: set[str] = set()
    seen_urls: set[str] = set()
    deduped: List[dict] = []

    for item in all_news:
        t_key = _normalize_title_key(item["headline"])
        u_key = item["url"].rstrip("/").lower()
        prefix_key = t_key[:42]
        if not t_key or t_key in seen_keys or prefix_key in seen_keys or u_key in seen_urls:
            continue
        seen_keys.add(t_key)
        seen_keys.add(prefix_key)
        seen_urls.add(u_key)
        deduped.append(item)
        if len(deduped) >= 10:
            break

    return {"items": deduped, "sources_used": sources_used, "errors": errors}


def get_global_ai_news(force_refresh: bool = False, blocking: bool = True) -> dict:
    """Return top 10 deduplicated recent Global AI news stories with 2-hour default cache."""
    return get_cached_feed(
        feed_name="global_ai_news",
        ttl_hours=settings.global_news_refresh_hours,
        fetcher=_fetch_global_ai_news_combined,
        force_refresh=force_refresh,
        blocking=blocking,
    )


# ---------------------------------------------------------------------------
# New AI Models (Hugging Face Hub API) & Trending GitHub AI Projects
# ---------------------------------------------------------------------------

def _fetch_new_ai_models_live() -> dict:
    url = "https://huggingface.co/api/models"
    params = {"sort": "likes7d", "direction": "-1", "limit": 10}
    resp = requests.get(url, params=params, headers=_HTTP_HEADERS, timeout=_REQUEST_TIMEOUT)
    resp.raise_for_status()
    rows = resp.json() or []
    items: List[dict] = []
    for m in rows:
        mid = (m.get("id") or "").strip()
        if not mid:
            continue
        pipe = m.get("pipeline_tag") or "foundation-model"
        likes = int(m.get("likes") or 0)
        downloads = int(m.get("downloads") or 0)
        pub_date, pub_ts = _parse_date_str(m.get("lastModified") or m.get("createdAt") or "")
        tags = [t for t in (m.get("tags") or []) if isinstance(t, str)][:4]
        items.append({
            "title": mid,
            "publisher": mid.split("/", 1)[0] if "/" in mid else "Hugging Face",
            "category": pipe,
            "source": "Hugging Face Hub",
            "published_date": pub_date or "Trending",
            "published_ts": pub_ts,
            "summary": f"Task: {pipe} · Likes: {likes:,} · Downloads: {downloads:,}" + (f" · Tags: {', '.join(tags)}" if tags else ""),
            "url": f"https://huggingface.co/{mid}",
            "likes": likes,
            "downloads": downloads,
        })
    return {"items": items, "sources_used": ["Hugging Face Hub API"] if items else [], "errors": []}


def get_new_ai_models(force_refresh: bool = False, blocking: bool = True) -> dict:
    """Return real trending/recent AI models from Hugging Face Hub API."""
    return get_cached_feed(
        feed_name="new_ai_models",
        ttl_hours=settings.research_feed_refresh_hours,
        fetcher=_fetch_new_ai_models_live,
        force_refresh=force_refresh,
        blocking=blocking,
    )


def _fetch_trending_github_ai_live() -> dict:
    url = "https://api.github.com/search/repositories"
    headers = {**_HTTP_HEADERS, "Accept": "application/vnd.github+json"}
    params = {
        "q": "llm OR rag OR ai-agents OR langgraph stars:>300",
        "sort": "updated",
        "order": "desc",
        "per_page": 10,
    }
    resp = requests.get(url, params=params, headers=headers, timeout=_REQUEST_TIMEOUT)
    resp.raise_for_status()
    data = resp.json() or {}
    items: List[dict] = []
    for repo in data.get("items", []):
        full_name = (repo.get("full_name") or "").strip()
        if not full_name:
            continue
        stars = int(repo.get("stargazers_count") or 0)
        lang = repo.get("language") or "Multi-language"
        desc = _clean_text(repo.get("description") or "Open-source AI engineering project.", max_len=200)
        pub_date, pub_ts = _parse_date_str(repo.get("pushed_at") or repo.get("updated_at") or "")
        items.append({
            "title": full_name,
            "publisher": f"⭐ {stars:,} · {lang}",
            "category": lang,
            "source": "GitHub",
            "published_date": pub_date or "Active",
            "published_ts": pub_ts,
            "summary": desc,
            "url": repo.get("html_url") or f"https://github.com/{full_name}",
            "stars": stars,
            "language": lang,
        })
    return {"items": items, "sources_used": ["GitHub Search API"] if items else [], "errors": []}


def get_trending_github_ai(force_refresh: bool = False, blocking: bool = True) -> dict:
    """Return real open-source AI repositories from GitHub Search API."""
    return get_cached_feed(
        feed_name="trending_github_ai",
        ttl_hours=settings.research_feed_refresh_hours,
        fetcher=_fetch_trending_github_ai_live,
        force_refresh=force_refresh,
        blocking=blocking,
    )


# ---------------------------------------------------------------------------
# India AI Discovery Registry + Live Official India AI Updates
# ---------------------------------------------------------------------------

INDIA_AI_INITIATIVES: List[dict] = [
    {
        "title": "IndiaAI Mission (₹10,371.92 Crore)",
        "category": "IndiaAI Mission",
        "status": "Operational",
        "source": "PIB / MeitY",
        "summary": (
            "Union Cabinet-approved national flagship mission anchored around 7 pillars: Compute Capacity, "
            "Innovation Centre, Datasets Platform (AIKosh), Application Development, FutureSkills, Startup Financing, and Safe & Trusted AI."
        ),
        "url": "https://indiaai.gov.in",
    },
    {
        "title": "IndiaAI Compute Portal",
        "category": "IndiaAI Mission",
        "status": "Launched",
        "source": "IndiaAI / MeitY",
        "summary": (
            "Subsidized cloud GPU compute portal enabling Indian startups, researchers, and universities "
            "to access high-performance AI compute infrastructure via public-private partnerships."
        ),
        "url": "https://compute.indiaai.gov.in",
    },
    {
        "title": "AIKosh — IndiaAI Datasets Platform",
        "category": "Government Schemes",
        "status": "Launched",
        "source": "IndiaAI / MeitY",
        "summary": (
            "Unified national repository of anonymized non-personal datasets, open toolkits, bias-auditing utilities, "
            "and sandboxed notebooks supporting domestic model training."
        ),
        "url": "https://indiaai.gov.in",
    },
    {
        "title": "IndiaAI Governance Guidelines",
        "category": "Government AI Policies",
        "status": "Announced",
        "source": "MeitY / PIB",
        "summary": (
            "Principle-based techno-legal governance framework built on 7 Sutras including Trust, People First, Fairness, "
            "Accountability, and pro-innovation oversight."
        ),
        "url": "https://www.meity.gov.in",
    },
    {
        "title": "BHASHINI — National Language Translation Mission",
        "category": "Government Schemes",
        "status": "Operational",
        "source": "Digital India / MeitY",
        "summary": (
            "Open AI platform breaking language barriers across 22 scheduled Indian languages with speech-to-speech translation, "
            "OCR, and voice-first digital governance access."
        ),
        "url": "https://bhashini.gov.in",
    },
    {
        "title": "AIRAWAT AI Supercomputing Platform",
        "category": "AI Research Initiatives",
        "status": "Operational",
        "source": "C-DAC / MeitY",
        "summary": (
            "India's national AI supercomputing backbone at C-DAC Pune, powering academic R&D, sovereign foundation models, "
            "and high-throughput scientific computing."
        ),
        "url": "https://www.cdac.in",
    },
    {
        "title": "AI Centres of Excellence (Healthcare, Agriculture & Sustainable Cities)",
        "category": "AI Research Initiatives",
        "status": "Launched",
        "source": "Ministry of Education / PIB",
        "summary": (
            "Domain-focused AI R&D Centres of Excellence established with premier institutions (IITs, IISc, AIIMS) "
            "to build scalable indigenous AI applications."
        ),
        "url": "https://www.pib.gov.in",
    },
    {
        "title": "IndiaAI Safety Institute (AISI)",
        "category": "Government AI Policies",
        "status": "Approved",
        "source": "IndiaAI / MeitY",
        "summary": (
            "Hub-and-spoke safety institute focused on indigenous risk evaluation, robustness auditing, deepfake detection, "
            "and socio-culturally grounded safety benchmarks."
        ),
        "url": "https://indiaai.gov.in",
    },
    {
        "title": "IndiaAI FutureSkills & Tier-2/3 Data & AI Labs",
        "category": "AI Education & Skills",
        "status": "Operational",
        "source": "IndiaAI / NIELIT / MeitY",
        "summary": (
            "Fellowships for UG, PG, and PhD scholars alongside nationwide Data & AI Labs in Tier-2 and Tier-3 cities "
            "to democratize AI engineering talent."
        ),
        "url": "https://indiaai.gov.in",
    },
    {
        "title": "IndiaAI Innovation Centre — Sovereign Indigenous Foundation Models",
        "category": "India's AI Achievements",
        "status": "Launched",
        "source": "IndiaAI / MeitY / PIB",
        "summary": (
            "Selected proposals and teams building India's indigenous multilingual foundation models trained on Indian datasets and subsidized national GPU infrastructure."
        ),
        "url": "https://indiaai.gov.in",
    },
    {
        "title": "IndiaAI Startups Global & Sovereign Startup Financing Pillar",
        "category": "Indian AI Startups",
        "status": "Operational",
        "source": "IndiaAI / MeitY",
        "summary": (
            "Growth-stage financing and compute credit programme supporting deep-tech Indian AI startups building voice, regional NLP, healthcare, and enterprise AI systems."
        ),
        "url": "https://indiaai.gov.in",
    },
    {
        "title": "National GPU Capacity Expansion & Next-Phase AI Roadmap",
        "category": "Future AI Roadmap",
        "status": "Proposed",
        "source": "IndiaAI / MeitY",
        "summary": (
            "Expanding national GPU compute beyond initial deployment targets alongside sector-wide Digital Public Infrastructure (DPI) AI integration."
        ),
        "url": "https://indiaai.gov.in",
    },
]


def get_india_ai_ecosystem() -> List[dict]:
    """Return source-verified India AI Discovery initiatives with explicit lifecycle status."""
    return list(INDIA_AI_INITIATIVES)


def _infer_official_status(headline: str) -> str:
    low = (headline or "").lower()
    if any(w in low for w in ("operational", "live", "crosses", "deployed")):
        return "Operational"
    if any(w in low for w in ("launched", "released", "inaugurated", "unveiled", "rolls out")):
        return "Launched"
    if any(w in low for w in ("approved", "cabinet", "sanctioned", "clears")):
        return "Approved"
    if any(w in low for w in ("announced", "guidelines", "framework", "summit")):
        return "Announced"
    if any(w in low for w in ("proposed", "plan", "upcoming", "draft")):
        return "Proposed"
    return "Official Update"


def _fetch_india_ai_updates_live() -> dict:
    official_rss_url = (
        "https://news.google.com/rss/search?"
        "q=(site:pib.gov.in+OR+site:indiaai.gov.in+OR+site:meity.gov.in)"
        "+(%22IndiaAI%22+OR+%22Artificial+Intelligence%22+OR+Bhashini+OR+%22AI+Mission%22+OR+%22AI+Governance%22)"
        "+-Advt+-Tender+-Recruitment+-Login+-FAQ+-Home&hl=en-IN&gl=IN&ceid=IN:en"
    )
    gov_broadcast_rss_url = (
        "https://news.google.com/rss/search?"
        "q=(site:newsonair.gov.in+OR+site:ddnews.gov.in+OR+site:pib.gov.in)"
        "+(%22IndiaAI%22+OR+%22Artificial+Intelligence%22+OR+%22AI+Mission%22+OR+%22Bhashini%22)"
        "+when:180d+-Advt+-Tender&hl=en-IN&gl=IN&ceid=IN:en"
    )

    noise_prefixes = ("login -", "home |", "frequently asked questions", "models -", "advt.", "mc tech")
    blocked_publishers = ("linkedin", "youtube", "instagram", "facebook")
    ai_relevance_re = re.compile(
        r"\b(ai|indiaai|artificial intelligence|bhashini|airawat|machine learning|foundation model|deepfake|gpu|llm|aikosh)\b"
    )
    raw_items: List[dict] = []
    sources_used: List[str] = []
    errors: List[str] = []

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = {
            pool.submit(_fetch_rss_feed, official_rss_url, "IndiaAI / PIB", 20): "Official Portals (PIB/IndiaAI/MeitY)",
            pool.submit(_fetch_rss_feed, gov_broadcast_rss_url, "PIB / DD News / AIR", 12): "Public Broadcaster AI Releases",
        }
        for fut in as_completed(futures):
            name = futures[fut]
            try:
                res = fut.result()
                if res:
                    raw_items.extend(res)
                    sources_used.append(name)
            except Exception as exc:
                logger.warning("India AI source '%s' unavailable: %s", name, exc)
                errors.append(f"{name}: {exc}")

    raw_items.sort(key=lambda x: float(x.get("published_ts") or 0.0), reverse=True)
    seen_keys: set[str] = set()
    seen_urls: set[str] = set()
    deduped: List[dict] = []

    for item in raw_items:
        headline_low = item["headline"].lower().strip()
        pub_low = (item.get("publisher") or "").lower().strip()
        if any(headline_low.startswith(p) for p in noise_prefixes) or len(headline_low) < 18:
            continue
        if any(b in pub_low for b in blocked_publishers):
            continue
        if not ai_relevance_re.search(headline_low):
            continue
        t_key = _normalize_title_key(item["headline"])
        u_key = item["url"].rstrip("/").lower()
        prefix_key = t_key[:40]
        if not t_key or t_key in seen_keys or prefix_key in seen_keys or u_key in seen_urls:
            continue
        seen_keys.add(t_key)
        seen_keys.add(prefix_key)
        seen_urls.add(u_key)

        pub = (
            item["publisher"]
            .replace("www.pib.gov.in", "Press Information Bureau (PIB)")
            .replace("www.meity.gov.in", "MeitY")
            .replace("www.newsonair.gov.in", "News On AIR")
        )
        summary = (
            item["summary"]
            .replace("www.pib.gov.in", "Press Information Bureau (PIB)")
            .replace("www.meity.gov.in", "MeitY")
        )
        deduped.append({
            "headline": item["headline"],
            "publisher": pub,
            "published_date": item["published_date"],
            "published_ts": item.get("published_ts", 0.0),
            "status": _infer_official_status(item["headline"]),
            "summary": summary,
            "url": item["url"],
        })
        if len(deduped) >= 8:
            break

    return {"items": deduped, "sources_used": sources_used, "errors": errors}


def get_india_ai_updates(force_refresh: bool = False, blocking: bool = True) -> dict:
    """Return recent India AI official updates & press releases with 4-hour default cache."""
    return get_cached_feed(
        feed_name="india_ai_updates",
        ttl_hours=settings.india_ai_refresh_hours,
        fetcher=_fetch_india_ai_updates_live,
        force_refresh=force_refresh,
        blocking=blocking,
    )


def load_all_discovery_feeds(blocking: bool = False) -> dict[str, dict]:
    """
    Load all discovery feeds cleanly.
    By default (`blocking=False`), reads SQLite/disk caches immediately so UI never blocks,
    while scheduling background updates for any missing or expired feeds.
    """
    with ThreadPoolExecutor(max_workers=5) as pool:
        f_papers = pool.submit(get_research_papers, False, blocking)
        f_news = pool.submit(get_global_ai_news, False, blocking)
        f_india = pool.submit(get_india_ai_updates, False, blocking)
        f_models = pool.submit(get_new_ai_models, False, blocking)
        f_github = pool.submit(get_trending_github_ai, False, blocking)
        return {
            "research_papers": f_papers.result(),
            "global_ai_news": f_news.result(),
            "india_ai_updates": f_india.result(),
            "new_ai_models": f_models.result(),
            "trending_github_ai": f_github.result(),
        }


def collect_all_due_feeds(force_refresh: bool = False) -> dict[str, dict]:
    """Synchronously refresh any missing/expired (or all, if force_refresh=True) feeds."""
    with ThreadPoolExecutor(max_workers=5) as pool:
        tasks = {
            "research_papers": pool.submit(get_research_papers, force_refresh, True),
            "global_ai_news": pool.submit(get_global_ai_news, force_refresh, True),
            "india_ai_updates": pool.submit(get_india_ai_updates, force_refresh, True),
            "new_ai_models": pool.submit(get_new_ai_models, force_refresh, True),
            "trending_github_ai": pool.submit(get_trending_github_ai, force_refresh, True),
        }
        return {k: fut.result() for k, fut in tasks.items()}


# ---------------------------------------------------------------------------
# On-Demand Groq AI Summarization & Daily Digest Helpers
# ---------------------------------------------------------------------------

def summarize_paper_with_groq(paper: dict) -> str:
    """
    Generate a concise plain-English summary of a research paper using Groq and
    persist it to SQLite so repeated requests use the cached summary.
    """
    existing = (paper.get("groq_summary") or "").strip()
    if existing:
        return existing

    title = (paper.get("title") or "").strip()
    abstract = (paper.get("summary") or "").strip()
    if not title:
        return ""
    if not settings.groq_api_key:
        return "Groq API key not configured; showing paper abstract above."

    llm = ChatGroq(
        model=settings.groq_model,
        temperature=0.2,
        api_key=settings.groq_api_key,
    )
    prompt = (
        f"Title: {title}\n"
        f"Authors: {paper.get('authors', 'Unknown')}\n"
        f"Abstract excerpt: {abstract}\n\n"
        "Provide a clear, accurate 3-bullet plain-English explanation:\n"
        "- **Core Idea:** ...\n"
        "- **Why It Matters:** ...\n"
        "- **Key Takeaway:** ...\n"
        "Only rely on information present above; do not invent results or numbers."
    )
    resp = llm.invoke([
        SystemMessage(content="You summarize AI research papers accurately and concisely."),
        HumanMessage(content=prompt),
    ])
    text = str(resp.content).strip()
    item_key = paper.get("item_key") or ""
    if item_key and text:
        update_item_groq_summary(item_key, text)
    return text


def generate_daily_ai_digest(papers: List[dict], news: List[dict], india_updates: List[dict]) -> str:
    """Generate a factual Daily AI Digest strictly grounded in live cached feed items."""
    if not papers and not news and not india_updates:
        return "No cached feed items are available yet to build today's digest. Click **Refresh** first."

    lines = ["=== RESEARCH PAPERS ==="]
    for p in papers[:5]:
        lines.append(f"- {p.get('title')} ({p.get('source')}, {p.get('published_date')}) — {p.get('summary', '')[:140]}")
    lines.append("\n=== GLOBAL AI NEWS ===")
    for n in news[:5]:
        lines.append(f"- {n.get('headline')} ({n.get('publisher')}, {n.get('published_date')})")
    lines.append("\n=== INDIA AI UPDATES ===")
    for i in india_updates[:4]:
        lines.append(f"- {i.get('headline')} ({i.get('publisher')}, {i.get('status')})")
    context_blob = "\n".join(lines)

    if not settings.groq_api_key:
        return context_blob

    llm = ChatGroq(
        model=settings.groq_model,
        temperature=0.2,
        api_key=settings.groq_api_key,
    )
    resp = llm.invoke([
        SystemMessage(
            content=(
                "Create a crisp, executive Daily AI Digest organized into: "
                "1) Key Research Highlights, 2) Top Global Industry Developments, and 3) India AI Highlights. "
                "Strictly cite ONLY the real titles and facts provided in the context. Never invent items."
            )
        ),
        HumanMessage(content=context_blob),
    ])
    return str(resp.content).strip()
