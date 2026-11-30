"""
scripts/benchmark.py
====================
Measure API latency + time-to-first-token (TTFT) for the split architecture.

Run with the API up (python run.py, or uvicorn backend.main:app):
    python scripts/benchmark.py

Reports: health, per-endpoint p50/p95, and TTFT for greeting / web / RAG.
Writes scripts/benchmark_results.json.
"""

from __future__ import annotations

import json
import os
import statistics
import time
from pathlib import Path

import httpx

BASE = os.getenv("API_URL", "http://127.0.0.1:8000/api").rstrip("/")
TOKEN = os.getenv("INTERNAL_TOKEN")
HEADERS = {"X-Internal-Token": TOKEN} if TOKEN else {}
ENDPOINTS = ["/health", "/conversations", "/system/stats", "/library/reports", "/discovery/categories"]
N = 20


def pct(vals, p):
    if not vals:
        return 0.0
    vals = sorted(vals)
    k = max(0, min(len(vals) - 1, int(round((p / 100) * (len(vals) - 1)))))
    return vals[k]


def bench_endpoint(client, path):
    times = []
    for _ in range(N):
        t = time.perf_counter()
        try:
            client.get(path, timeout=30)
        except Exception:
            pass
        times.append((time.perf_counter() - t) * 1000)
    return {"p50_ms": round(pct(times, 50), 1), "p95_ms": round(pct(times, 95), 1)}


def ttft(client, message):
    t = time.perf_counter()
    first = None
    evt = None
    try:
        with client.stream("POST", f"{BASE}/chat/stream", json={"thread_id": "bench", "message": message, "mode": "auto"}, headers={**HEADERS, "Accept": "text/event-stream"}, timeout=60) as r:
            for line in r.iter_lines():
                if line.startswith("event:"):
                    evt = line[len("event:"):].strip()
                elif line.startswith("data:") and evt == "token":
                    first = (time.perf_counter() - t) * 1000
                    break
    except Exception as e:
        return {"ttft_ms": None, "error": str(e)[:80]}
    return {"ttft_ms": round(first, 1) if first else None}


def main():
    client = httpx.Client(base_url=BASE, headers=HEADERS, timeout=30)
    results = {"endpoints": {}, "ttft": {}}
    for ep in ENDPOINTS:
        results["endpoints"][ep] = bench_endpoint(client, ep)
    results["ttft"]["greeting"] = ttft(client, "hi")
    results["ttft"]["web"] = ttft(client, "latest AI news today")
    results["ttft"]["rag"] = ttft(client, "summarize the uploaded document")
    out = Path(__file__).parent / "benchmark_results.json"
    out.write_text(json.dumps(results, indent=2))
    print(json.dumps(results, indent=2))
    print(f"\nSaved -> {out}")


if __name__ == "__main__":
    main()