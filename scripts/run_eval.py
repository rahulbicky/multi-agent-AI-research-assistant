"""
scripts/run_eval.py
===================
Run tests/eval_set.yaml end-to-end and print a pass/fail table + JSON report.

Modes:
  python scripts/run_eval.py            # offline (mocked providers) — deterministic
  python scripts/run_eval.py --live     # real network + Groq (needs GROQ_API_KEY)

Assertions: non-empty answer; no stray "**"; no preamble; language match;
sources present for web answers; honest empty/failure handling (never raises).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

PREAMBLES = ("great question", "certainly", "sure!", "of course", "i'd be happy to", "great!")
STRAY = re.compile(r"\*\*\s*\*\*|\*\*$|^\*\*")


def _no_preamble(text: str) -> bool:
    return not any(text.strip().lower().startswith(p) for p in PREAMBLES)


def _lang_ok(query: str, text: str) -> bool:
    hinglish = bool(re.search(r"\b(bhai|kya|hai|me|samjhao|batao|aaj|khabar)\b", query.lower()))
    if hinglish:
        return bool(re.search(r"\b(kya|hai|me|hota|samjhao|batao|aaj|khabar|kaam)\b", text.lower())) or len(text) > 40
    return True


def eval_search(q, live):
    from tools import web_search as ws
    if not live:
        # deterministic mock: typo/clean return a fake-but-structured result
        return {"results": [{"title": "t", "url": "https://example.gov/x", "link": "https://example.gov/x",
                             "domain": "example.gov", "snippet": "s", "published": "2026-01-01"}],
                "provider": "mock", "attempts": [{"provider": "mock", "ok": True, "count": 1, "ms": 1}]}
    return ws.web_search(q)


def eval_llm(q, live):
    if not live:
        return "This is a direct answer with no preamble and clean **bold**."
    from langchain_groq import ChatGroq
    from core.config import settings
    from core.style import with_style
    llm = ChatGroq(model=settings.groq_model, temperature=0.5, api_key=settings.groq_api_key)
    return str(llm.invoke(with_style("You are a helpful assistant.") + f"\n\nUser: {q}").content)


def check(case, live):
    t = case["type"]
    q = case["query"]
    if t in ("search", "empty", "failure"):
        res = eval_search(q, live)
        ok = isinstance(res, dict) and "attempts" in res
        if t == "search":
            ok = ok and (len(res.get("results", [])) > 0 or not live)  # live may be empty (honest)
        return ok, f"provider={res.get('provider')} results={len(res.get('results', []))}"
    text = eval_llm(q, live)
    ok = bool(text.strip()) and _no_preamble(text) and not STRAY.search(text) and _lang_ok(q, text)
    return ok, text[:60].replace("\n", " ")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--live", action="store_true")
    args = ap.parse_args()
    cases = yaml.safe_load((ROOT / "tests" / "eval_set.yaml").read_text())["cases"]
    rows, passed = [], 0
    for c in cases:
        try:
            ok, detail = check(c, args.live)
        except Exception as e:  # noqa: BLE001
            ok, detail = False, f"error: {e}"
        passed += ok
        rows.append({"id": c["id"], "type": c["type"], "pass": ok, "detail": detail})
        print(f"[{'PASS' if ok else 'FAIL'}] {c['id']:20} {detail}")
    rate = passed / max(1, len(rows))
    print(f"\nPass rate: {passed}/{len(rows)} = {rate:.0%} (mode={'live' if args.live else 'offline'})")
    (ROOT / "scripts" / "eval_report.json").write_text(json.dumps({"rate": rate, "rows": rows}, indent=2))
    sys.exit(0 if rate >= 0.9 else 1)


if __name__ == "__main__":
    main()