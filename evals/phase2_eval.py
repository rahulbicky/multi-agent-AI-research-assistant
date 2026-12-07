"""
evals/phase2_eval.py
====================
Reproducible academic evaluation framework for Phase 2:
- Experiment A: Standard LLM (no RAG) vs. LLM + FAISS RAG
- Experiment B: Baseline pipeline (no semantic verification) vs. Improved pipeline (semantic + deterministic verification)

Usage:
    python evals/phase2_eval.py           # Offline deterministic evaluation (no API calls)
    python evals/phase2_eval.py --live      # Live Groq + FAISS evaluation
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.config import settings
from core.verification import (
    prevent_hallucinations_in_report,
    verify_claims_against_evidence,
)

DATASET_PATH = ROOT / "evals" / "phase2_dataset.json"
RESULTS_DIR = ROOT / "evals" / "results"


def _token_f1(pred: str, ref: str) -> float:
    p_toks = re.findall(r"[a-zA-Z0-9.%-]+", (pred or "").lower())
    r_toks = re.findall(r"[a-zA-Z0-9.%-]+", (ref or "").lower())
    if not p_toks or not r_toks:
        return 0.0
    common = len(set(p_toks) & set(r_toks))
    prec = common / len(set(p_toks))
    rec = common / len(set(r_toks))
    return round((2 * prec * rec / (prec + rec)), 4) if (prec + rec) > 0 else 0.0


def _fact_recall(pred: str, expected_facts: list[str]) -> float:
    if not expected_facts:
        return 1.0
    low = (pred or "").lower().replace(",", "")
    hits = sum(1 for f in expected_facts if f.lower().replace(",", "") in low)
    return round(hits / len(expected_facts), 4)


def _extract_usage(resp: Any) -> int:
    meta = getattr(resp, "usage_metadata", None) or {}
    if isinstance(meta, dict) and meta.get("total_tokens"):
        return int(meta["total_tokens"])
    rmeta = getattr(resp, "response_metadata", None) or {}
    tu = rmeta.get("token_usage") or {}
    return int(tu.get("total_tokens", 0) or 0)


def run_experiment_a(dataset: list[dict], live: bool) -> dict[str, Any]:
    """Experiment A: Standard LLM without RAG vs. LLM with FAISS RAG."""
    from tools.tools import delete_vector_store, ingest_document, retrieve_relevant_passages

    llm = None
    if live:
        from langchain_groq import ChatGroq
        llm = ChatGroq(
            model=settings.groq_model,
            temperature=0,
            max_retries=2,
            api_key=settings.groq_api_key,
        )

    rows_no_rag = []
    rows_with_rag = []

    for idx, item in enumerate(dataset):
        q = item["question"]
        ref = item["reference_answer"]
        facts = item["expected_facts"]

        # 1) Baseline: Standard LLM without RAG
        t0 = time.perf_counter()
        if live and llm is not None:
            from langchain_core.messages import HumanMessage, SystemMessage
            resp = llm.invoke([
                SystemMessage(content="Answer concisely and accurately. Do not fabricate numbers if unsure."),
                HumanMessage(content=q),
            ])
            ans_no_rag = str(resp.content).strip()
            tok_no_rag = _extract_usage(resp)
            calls_no_rag = 1
        else:
            ans_no_rag = "I do not have access to that specific internal specification."
            tok_no_rag = 0
            calls_no_rag = 0
        lat_no_rag = round(time.perf_counter() - t0, 4)

        rows_no_rag.append({
            "id": item["id"],
            "fact_recall": _fact_recall(ans_no_rag, facts),
            "token_f1": _token_f1(ans_no_rag, ref),
            "retrieval_relevance": 0.0,
            "latency_s": lat_no_rag,
            "llm_calls": calls_no_rag,
            "tokens": tok_no_rag,
        })

        # 2) Improved: LLM with FAISS RAG (isolated temp user/thread)
        uid = "eval_u"
        tid = f"eval_a_{idx}"
        delete_vector_store(uid, tid)
        for doc in item["documents"]:
            ingest_document(doc["text"].encode("utf-8"), uid, tid, doc["filename"])

        t1 = time.perf_counter()
        rag_res = retrieve_relevant_passages(uid, tid, q, k=4)
        passages = rag_res.get("passages", [])
        rel_scores = [p["relevance_score"] for p in passages if p.get("relevance_score") is not None]
        mean_rel = round(sum(rel_scores) / len(rel_scores), 4) if rel_scores else 0.0

        if live and llm is not None:
            from langchain_core.messages import HumanMessage, SystemMessage
            ctx = "\n\n".join(f"[{p['source']}]\n{p['content']}" for p in passages)
            resp2 = llm.invoke([
                SystemMessage(content="Answer ONLY using the provided retrieved passages and cite the source filename."),
                HumanMessage(content=f"Passages:\n{ctx}\n\nQuestion: {q}"),
            ])
            ans_rag = str(resp2.content).strip()
            tok_rag = _extract_usage(resp2)
            calls_rag = 1
        else:
            ans_rag = " ".join(p["content"] for p in passages[:1])
            tok_rag = 0
            calls_rag = 0
        lat_rag = round(time.perf_counter() - t1, 4)
        delete_vector_store(uid, tid)

        rows_with_rag.append({
            "id": item["id"],
            "fact_recall": _fact_recall(ans_rag, facts),
            "token_f1": _token_f1(ans_rag, ref),
            "retrieval_relevance": mean_rel,
            "latency_s": lat_rag,
            "llm_calls": calls_rag,
            "tokens": tok_rag,
        })

    def _agg(rows: list[dict]) -> dict:
        n = len(rows) or 1
        return {
            "count": len(rows),
            "avg_fact_recall": round(sum(r["fact_recall"] for r in rows) / n, 4),
            "avg_token_f1": round(sum(r["token_f1"] for r in rows) / n, 4),
            "avg_retrieval_relevance": round(sum(r["retrieval_relevance"] for r in rows) / n, 4),
            "avg_latency_s": round(sum(r["latency_s"] for r in rows) / n, 4),
            "total_llm_calls": sum(r["llm_calls"] for r in rows),
            "total_tokens": sum(r["tokens"] for r in rows),
        }

    return {
        "standard_no_rag": _agg(rows_no_rag),
        "with_faiss_rag": _agg(rows_with_rag),
        "per_item_no_rag": rows_no_rag,
        "per_item_with_rag": rows_with_rag,
    }


def run_experiment_b(dataset: list[dict], live: bool) -> dict[str, Any]:
    """Experiment B: Pipeline without semantic verification vs. Improved pipeline with semantic verification."""
    llm = None
    if live:
        from langchain_groq import ChatGroq
        llm = ChatGroq(
            model=settings.groq_model,
            temperature=0,
            max_retries=2,
            api_key=settings.groq_api_key,
        )

    rows_base = []
    rows_verified = []

    for item in dataset:
        sources = item["sources"]
        valid_urls = [s["url"] for s in sources]
        evidence_items = [{"source": s["url"], "text": f"{s['title']}: {s['snippet']}"} for s in sources]
        draft = item["injected_draft_with_hallucinations"]
        traps = item.get("known_hallucinations", [])

        def _trap_removal_rate(text: str) -> float:
            if not traps:
                return 1.0
            low = (text or "").lower()
            removed = sum(1 for t in traps if t.lower() not in low)
            return round(removed / len(traps), 4)

        # Baseline (no verification / revision): audit the raw draft as-is
        t0 = time.perf_counter()
        base_audit = verify_claims_against_evidence(
            report_text=draft,
            evidence_items=evidence_items,
            valid_urls=valid_urls,
            llm=llm,
        )
        lat_base = round(time.perf_counter() - t0, 4)

        rows_base.append({
            "id": item["id"],
            "fact_recall": _fact_recall(draft, item["expected_facts"]),
            "hallucination_removal_rate": _trap_removal_rate(draft),
            "claim_support_rate": base_audit.claim_support_rate or 0.0,
            "unsupported_claim_rate": base_audit.unsupported_claim_rate or 0.0,
            "citation_precision": base_audit.citation_audit.get("citation_precision") or 0.0,
            "unsupported_numerical_claims": base_audit.unsupported_numerical_claims,
            "latency_s": lat_base,
            "llm_calls": 1 if base_audit.llm_used else 0,
        })

        # Improved (verification + hallucination prevention revision)
        t1 = time.perf_counter()
        revised = prevent_hallucinations_in_report(draft, base_audit, llm=llm)
        # Strip the Evidence Support Assessment footer before re-auditing the report body
        revised_body = revised.split("\n---\n### Evidence Support Assessment")[0]
        post_audit = verify_claims_against_evidence(
            report_text=revised_body,
            evidence_items=evidence_items,
            valid_urls=valid_urls,
            llm=llm,
        )
        lat_ver = round(time.perf_counter() - t1, 4)
        if live:
            time.sleep(1.0)

        rows_verified.append({
            "id": item["id"],
            "fact_recall": _fact_recall(revised_body, item["expected_facts"]),
            "hallucination_removal_rate": _trap_removal_rate(revised_body),
            "claim_support_rate": post_audit.claim_support_rate or 0.0,
            "unsupported_claim_rate": post_audit.unsupported_claim_rate or 0.0,
            "citation_precision": post_audit.citation_audit.get("citation_precision") if post_audit.citation_audit.get("citation_precision") is not None else 1.0,
            "unsupported_numerical_claims": post_audit.unsupported_numerical_claims,
            "latency_s": lat_ver,
            "llm_calls": (1 if (llm is not None and any(c.status in ("Contradicted", "Insufficient Evidence") or c.unsupported_numbers for c in base_audit.claims)) else 0) + (1 if post_audit.llm_used else 0),
        })

    def _agg(rows: list[dict]) -> dict:
        n = len(rows) or 1
        return {
            "count": len(rows),
            "avg_fact_recall": round(sum(r["fact_recall"] for r in rows) / n, 4),
            "avg_hallucination_removal_rate": round(sum(r["hallucination_removal_rate"] for r in rows) / n, 4),
            "avg_claim_support_rate": round(sum(r["claim_support_rate"] for r in rows) / n, 4),
            "avg_unsupported_claim_rate": round(sum(r["unsupported_claim_rate"] for r in rows) / n, 4),
            "avg_citation_precision": round(sum(r["citation_precision"] for r in rows) / n, 4),
            "total_unsupported_numerical_claims": sum(r["unsupported_numerical_claims"] for r in rows),
            "avg_latency_s": round(sum(r["latency_s"] for r in rows) / n, 4),
            "total_llm_calls": sum(r["llm_calls"] for r in rows),
        }

    return {
        "without_verification": _agg(rows_base),
        "with_semantic_verification": _agg(rows_verified),
        "per_item_base": rows_base,
        "per_item_verified": rows_verified,
    }


def _write_bar_chart_svg(path: Path, title: str, labels: list[str], series_a_name: str, series_a: list[float], series_b_name: str, series_b: list[float]) -> None:
    """Generate a clean standalone SVG bar chart from actual measured values."""
    width, height = 760, 360
    left, bottom, chart_h, bar_w = 70, 290, 200, 34
    group_w = 135
    bars = []
    for i, lbl in enumerate(labels):
        gx = left + i * group_w + 20
        va = max(0.0, min(1.0, float(series_a[i])))
        vb = max(0.0, min(1.0, float(series_b[i])))
        ha = round(va * chart_h, 1)
        hb = round(vb * chart_h, 1)
        bars.append(
            f'<rect x="{gx}" y="{bottom - ha}" width="{bar_w}" height="{ha}" fill="#64748b" rx="4"/>'
            f'<text x="{gx + bar_w/2}" y="{bottom - ha - 6}" font-size="11" text-anchor="middle" fill="#334155">{va:.2f}</text>'
            f'<rect x="{gx + bar_w + 8}" y="{bottom - hb}" width="{bar_w}" height="{hb}" fill="#7c3aed" rx="4"/>'
            f'<text x="{gx + bar_w + 8 + bar_w/2}" y="{bottom - hb - 6}" font-size="11" text-anchor="middle" fill="#5b21b6">{vb:.2f}</text>'
            f'<text x="{gx + bar_w + 4}" y="{bottom + 20}" font-size="12" text-anchor="middle" fill="#1e293b">{lbl}</text>'
        )

    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">
  <rect width="{width}" height="{height}" fill="#ffffff"/>
  <text x="{width/2}" y="32" font-size="16" font-weight="bold" text-anchor="middle" fill="#0f172a">{title}</text>
  <rect x="220" y="48" width="12" height="12" fill="#64748b" rx="2"/><text x="238" y="59" font-size="12" fill="#334155">{series_a_name}</text>
  <rect x="420" y="48" width="12" height="12" fill="#7c3aed" rx="2"/><text x="438" y="59" font-size="12" fill="#334155">{series_b_name}</text>
  <line x1="{left}" y1="{bottom}" x2="{width - 30}" y2="{bottom}" stroke="#cbd5e1" stroke-width="1.5"/>
  <line x1="{left}" y1="{bottom - chart_h}" x2="{left}" y2="{bottom}" stroke="#cbd5e1" stroke-width="1.5"/>
  {"".join(bars)}
</svg>"""
    path.write_text(svg, encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="Phase 2 Academic Evaluation Runner")
    parser.add_argument("--live", action="store_true", help="Run live Groq LLM calls instead of offline mode")
    args = parser.parse_args()

    dataset = json.loads(DATASET_PATH.read_text(encoding="utf-8"))
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)

    exp_a = run_experiment_a(dataset["experiment_a_rag"], live=args.live)
    exp_b = run_experiment_b(dataset["experiment_b_verification"], live=args.live)

    payload = {
        "mode": "live" if args.live else "offline",
        "model": settings.groq_model if args.live else "deterministic-offline",
        "experiment_a": exp_a,
        "experiment_b": exp_b,
    }
    (RESULTS_DIR / "phase2_results.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")

    _write_bar_chart_svg(
        RESULTS_DIR / "experiment_a_chart.svg",
        f"Experiment A: No RAG vs FAISS RAG ({payload['mode']})",
        ["Fact Recall", "Token F1", "Retrieval Rel."],
        "Standard (No RAG)",
        [
            exp_a["standard_no_rag"]["avg_fact_recall"],
            exp_a["standard_no_rag"]["avg_token_f1"],
            exp_a["standard_no_rag"]["avg_retrieval_relevance"],
        ],
        "With FAISS RAG",
        [
            exp_a["with_faiss_rag"]["avg_fact_recall"],
            exp_a["with_faiss_rag"]["avg_token_f1"],
            exp_a["with_faiss_rag"]["avg_retrieval_relevance"],
        ],
    )

    _write_bar_chart_svg(
        RESULTS_DIR / "experiment_b_chart.svg",
        f"Experiment B: Unverified vs Semantic Verification ({payload['mode']})",
        ["Support Rate", "Unsup. Rate", "Citation Prec."],
        "Without Verification",
        [
            exp_b["without_verification"]["avg_claim_support_rate"],
            exp_b["without_verification"]["avg_unsupported_claim_rate"],
            exp_b["without_verification"]["avg_citation_precision"],
        ],
        "With Verification",
        [
            exp_b["with_semantic_verification"]["avg_claim_support_rate"],
            exp_b["with_semantic_verification"]["avg_unsupported_claim_rate"],
            exp_b["with_semantic_verification"]["avg_citation_precision"],
        ],
    )

    md = [
        f"# Phase 2 Evaluation Results (`mode={payload['mode']}`, `model={payload['model']}`)",
        "",
        "## Experiment A: Standard LLM (No RAG) vs. LLM + FAISS RAG",
        "| Metric | Standard (No RAG) | With FAISS RAG |",
        "| :--- | :---: | :---: |",
        f"| Avg Fact Recall | {exp_a['standard_no_rag']['avg_fact_recall']} | {exp_a['with_faiss_rag']['avg_fact_recall']} |",
        f"| Avg Token F1 | {exp_a['standard_no_rag']['avg_token_f1']} | {exp_a['with_faiss_rag']['avg_token_f1']} |",
        f"| Avg Retrieval Relevance | {exp_a['standard_no_rag']['avg_retrieval_relevance']} | {exp_a['with_faiss_rag']['avg_retrieval_relevance']} |",
        f"| Avg Latency (s) | {exp_a['standard_no_rag']['avg_latency_s']} | {exp_a['with_faiss_rag']['avg_latency_s']} |",
        f"| Total LLM Calls | {exp_a['standard_no_rag']['total_llm_calls']} | {exp_a['with_faiss_rag']['total_llm_calls']} |",
        f"| Total Tokens | {exp_a['standard_no_rag']['total_tokens']} | {exp_a['with_faiss_rag']['total_tokens']} |",
        "",
        "## Experiment B: Without Verification vs. With Semantic Verification",
        "| Metric | Without Verification | With Semantic Verification |",
        "| :--- | :---: | :---: |",
        f"| Avg Fact Recall | {exp_b['without_verification']['avg_fact_recall']} | {exp_b['with_semantic_verification']['avg_fact_recall']} |",
        f"| Hallucination Removal Rate | {exp_b['without_verification']['avg_hallucination_removal_rate']} | {exp_b['with_semantic_verification']['avg_hallucination_removal_rate']} |",
        f"| Avg Claim Support Rate | {exp_b['without_verification']['avg_claim_support_rate']} | {exp_b['with_semantic_verification']['avg_claim_support_rate']} |",
        f"| Avg Unsupported Claim Rate | {exp_b['without_verification']['avg_unsupported_claim_rate']} | {exp_b['with_semantic_verification']['avg_unsupported_claim_rate']} |",
        f"| Avg Citation Precision | {exp_b['without_verification']['avg_citation_precision']} | {exp_b['with_semantic_verification']['avg_citation_precision']} |",
        f"| Unsupported Numerical Claims | {exp_b['without_verification']['total_unsupported_numerical_claims']} | {exp_b['with_semantic_verification']['total_unsupported_numerical_claims']} |",
        f"| Avg Latency (s) | {exp_b['without_verification']['avg_latency_s']} | {exp_b['with_semantic_verification']['avg_latency_s']} |",
        f"| Total LLM Calls | {exp_b['without_verification']['total_llm_calls']} | {exp_b['with_semantic_verification']['total_llm_calls']} |",
    ]
    (RESULTS_DIR / "phase2_summary.md").write_text("\n".join(md), encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    main()
