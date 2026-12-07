# Research Methodology & Experimental Evaluation

## 1. RAG Retrieval Design (`tools/tools.py`)
- Documents are chunked with `RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=200)` and embedded locally via `sentence-transformers/all-MiniLM-L6-v2` into per-`(user_id, thread_id)` FAISS indexes.
- `retrieve_relevant_passages()` queries `similarity_search_with_score(k*2)`, deduplicates identical/overlapping chunks, filters noisy matches (`max_distance=1.65`), and binds `user_id`/`thread_id` server-side via LangGraph `InjectedState`.

## 2. Hybrid Hallucination Prevention (`core/verification.py`)
1. **Untrusted Data Isolation:** `sanitize_untrusted_text()` neutralizes prompt-injection directives and wraps passages in `<evidence_data untrusted="true">`.
2. **Non-Assertive Statement Filtering:** `is_non_assertive_statement()` excludes disclaimers, negations, direct quotations, and rejected statistics from asserted-claim and numerical-grounding counts.
3. **Cross-Checked Claim Audit:** `verify_claims_against_evidence()` combines LLM semantic classification (`Supported`, `Partially Supported`, `Contradicted`, `Insufficient Evidence`) with deterministic URL checks (`verify_citations()`) and numerical checks (`check_numerical_grounding()`).
4. **Revision & Transparent Reporting:** `prevent_hallucinations_in_report()` strips fabricated URLs, removes contradicted/unverified statistics, and appends documented claim counts without arbitrary confidence percentages.

## 3. Reproducible Benchmarks (`evals/phase3_eval.py`)
All experiments used identical `openai/gpt-oss-20b` settings (`temperature=0` for QA/verification, `0.2` for synthesis) on independent datasets (`evals/phase2_dataset.json`, `evals/phase3_dataset.json`):
- **Experiment A (8 items):** FAISS RAG raised Avg Fact Recall from `0.1250` to `0.7500` and reduced total tokens from `4628` to `2367`.
- **Experiment B (8 adversarial items):** Verification raised Citation Precision (`0.7708 → 1.0000`), Hallucination Removal Rate (`0.0000 → 0.9375`), and reduced Unsupported Numerical Claims (`7 → 0`), at higher latency (`5.71s → 12.05s`) and a slight Fact Recall dip (`0.9375 → 0.8750`).
- **Experiment C (3 cross-domain items):** Multi-agent collaboration raised Doc Fact Recall from `0.1667` to `1.0000` and Citation Presence from `0.0000` to `1.0000`, at higher latency (`10.81s → 53.10s`) and LLM calls (`3 → 9`).
