# Interview Guide — Multi-Agent AI Research Assistant

## 1. 30-Second Elevator Pitch
"I built a full-stack Multi-Agent AI Research Assistant using LangGraph, FastAPI, React, and FAISS. Unlike a standard single-prompt chatbot, it routes simple queries on a fast path and coordinates parallel RAG, Web/Academic Research, and Coding specialists for complex queries, then runs a hybrid neuro-symbolic verifier to catch fabricated URLs and ungrounded numbers."

## 2. Technical Architecture in Simple English
- **Frontend:** React 18 + TypeScript + Tailwind CSS with Zustand state and real-time Server-Sent Events (SSE) streaming.
- **Backend:** FastAPI with 10 modular routers, SQLite (`WAL` + `RLock` for thread safety), per-user/thread FAISS vector stores, HMAC-SHA256 Bearer authentication, and sliding-window rate limiting.
- **Orchestration:** LangGraph `StateGraph` with a Supervisor router (`general`, `research`, `rag`, `coding`, `collaborative`) and bounded tool loops (`MAX_TOOL_LOOPS_PER_TURN = 3`).
- **Model Resilience:** Automatic Groq model fallback (`openai/gpt-oss-20b` → `openai/gpt-oss-120b` → `qwen/qwen3.8-27b`) on `429` rate limits or tool-call errors.

## 3. Key Research Contribution & Measured Results
- **Contribution:** Separating *LLM semantic judgment* from *deterministic verification* (URL membership + numerical grounding + disclaimer/quotation filtering) so an LLM verifier cannot rubber-stamp hallucinated numbers or fake citations.
- **Measured Results (Live Groq `openai/gpt-oss-20b`):**
  - **RAG vs. No-RAG (8 items):** Fact Recall improved `0.125 → 0.750`; tokens dropped `4,628 → 2,367`.
  - **Verification vs. Unverified (8 items):** Citation Precision `0.771 → 1.000`, Hallucination Removal `0.000 → 0.938`, Unsupported Numerical Claims `7 → 0`.
  - **Multi-Agent vs. Single-Agent (3 items):** Document Fact Recall `0.167 → 1.000`, Citation Presence `0.000 → 1.000`.

## 4. Honest Limitations to Mention in Interviews
- Multi-stage verification and multi-agent collaboration increase latency (`10.8s → 53.1s` in Experiment C under Groq's `8,000 TPM` tier).
- Strict hallucination editing occasionally trims a valid keyword alongside an unverified claim (Experiment B Fact Recall `0.9375 → 0.8750`).
- Local SQLite + disk FAISS targets single-node deployment; horizontal multi-worker scaling would migrate to PostgreSQL + `pgvector`.

## 5. Common Interview Questions & Answers
- **Q: How do you prevent one user from accessing another user's uploaded PDFs via prompt injection?**
  *A:* `rag_tool` binds `user_id` and `thread_id` server-side using LangGraph `InjectedState` and `InjectedToolArg`. Those fields are completely hidden from the LLM's tool schema, so prompt injections cannot alter the target FAISS index.
- **Q: Why not rely purely on an LLM-as-a-Judge for hallucination checks?**
  *A:* LLMs can still miss subtle numerical fabrications or treat disclaimers as asserted facts. Combining LLM semantic classification with deterministic URL and number checks—and filtering out disclaimers/quotations—makes verification auditable and predictable.
- **Q: How did you handle Groq rate limits (`429`)?**
  *A:* I built `core/llm.py` (`FallbackChatModel`) to catch `429`/`tool_use_failed` errors and automatically fall back across compatible Groq models (`gpt-oss-20b` → `gpt-oss-120b` → `qwen3.8-27b`), verified live during Experiment C.
