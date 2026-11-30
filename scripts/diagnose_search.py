"""Step-0 diagnostic: probe every ddgs backend + plain HTTP endpoints.
Run: python scripts/diagnose_search.py
"""
from __future__ import annotations

import time
import httpx
from importlib import metadata

Q = "who is the current prime minister of india"


def timed(label, fn):
    t = time.perf_counter()
    try:
        r = fn()
        n = len(r) if hasattr(r, "__len__") else "?"
        print(f"{label:28} ok   count={n}  {round((time.perf_counter()-t)*1000)}ms")
    except Exception as e:
        print(f"{label:28} FAIL {type(e).__name__}: {str(e)[:80]}  {round((time.perf_counter()-t)*1000)}ms")


def main():
    try:
        print("ddgs version:", metadata.version("ddgs"))
    except Exception:
        print("ddgs version: unknown")
    from ddgs import DDGS
    for b in ["auto", "duckduckgo", "bing", "brave", "google", "yahoo", "wikipedia"]:
        timed(f"ddgs.text[{b}]", lambda b=b: list(DDGS().text(Q, max_results=3, backend=b)))
    timed("ddgs.news", lambda: list(DDGS().news(Q, max_results=3)))
    for name, url in [
        ("duckduckgo.com", "https://duckduckgo.com/html/?q=test"),
        ("bing.com", "https://www.bing.com/search?q=test"),
        ("wikipedia api", "https://en.wikipedia.org/w/api.php?action=query&list=search&srsearch=test&format=json"),
        ("google news rss", "https://news.google.com/rss/search?q=test&hl=en-IN&gl=IN&ceid=IN:en"),
        ("arxiv api", "http://export.arxiv.org/api/query?search_query=all:test&max_results=1"),
    ]:
        timed(name, lambda url=url: httpx.get(url, timeout=6.0).text)


if __name__ == "__main__":
    main()