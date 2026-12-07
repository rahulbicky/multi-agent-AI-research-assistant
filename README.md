<div align="center">

# 🧠 Multi-Agent AI Research Assistant

**A production-hardened Multi-Agent AI Research Intelligence Platform with LangGraph orchestration, FAISS RAG, semantic claim verification, live academic/ecosystem feeds, FastAPI, and React.**

[![CI](https://github.com/rahulbicky/multi-agent-AI-research-assistant/actions/workflows/ci.yml/badge.svg)](https://github.com/rahulbicky/multi-agent-AI-research-assistant/actions/workflows/ci.yml)
[![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115.6-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![LangGraph](https://img.shields.io/badge/LangGraph-0.6.1-1C3C3C)](https://langchain-ai.github.io/langgraph/)
[![React](https://img.shields.io/badge/React-18.3-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-5.7-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

[Overview](#overview) • [Features](#complete-feature-list) • [Architecture](#system-architecture) • [Experiments](#actual-research-experiment-results) • [Screenshots](#application-screenshots) • [Quick Start](#installation--startup) • [Docs](#documentation-index)

</div>

---

## Documentation Index

- **[Architecture Guide](docs/ARCHITECTURE.md)** — System layers, LangGraph routing, collaborative execution, and persistence.
- **[API Documentation](docs/API_DOCUMENTATION.md)** — Full REST & SSE endpoint reference, auth headers, and rate limits.
- **[Research Methodology](docs/RESEARCH_METHODOLOGY.md)** — RAG pipeline, hybrid claim verification, and experimental setup.
- **[Deployment Guide](docs/DEPLOYMENT.md)** — Windows launcher, Docker/Compose, CI, and security hardening.
- **[Interview Guide](docs/INTERVIEW_GUIDE.md)** — Simple-English walkthrough of design choices, metrics, limitations, and Q&A.

---

## Overview

The **Multi-Agent AI Research Assistant** unifies a ChatGPT/Claude-style streaming interface with grounded document RAG, multi-agent research collaboration, claim-level hallucination prevention, and live AI ecosystem intelligence.

### Problem Statement & Proposed Solution
- **Problem:** General LLM chatbots lack persistent document grounding, often hallucinate statistics or citations, and force researchers to switch between separate tools for paper reading, literature comparison, coding, and AI news tracking.
- **Proposed Solution:** A LangGraph-orchestrated multi-agent architecture combining:
  1. **Lightweight fast-path routing** for simple queries and **parallel multi-agent collaboration** (`RAG + Research + Coding + Verifier`) for complex cross-domain queries.
  2. **Server-side isolated FAISS RAG** (`InjectedState` binding) with chunk deduplication, relevance filtering, and prompt-injection sanitization.
  3. **Hybrid neuro-symbolic verification** (`core/verification.py`) pairing LLM semantic claim classification with deterministic URL and numerical grounding checks.
  4. **Automatic Groq model fallback** (`openai/gpt-oss-20b` → `openai/gpt-oss-120b` → `qwen/qwen3.8-27b`) and sliding-window API rate limiting.

---

## Complete Feature List

- **Universal AI Chat (`/chat`):** SSE token/agent/tool streaming, mode selector (`auto`, `general`, `research`, `rag`, `coding`), stop generation (`AbortController` + per-user/thread backend stop flags), regenerate, inline edit, feedback, and `.md`/`.txt` export.
- **Multi-Agent Collaboration (`agents/collaborative_agent.py`):** Parallel RAG + Academic/Web Research + Coding specialists + Claim Verification for complex cross-domain prompts.
- **8-Tool Research Workspace (`/workspace`):** Deep Research (`Planner → Collector → Synthesizer → Verifier`), 18-point Paper Analysis, Paper Comparison, Research Gap Finder, Literature Review, Research Idea Generator, Methodology Analyzer, and Research Report Generator with `.md`/`.pdf`/`.docx` export.
- **Document & Multimodal RAG:** Upload PDF, DOCX, TXT, MD, CSV, XLSX, PPTX, code, ZIP archives, and images (Groq Vision + Tesseract OCR + metadata fallback) with 1 MiB streaming size enforcement.
- **Research Notebook & Library (`/library`, `/history`):** Save papers, bookmarks, structured reports, Research Projects, and standalone Research Notes with workspace-scoped ownership.
- **Research Notebook & Contextual Selection Toolbar (`/notebook`):** Dedicated sidebar-accessible Research Notebook with folders, tags, search, pinned notes, rich markdown split editor + auto-save, source/citation linking, AI note summarization & Q&A, `.md`/`.pdf`/`.docx` note export, plus a floating text-selection toolbar (`Ask Doubt`, `Explain Simply`, `Save to Notebook`, `Copy`) on AI responses.
- **Global Floating Chat & Contextual Ask Doubt:** Persistent bottom-right assistant and per-message `Ask Doubt` / `Ask AI` drawer (`backend/routers/doubt.py`) preserving active page/item/document context via non-blocking `iterate_in_threadpool` SSE.
- **AI Intelligence Hub, India AI & Organizations (`/intelligence`, `/india`, `/organizations`):** Live feeds from arXiv, OpenAlex, Semantic Scholar, Hugging Face, GitHub, AI RSS feeds, and IndiaAI ecosystem trackers with one-click Paper Analysis.
- **Security & Auth:** Optional Bearer HMAC-SHA256 authentication (`/api/auth/register`, `/login`, `/me`), PBKDF2-HMAC-SHA256 password hashing, workspace ownership enforcement, sliding-window rate limiting, and non-wildcard CORS defaults.

---

## Technology Stack

| Layer | Technologies |
| :--- | :--- |
| **Frontend** | React 18, TypeScript 5.7, Vite 6, Tailwind CSS 3.4, React Router 6, Zustand 5, Framer Motion 11, Lucide Icons, `react-markdown`, `remark-gfm`, `rehype-highlight` |
| **Backend** | FastAPI 0.115.6, Uvicorn, `sse-starlette`, Pydantic, `python-multipart` |
| **Orchestration & AI** | LangGraph 0.6.1, LangChain 0.3.27, `langgraph-checkpoint-sqlite`, `langchain-groq`, `langchain-huggingface`, `sentence-transformers/all-MiniLM-L6-v2` |
| **RAG, Search & Export** | `faiss-cpu`, `pypdf`, `python-docx`, `openpyxl`, `trafilatura`, `ddgs`, `reportlab`, SQLite (`WAL` + `RLock`) |

---

## System Architecture

```mermaid
flowchart TB
    subgraph Client["React + Vite Frontend (web/ :5173)"]
        UI["Pages: Home, Chat, Workspace, Intelligence,\nIndia AI, Organizations, Library, Notebook, History, Settings"]
        Overlay["FloatingChatWidget (Contextual + Ask Doubt)"]
        Store["Zustand + SSE Stream Client (AbortSignal)"]
        UI --- Overlay --> Store
    end

    subgraph API["FastAPI Backend (backend/ :8000)"]
        Sec["CORS + Rate Limiter (429) + Bearer/Token Auth"]
        Routers["10 Routers: auth, system, chat, conversations, doubt,\nworkspace, discovery, india, library, organizations"]
        Sec --> Routers
    end

    subgraph Orchestration["LangGraph & Verification (core/, agents/)"]
        Sup["Supervisor (Fast-Path + LLM Router)"]
        Agents["General | Research (+Synthesis) | RAG | Coding | Collaborative"]
        DR["Deep Research (Plan → Collect → Synthesize → Verify)"]
        Ver["core/verification.py\n(Claim Audit + URL/Number Grounding)"]
        LLM["core/llm.py (Groq Fallback Chain)"]
        Sup --> Agents --> LLM
        DR --> Ver --> LLM
    end

    subgraph Storage["Persistence & External Sources"]
        DB["SQLite (WAL + RLock): Checkpoints, Users, Library, Notes, Doubt"]
        FAISS["Per-(user, thread) FAISS Indexes"]
        Feeds["arXiv | OpenAlex | Semantic Scholar | HF | GitHub | DDG | RSS"]
    end

    Store -- "HTTP / SSE (/api/*)" --> Sec
    Routers --> Sup & DR
    Agents & DR --> FAISS & Feeds
    Routers & Orchestration --> DB
```

---

## Multi-Agent Workflow & RAG Architecture

- **Main Graph (`core/graph.py`):** `START → supervisor` routes simple greetings deterministically to `general`, single-domain queries to `general` / `research` / `rag` / `coding` (with `MAX_TOOL_LOOPS_PER_TURN = 3` and `recursion_limit = 12`), and cross-domain queries to `collaborative_node` (parallel RAG + Web/Papers + Coding + Verification).
- **Server-Side RAG Binding (`tools/tools.py`):** `rag_tool` uses LangGraph `InjectedState` + `InjectedToolArg` so `user_id` and `thread_id` are bound server-side and hidden from the LLM schema. `retrieve_relevant_passages()` deduplicates overlapping chunks, filters low-relevance hits (`max_distance=1.65`), and wraps text in `<evidence_data untrusted="true">` delimiters.

---

## Hallucination Prevention Methodology

Implemented in [`core/verification.py`](core/verification.py):
1. **Prompt-Injection Isolation:** `sanitize_untrusted_text()` neutralizes embedded directives before synthesis or verification.
2. **Non-Assertive Filtering:** `is_non_assertive_statement()` excludes disclaimers, negations, quotations, and rejected statistics from positive claim counts and numerical scanning.
3. **Hybrid Semantic + Deterministic Audit:** `verify_claims_against_evidence()` classifies claims (`Supported`, `Partially Supported`, `Contradicted`, `Insufficient Evidence`) and deterministically downgrades any claim containing ungrounded numbers or fabricated URLs.
4. **Targeted Revision & Assessment:** `prevent_hallucinations_in_report()` strips fabricated URLs, removes contradicted/unverified statistics, and appends a transparent **Evidence Support Assessment** (documented counts and ratios, never arbitrary confidence percentages).

---

## Actual Research Experiment Results

Measured live using `evals/phase3_eval.py --live` on `openai/gpt-oss-20b` (with automatic Groq fallback to `openai/gpt-oss-120b` observed live on `429` rate limits). Previous Phase 2 baselines are preserved in [`evals/results/phase2_results_baseline.json`](evals/results/phase2_results_baseline.json) and [`evals/results/phase2_results.json`](evals/results/phase2_results.json).

### Experiment A: Standard LLM (No RAG) vs. LLM + FAISS RAG (8 items)
| Metric | Standard (No RAG) | With FAISS RAG |
| :--- | :---: | :---: |
| **Avg Fact Recall** | `0.1250` | **`0.7500`** |
| **Avg Token F1** | `0.3317` | **`0.5303`** |
| **Avg Retrieval Relevance** | `0.0000` | **`0.6428`** |
| **Avg Latency (s)** | `1.0450` | `0.6702` |
| **Total Tokens** | `4628` | **`2367`** |

### Experiment B: Without Verification vs. With Semantic Verification (8 adversarial items)
| Metric | Without Verification | With Verification |
| :--- | :---: | :---: |
| **Avg Fact Recall** | `0.9375` | `0.8750` |
| **Hallucination Removal Rate** | `0.0000` | **`0.9375`** |
| **Avg Claim Support Rate** | `0.6250` | **`1.0000`** |
| **Avg Unsupported Claim Rate** | `0.3750` | **`0.0000`** |
| **Avg Citation Precision** | `0.7708` | **`1.0000`** |
| **Unsupported Numerical Claims** | `7` | **`0`** |
| **Avg Latency (s)** | `5.7076` | `12.0458` |

### Experiment C: Single-Agent vs. Multi-Agent Collaborative Research (3 cross-domain items)
| Metric | Single-Agent | Multi-Agent Collaborative |
| :--- | :---: | :---: |
| **Avg Doc Fact Recall** | `0.1667` | **`1.0000`** |
| **Code Fulfillment Rate** | `1.0000` | `1.0000` |
| **Citation Presence Rate** | `0.0000` | **`1.0000`** |
| **Avg Latency (s)** | `10.8133` | `53.1019` |
| **Total LLM Calls** | `3` | `9` |

| Experiment A | Experiment B | Experiment C |
| :---: | :---: | :---: |
| ![Experiment A](evals/results/experiment_a_phase3.svg) | ![Experiment B](evals/results/experiment_b_phase3.svg) | ![Experiment C](evals/results/experiment_c_phase3.svg) |

---

## Application Screenshots

### Homepage & Universal AI Composer
![Homepage](docs/screenshots/homepage.png)

### Main AI Chat Interface
![Main Chat Interface](docs/screenshots/chat-interface.png)

### Research Workspace & Deep Research
| Research Workspace | Deep Research |
| :---: | :---: |
| ![Research Workspace](docs/screenshots/research-workspace.png) | ![Deep Research](docs/screenshots/deep-research.png) |

### Paper Comparison & Paper Analysis
| Paper Comparison | Paper Analysis Modal |
| :---: | :---: |
| ![Paper Comparison](docs/screenshots/paper-comparison.png) | ![Paper Analysis Modal](docs/screenshots/paper-analysis.png) |

### AI Intelligence Hub, India AI & Organizations
| AI Intelligence Hub | India AI Discovery | Organizations |
| :---: | :---: | :---: |
| ![AI Intelligence Hub](docs/screenshots/ai-intelligence-hub.png) | ![India AI Discovery](docs/screenshots/india-ai-discovery.png) | ![Organizations](docs/screenshots/organizations-tracker.png) |

### Research Notebook
![Research Notebook](docs/screenshots/research-notebook.png)

### Floating Chat, Contextual Ask Doubt, Dark Mode & Mobile
| Global Floating Chat | Contextual Ask Doubt | Dark Mode | Mobile Layout |
| :---: | :---: | :---: | :---: |
| ![Global Floating Chat](docs/screenshots/floating-chat.png) | ![Contextual Ask Doubt](docs/screenshots/contextual-doubt-window.png) | ![Dark Mode](docs/screenshots/dark-mode.png) | ![Mobile Layout](docs/screenshots/mobile-layout.png) |

---

## Installation & Startup

### 1. Local Windows One-Command Startup (Recommended)
```powershell
git clone https://github.com/rahulbicky/multi-agent-AI-research-assistant.git
cd multi-agent-AI-research-assistant
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
cd web && npm install && cd ..
Copy-Item .env.example .env   # Add GROQ_API_KEY
.\run_app.ps1                 # Stop anytime with .\stop_app.ps1
```

### 2. Docker Compose
```bash
cp .env.example .env          # Add GROQ_API_KEY and AUTH_SECRET
docker compose up --build
```
Access the React UI at `http://localhost:5173` (dev) or `http://localhost:8000` (Docker / production SPA).

---

## Research Contribution & Limitations

- **Contribution:** Demonstrates a reproducible, low-cost multi-agent research platform with server-side `InjectedState` RAG isolation, neuro-symbolic claim verification (blocking LLM self-rubber-stamping on ungrounded numbers/URLs), and automatic Groq model fallback.
- **Measured Limitations:** Collaborative multi-agent execution increases latency (`10.8s → 53.1s` under Groq `8,000 TPM` limits), strict revision trimmed 1 valid keyword in Experiment B (`0.9375 → 0.8750`), and 1 injected phrase remained in Experiment B (`0.9375` removal rate).

---

## License & Author

- **License:** [MIT License](LICENSE)
- **Author:** Rahul Kumar ([@rahulbicky](https://github.com/rahulbicky))
