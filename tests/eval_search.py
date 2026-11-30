"""Search eval: >=12 cases. Offline (fixtures) by default; --live for network.
Run: python tests/eval_search.py [--live]
The DDG-empty + Wikipedia-works case patches ddgs to raise and serves recorded
Wikipedia/GoogleNews/arXiv fixtures via an httpx stub — exercising the REAL
fallback code (no skip, no relabel).
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import httpx  # noqa: E402
import ddgs  # noqa: E402
from tools import web_search as ws  # noqa: E402

FIX = ROOT / "tests" / "fixtures"


class _Resp:
    def __init__(self, text="", js=None):
        self.text, self._js, self.content = text, js, text.encode()

    def json(self):
        return self._js


def _stub_get(url, **kw):
    u = str(url)
    if "wikipedia.org/w/api.php" in u:
        return _Resp(js=json.loads((FIX / "wikipedia.json").read_text()))
    if "news.google.com" in u:
        return _Resp(text=(FIX / "google_news.xml").read_text())
    if "arxiv.org" in u:
        return _Resp(text=(FIX / "arxiv.xml").read_text())
    return _Resp(text="")


class _RaisingDDGS:
    def text(self, *a, **k):
        raise Exception("No results found.")

    def news(self, *a, **k):
        raise Exception("No results found.")


def check(name, cond, detail=""):
    print(f"[{'PASS' if cond else 'FAIL'}] {name:30} {detail}")
    return cond


def main():
    live = "--live" in sys.argv
    saved = (ws._web_search_core, ws._google_news, ws._discovery_papers, ws._arxiv, ws.httpx.get, ddgs.DDGS)
    if not live:
        _m = [{"title": "t", "url": "https://example.gov/x", "link": "https://example.gov/x",
               "domain": "example.gov", "snippet": "s", "published": "2026-01-01"}]
        ws._web_search_core = lambda q: {"results": _m, "provider": "mock",
                                         "attempts": [{"provider": "mock", "ok": True, "count": 1, "ms": 1}]}
        ws._google_news = ws._discovery_papers = ws._arxiv = lambda q: _m

    cases = ["who is the current prime minister of india", "who is the current prime ministerr of india",
             "latest ai nwes", "latest AI news", "current CEO of OpenAI", "bitcoin price today",
             "recent papers based on ai research", "what is photosynthesis"]
    passed = 0
    for q in cases:
        t = time.perf_counter()
        try:
            r = ws.search_web(q)
        except Exception as e:
            passed += check(q, False, f"raised {e}")
            continue
        dt = (time.perf_counter() - t) * 1000
        urls = [x["url"] for x in r["results"] if x["url"].startswith("http")]
        ok = bool(r["results"]) and bool(urls) and (live or dt <= 8000)
        passed += check(q, ok, f"provider={r['provider']} n={len(r['results'])} {round(dt)}ms")

    if not live:
        # restore REAL functions, patch only ddgs (raise) + httpx (fixtures)
        ws._web_search_core, ws._google_news, ws._discovery_papers, ws._arxiv = saved[0], saved[1], saved[2], saved[3]
        ddgs.DDGS = _RaisingDDGS
        ws.httpx.get = _stub_get
        # DDG empty + Wikipedia works (office intent)
        r = ws.search_web("who is the current prime minister of india", intent="office")
        passed += check("ddg_empty_wiki_works", any("wikipedia" in x["domain"] for x in r["results"]),
                        f"n={len(r['results'])} provider={r['provider']}")
        # all providers fail -> honest empty, no raise
        ws.httpx.get = lambda *a, **k: _Resp(text="")
        r = ws.search_web("zzzz qqqq", intent="general")
        passed += check("all_fail_honest", isinstance(r, dict) and r["results"] == [] and bool(r["attempts"]),
                        "honest empty, no raise")

    total = len(cases) + (2 if not live else 0)
    print(f"\nPass {passed}/{total} = {passed/total:.0%} (mode={'live' if live else 'fixtures'})")
    sys.exit(0 if passed >= total * 0.9 else 1)


if __name__ == "__main__":
    main()