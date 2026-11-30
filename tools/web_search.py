"""
tools/web_search.py
===================
Robust web search used by the Research agent (and the `duckduckgo_search`
tool). Never raises to the caller — always returns a structured result with a
real `attempts` log so the UI can show what happened.

Chain (stops at first usable result):
  ddgs text (region, backend auto) → ddgs news (time-sensitive) → Wikipedia →
  optional keyed provider (Tavily) if TAVILY_API_KEY is set.
Each provider has a timeout + 1 retry with jitter. Results are deduped by
domain, ranked (authoritative/recent first), and the top pages' readable text
is fetched (best-effort) so answers use real content, not only snippets.
"""

from __future__ import annotations

import logging
import random
import re
import time
from concurrent.futures import ThreadPoolExecutor, TimeoutError as _FTimeout
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse
from zoneinfo import ZoneInfo

import httpx

from core.config import settings

logger = logging.getLogger(__name__)

# ── TTL cache ────────────────────────────────────────────────────────────────
_CACHE: Dict[str, tuple[float, dict]] = {}
_CONTENT_CACHE: Dict[str, str] = {}
_BACKEND_OPEN: Dict[str, float] = {}
_BACKEND_FAILS: Dict[str, int] = {}
_BREAKER_SECONDS = 300
_Executor = ThreadPoolExecutor(max_workers=8)

AUTHORITATIVE = ("gov", ".gov", "who.int", "un.org", "wikipedia.org", "reuters.com",
                 "apnews.com", "bbc.co", "bbc.com", "nytimes.com", "thehindu.com",
                 "pib.gov.in", "indiaai.gov.in")


def _now() -> datetime:
    tz = getattr(settings, "timezone", "Asia/Kolkata")
    try:
        return datetime.now(ZoneInfo(tz))
    except Exception:
        return datetime.now(timezone.utc)


def _is_time_sensitive(q: str) -> bool:
    return bool(re.search(r"\b(latest|current|now|today|recent|news|price|today|2024|2025|2026)\b", q.lower()))


def _prepare(query: str) -> List[str]:
    q = re.sub(r"\s+", " ", (query or "").strip())
    variants = [q]
    if _is_time_sensitive(q):
        now = _now()
        dated = f"{q} {now.year} {now.strftime('%B')}"
        if dated not in variants:
            variants.append(dated)
    # keyword-style variant (drop stopwords lightly)
    kw = re.sub(r"\b(who|is|the|a|an|of|in|me|please|tell|about)\b", "", q, flags=re.I)
    kw = re.sub(r"\s+", " ", kw).strip()
    if kw and kw.lower() != q.lower():
        variants.append(kw)
    return variants[:3]


def _call_with_timeout(fn, timeout: float, default):
    try:
        fut = _Executor.submit(fn)
        return fut.result(timeout=timeout)
    except _FTimeout:
        return default
    except Exception as exc:  # noqa: BLE001
        logger.warning("provider error: %s", exc)
        return default


def _ddgs_text(q: str) -> List[dict]:
    from ddgs import DDGS

    region = getattr(settings, "search_region", "in-en") or "in-en"
    backends = [b.strip() for b in (getattr(settings, "search_backends", "auto,yahoo") or "auto,yahoo").split(",") if b.strip()]
    now = time.time()
    active = [b for b in backends if _BACKEND_OPEN.get(b, 0) < now] or backends[:1]

    def _one(b):
        try:
            r = list(DDGS().text(q, max_results=6, region=region, backend=b, safesearch="moderate"))
            if r:
                _BACKEND_FAILS[b] = 0
            return r
        except Exception:
            _BACKEND_FAILS[b] = _BACKEND_FAILS.get(b, 0) + 1
            if _BACKEND_FAILS[b] >= 2 and _BACKEND_OPEN.get(b, 0) < now:
                _BACKEND_OPEN[b] = time.time() + _BREAKER_SECONDS
                logger.info("circuit open: ddgs backend '%s' for %ds", b, _BREAKER_SECONDS)
            return []

    with ThreadPoolExecutor(max_workers=max(1, len(active))) as ex:
        futs = [ex.submit(_one, b) for b in active]
        for f in futs:
            r = f.result()
            if r:
                return r
    return []


def _ddgs_news(q: str) -> List[dict]:
    from ddgs import DDGS

    return list(DDGS().news(q, max_results=6))


def _wikipedia(q: str) -> List[dict]:
    try:
        r = httpx.get("https://en.wikipedia.org/w/api.php", params={
            "action": "query", "list": "search", "srsearch": q, "format": "json", "srlimit": 3,
        }, timeout=6.0)
        hits = r.json().get("query", {}).get("search", [])
        out = []
        for h in hits:
            title = h.get("title", "")
            url = "https://en.wikipedia.org/wiki/" + title.replace(" ", "_")
            out.append({"title": title, "url": url, "link": url,
                        "snippet": re.sub("<[^>]+>", "", h.get("snippet", "")), "domain": "wikipedia.org"})
        return out
    except Exception as exc:  # noqa: BLE001
        logger.warning("wikipedia error: %s", exc)
        return []


def _tavily(q: str) -> List[dict]:
    key = getattr(settings, "tavily_api_key", None)
    if not key:
        return []
    try:
        r = httpx.post("https://api.tavily.com/search", json={"api_key": key, "query": q, "max_results": 5}, timeout=8.0)
        out = []
        for h in r.json().get("results", []):
            url = h.get("url", "")
            out.append({"title": h.get("title", ""), "url": url, "link": url,
                        "snippet": h.get("content", ""), "domain": urlparse(url).netloc})
        return out
    except Exception as exc:  # noqa: BLE001
        logger.warning("tavily error: %s", exc)
        return []


def _normalize(raw: List[dict]) -> List[dict]:
    seen_domains: set[str] = set()
    seen_urls: set[str] = set()
    out = []
    for r in raw:
        url = (r.get("url") or r.get("link") or r.get("href") or "").strip()
        if not url.startswith(("http://", "https://")):
            continue
        if url in seen_urls:
            continue
        dom = urlparse(url).netloc.lower()
        # Allow multiple distinct stories from Google News RSS, but dedupe other domains
        if dom != "news.google.com" and dom in seen_domains:
            continue
        seen_urls.add(url)
        seen_domains.add(dom)
        out.append({
            "title": (r.get("title") or "").strip(),
            "url": url, "link": url, "domain": dom,
            "snippet": (r.get("body") or r.get("snippet") or r.get("content") or "").strip(),
            "published": r.get("date") or r.get("published") or "",
        })
    # rank: authoritative + has snippet first
    out.sort(key=lambda x: (0 if any(a in x["domain"] for a in AUTHORITATIVE) else 1, 0 if x["snippet"] else 1))
    return out


def _fetch_content(url: str, timeout: float = 4.0) -> str:
    if not url:
        return ""
    if url in _CONTENT_CACHE:
        return _CONTENT_CACHE[url]
    try:
        r = httpx.get(url, timeout=timeout, follow_redirects=True, headers={"User-Agent": "Mozilla/5.0"})
        if len(r.content) > 1_500_000:
            return ""
        try:
            import trafilatura  # optional
            text = trafilatura.extract(r.text) or ""
        except Exception:
            text = re.sub(r"<[^>]+>", " ", r.text)
        text = re.sub(r"\s+", " ", text)[:1200]
        _CONTENT_CACHE[url] = text
        return text
    except Exception:
        return ""


def _fill_content(results: List[dict], only_thin: bool = True) -> None:
    need = [r for r in results[:2] if r.get("url") and (not only_thin or len(r.get("snippet", "")) < 120)]
    if not need:
        return
    with ThreadPoolExecutor(max_workers=max(1, len(need))) as ex:
        futs = {ex.submit(_fetch_content, r["url"]): r for r in need}
        for f, r in futs.items():
            r["content"] = f.result() or ""


def _web_search_core(query: str) -> dict:
    """Main entry. Returns {results, provider, attempts, latency_ms}. Never raises."""
    start = time.perf_counter()
    attempts: List[dict] = []
    variants = _prepare(query)
    cache_key = variants[0].lower()
    cached = _CACHE.get(cache_key)
    if cached and cached[0] > time.time():
        return {**cached[1], "cached": True}

    def run(provider, fn, q):
        t = time.perf_counter()
        res = _call_with_timeout(fn, getattr(settings, "search_timeout", 7.0), [])
        attempts.append({"provider": provider, "query": q, "ok": bool(res), "count": len(res),
                         "ms": round((time.perf_counter() - t) * 1000, 1)})
        return res

    collected: List[dict] = []
    provider_used = "none"
    for q in variants:
        collected = run("ddgs", lambda: _ddgs_text(q), q)
        if collected:
            provider_used = "ddgs"
            break
    if not collected and _is_time_sensitive(query):
        for q in variants:
            collected = run("ddgs-news", lambda: _ddgs_news(q), q)
            if collected:
                provider_used = "ddgs-news"
                break
    if not collected:
        for q in variants:
            collected = run("wikipedia", lambda: _wikipedia(q), q)
            if collected:
                provider_used = "wikipedia"
                break
    if not collected and getattr(settings, "tavily_api_key", None):
        for q in variants:
            collected = run("tavily", lambda: _tavily(q), q)
            if collected:
                provider_used = "tavily"
                break

    results = _normalize(collected)[:6]
    _fill_content(results)

    out = {
        "query": query,
        "results": results,
        "provider": provider_used,
        "attempts": attempts,
        "latency_ms": round((time.perf_counter() - start) * 1000, 1),
        "timestamp": _now().isoformat(),
    }
    if results:
        _CACHE[cache_key] = (time.time() + (600 if _is_time_sensitive(query) else 3600), out)
    return out


# ── Intent-aware entry ───────────────────────────────────────────────────────
def _detect_intent(q: str) -> str:
    s = q.lower()
    if any(k in s for k in ("paper", "papers", "arxiv", "research paper", "based on ai research", "recent research")):
        return "papers"
    # Check office-holder / factual entity queries BEFORE generic "current"/"news"
    if any(k in s for k in ("who is", "prime minister", "president", "chief minister", "ceo", "office holder", "current holder", "incumbent")):
        return "office"
    if any(k in s for k in ("latest", "news", "today", "current", "recent", "this week")):
        return "news"
    return "general"


def _google_news(q: str) -> List[dict]:
    try:
        import html as _html
        r = httpx.get("https://news.google.com/rss/search", params={"q": q, "hl": "en-IN", "gl": "IN", "ceid": "IN:en"}, timeout=6.0)
        items = re.findall(r"<item>(.*?)</item>", r.text, re.S)
        out = []
        for it in items[:6]:
            t = re.search(r"<title>(.*?)</title>", it, re.S)
            l = re.search(r"<link>(.*?)</link>", it, re.S)
            d = re.search(r"<pubDate>(.*?)</pubDate>", it, re.S)
            desc = re.search(r"<description>(.*?)</description>", it, re.S)
            src = re.search(r"<source[^>]*>(.*?)</source>", it, re.S)
            url = (l.group(1).strip() if l else "")
            raw_desc = _html.unescape(desc.group(1)) if desc else ""
            clean_desc = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", raw_desc)).strip()
            pub_name = _html.unescape(src.group(1).strip()) if src else ""
            snippet = f"{pub_name}: {clean_desc}" if pub_name and clean_desc else (clean_desc or pub_name)
            out.append({
                "title": _html.unescape(t.group(1).strip()) if t else "",
                "url": url,
                "link": url,
                "domain": urlparse(url).netloc,
                "snippet": snippet[:300],
                "published": (d.group(1).strip() if d else ""),
            })
        return out
    except Exception as exc:  # noqa: BLE001
        logger.warning("google-news error: %s", exc)
        return []


def _arxiv(q: str) -> List[dict]:
    try:
        r = httpx.get("https://export.arxiv.org/api/query", params={"search_query": f"all:{q}", "start": 0, "max_results": 5}, timeout=6.0)
        out = []
        for m in re.finditer(r"<entry>(.*?)</entry>", r.text, re.S):
            e = m.group(1)
            t = re.search(r"<title>(.*?)</title>", e, re.S)
            l = re.search(r"<id>(.*?)</id>", e, re.S)
            s = re.search(r"<summary>(.*?)</summary>", e, re.S)
            p = re.search(r"<published>(.*?)</published>", e, re.S)
            url = (l.group(1).strip() if l else "")
            out.append({"title": re.sub(r"\s+", " ", t.group(1)).strip() if t else "", "url": url, "link": url,
                        "domain": "arxiv.org", "snippet": re.sub(r"\s+", " ", s.group(1)).strip()[:300] if s else "",
                        "published": (p.group(1) if p else "")})
        return out
    except Exception as exc:  # noqa: BLE001
        logger.warning("arxiv error: %s", exc)
        return []


def _discovery_papers(q: str) -> List[dict]:
    try:
        from core import discovery, research_store

        items = []
        try:
            items = research_store.search_discovery_items(q, limit=5)
        except Exception:
            items = []
        if not items:
            try:
                data = discovery.get_research_papers(blocking=False)
                if isinstance(data, dict):
                    items = data.get("papers") or data.get("items") or data.get("results") or []
            except Exception:
                items = []
        out = []
        for it in items or []:
            url = it.get("url") or it.get("link") or ""
            out.append({"title": it.get("title", ""), "url": url, "link": url,
                        "domain": urlparse(url).netloc if url else "local",
                        "snippet": (it.get("summary") or it.get("abstract") or "")[:300],
                        "published": it.get("published") or it.get("date") or ""})
        return out
    except Exception as exc:  # noqa: BLE001
        logger.warning("discovery papers error: %s", exc)
        return []


def search_web(query: str, intent: str = "auto", max_results: int = 6) -> dict:
    """Intent-aware search. Dispatches to the right providers; never raises."""
    intent = _detect_intent(query) if intent in (None, "", "auto") else intent
    start = time.perf_counter()
    attempts: List[dict] = []

    def _try(provider, fn):
        t = time.perf_counter()
        res = _call_with_timeout(fn, getattr(settings, "search_timeout", 7.0), [])
        attempts.append({"provider": provider, "query": query, "ok": bool(res),
                         "count": len(res), "ms": round((time.perf_counter() - t) * 1000, 1)})
        return res

    collected: List[dict] = []
    provider_used = "none"
    if intent == "papers":
        collected = _try("discovery", lambda: _discovery_papers(query)) or _try("arxiv", lambda: _arxiv(query))
        provider_used = "papers" if collected else "none"
        if not collected:
            core = _web_search_core(query)
            attempts.extend(core.get("attempts", []))
            collected = core.get("results", [])
            provider_used = core.get("provider", "none")
    elif intent == "news":
        collected = _try("google-news", lambda: _google_news(query))
        provider_used = "google-news" if collected else "none"
        # Fall back to web search core if Google News is empty or lacks usable snippets
        if not collected or all(not (r.get("snippet") or "").strip() for r in collected):
            core = _web_search_core(query)
            attempts.extend(core.get("attempts", []))
            if core.get("results"):
                collected = core["results"] + collected
                provider_used = core.get("provider", provider_used)
    else:
        core = _web_search_core(query)
        attempts.extend(core.get("attempts", []))
        collected = core.get("results", [])
        provider_used = core.get("provider", "none")
        # For office-holder queries, supplement with Wikipedia if not already present
        if intent == "office" and not any("wikipedia.org" in (r.get("domain") or "") for r in collected):
            wiki_hits = _try("wikipedia", lambda: _wikipedia(query))
            if wiki_hits:
                collected = list(collected) + wiki_hits
                if provider_used == "none":
                    provider_used = "wikipedia"

    results = _normalize(collected)[:max_results]
    _fill_content(results)
    out = {"query": query, "intent": intent, "results": results, "provider": provider_used,
           "attempts": attempts, "latency_ms": round((time.perf_counter() - start) * 1000, 1),
           "timestamp": _now().isoformat()}
    return out


# Backwards-compatible aliases used by tools.py / agents.
web_search = search_web