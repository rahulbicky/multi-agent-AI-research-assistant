<div align="center">

# Multi-Agent AI Research Assistant

### An Agentic AI Research Intelligence Platform powered by LangGraph, FastAPI, React, Groq LPU, and FAISS

*Multi-Agent Routing · Deep Research Verification · Document & Image RAG · Global Floating Assistant · Contextual Ask Doubt · Live Academic, Global News, IndiaAI & Organization Intelligence*

[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://python.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688?style=for-the-badge&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com)
[![React](https://img.shields.io/badge/React-18%20%2B%20Vite-61DAFB?style=for-the-badge&logo=react&logoColor=black)](https://react.dev)
[![LangGraph](https://img.shields.io/badge/LangGraph-0.6.1-FF6B35?style=for-the-badge&logo=graphql&logoColor=white)](https://langchain-ai.github.io/langgraph/)
[![Groq](https://img.shields.io/badge/Groq-LPU%20Inference-F55036?style=for-the-badge&logo=groq&logoColor=white)](https://groq.com)
[![FAISS](https://img.shields.io/badge/FAISS-Vector%20Search-0064E1?style=for-the-badge&logo=meta&logoColor=white)](https://github.com/facebookresearch/faiss)
[![SQLite](https://img.shields.io/badge/SQLite-Persistence-003B57?style=for-the-badge&logo=sqlite&logoColor=white)](https://sqlite.org)
[![License: MIT](https://img.shields.io/badge/License-MIT-22C55E?style=for-the-badge)](LICENSE)

</div>

---

## Overview & Problem Statement

Standard single-prompt AI chatbots struggle with real research workflows: they hallucinate on current events, cannot query private multi-format documents with page citations, lose context when users ask follow-up clarifications, and lack structured research pipelines.

**Multi-Agent AI Research Assistant** solves this by combining:
1. **Intelligent LangGraph Supervisor Routing** across four specialized agents (**General**, **Research**, **RAG**, **Coding**) with live web-search fallback and source attribution.
2. **4-Stage Multi-Agent Deep Research Pipeline** (**Planner → Academic/Web/RAG Collector → Critical Synthesizer → Verification Agent**) that audits claims against retrieved sources.
3. **Global Floating Contextual Assistant + Independent Ask Doubt Window** available on every page, allowing users to clarify any AI response, paper, news story, or report without mutating the main conversation.
4. **Automated Research Intelligence Feeds** covering **arXiv / OpenAlex / Semantic Scholar** papers, **Global AI News** (Official vs. Media), **India AI Discovery** (IndiaAI Mission, MeitY, PIB, BHASHINI), and **15 Tracked Organizations** (NASA, ISRO, ESA, OpenAI, Google DeepMind, Anthropic, NVIDIA, Microsoft Research, Meta AI, MIT, Stanford, CMU, Oxford, IISc, IITs).

---

## Screenshots

> Captured directly from the live **React + Vite + FastAPI** application in Headless Chrome.

| | |
|:---|:---|
| **Homepage (Light Mode)** — Central composer, suggested prompts & workspace shortcuts | **Dark Mode** — Deep charcoal & violet theme with full contrast |
| ![Homepage](docs/screenshots/homepage.png) | ![Dark Mode](docs/screenshots/dark-mode.png) |
| **Main Universal Chat** — Streaming, AgentMode pills, Copy/Regenerate/Feedback & History | **Ask Doubt (Floating Window)** — Isolated clarification preserving the original answer |
| ![Main Chat](docs/screenshots/chat-interface.png) | ![Ask Doubt](docs/screenshots/contextual-doubt-window.png) |
| **Research Workspace** — Research Projects + 8 multi-agent workflows + PDF/MD export | **AI Intelligence Hub** — Papers (10+ categories), Global News, Models & Repos |
| ![Research Workspace](docs/screenshots/research-workspace.png) | ![AI Intelligence Hub](docs/screenshots/ai-intelligence-hub.png) |
| **India AI Discovery** — Official government schemes & floating contextual assistant | **Organization Intelligence** — 15 labs, space agencies & universities |
| ![India AI Discovery](docs/screenshots/india-ai-discovery.png) | ![Organizations Tracker](docs/screenshots/organizations-tracker.png) |
| **Global Floating Chat (Homepage)** — Persistent bottom-right page-aware assistant | **Mobile Responsive Layout** — Slide-out drawer & adaptive composer |
| ![Floating Chat](docs/screenshots/floating-chat.png) | ![Mobile Layout](docs/screenshots/mobile-layout.png) |

---

## Architecture Diagram

```mermaid
flowchart LR
    UI["React 18 + Vite + Tailwind SPA<br/>(Home, Chat, Workspace, Hub, IndiaAI, Orgs, Library, History)"]
    FC["Global Floating Chat & Ask Doubt<br/>(PageContextInfo + Isolated FAISS)"]
    API["FastAPI Backend (:8000)<br/>SSE Streaming · REST Routers · CORS/GZip"]

    subgraph LG["LangGraph Multi-Agent Orchestration"]
        SUP["Supervisor Router<br/>(Auto / Mode Override)"]
        GEN["General Agent<br/>(Web Search + Calc)"]
        RES["Research Agent<br/>(Multi-Provider Search + Synthesis)"]
        RAG["RAG Agent<br/>(FAISS Page-Cited Retrieval)"]
        COD["Coding Agent<br/>(Code Gen + Debug)"]
        DR["Deep Research Pipeline<br/>Planner -> Collector -> Synthesizer -> Verifier"]
    end

    STORE["SQLite (chatbot.db)<br/>Checkpoints · Threads · Doubt · Projects · Reports · Feeds"]
    FAISS["FAISS Vector Stores<br/>data/vector_stores/{user_id}/{thread_id}"]
    EXT["External APIs & Feeds<br/>Groq LPU · DuckDuckGo · arXiv · OpenAlex · Semantic Scholar · RSS"]

    UI <-->|"/api/* (SSE + JSON)"| API
    FC <-->|"/api/doubt/*"| API
    API --> SUP
    API --> DR
    SUP --> GEN & RES & RAG & COD
    GEN & RES & DR --> EXT
    RAG & DR --> FAISS
    API <--> STORE
```

---

## Multi-Agent Workflow

1. **Universal Chat (`core/graph.py`)**:
   - The **Supervisor** (`agents/supervisor.py`) honors explicit `AgentMode` overrides (`auto | general | research | rag | coding`) or classifies the query using recent conversation context and thread document availability.
   - **General Agent** handles knowledge, math (`calculator`), and quick factual lookups via `duckduckgo_search` with graceful fallback.
   - **Research Agent** executes multi-provider web search (`tools/web_search.py`: DuckDuckGo → Google News RSS → Wikipedia → optional Tavily) and synthesizes cited answers.
   - **RAG Agent** retrieves top-k passages from per-user, per-thread FAISS indexes (`tools/tools.py`) with filename and page citations.
   - **Coding Agent** handles code generation, debugging, and complexity analysis.
2. **Deep Research Pipeline (`agents/deep_research.py`)**:
   - `planner_node` → `collector_node` (parallel arXiv/OpenAlex, Web Search, and optional FAISS RAG) → `synthesizer_node` → `verifier_node` (validates URLs against retrieved sources and appends a Verification Audit).

---

## Key Features

- **ChatGPT / Claude-Style Interface**: Persistent collapsible sidebar with search, date-grouped threads (`Today`, `Yesterday`, `Previous 7 Days`, `Older`), **Pin/Unpin**, Rename, Delete, and Light/Dark themes.
- **Global Floating Chat & Ask Doubt**: Fixed bottom-right assistant on every page that reads `PageContextInfo` (active paper, news item, IndiaAI scheme, organization, or report) and supports **Ask Doubt** without modifying the original AI answer.
- **8 Research Workspace Workflows + Projects**: Deep Research, 18-point Paper Analysis, Multi-Paper Comparison, Research Gap Finder, Literature Review (APA/IEEE), Research Idea Generator, Methodology Analyzer, and Report Generator with **PDF / Markdown / DOCX** export (`core/export.py`).
- **Document & Image Intelligence**: Upload PDF, DOCX, TXT, MD, CSV, XLSX, PPTX, PY, IPYNB, JSON, ZIP, and PNG/JPG/WEBP images into isolated FAISS stores (with optional Groq Vision / Tesseract OCR fallback and honest metadata reporting when unavailable).
- **Automated Intelligence Feeds**: Background scheduler (`tools/collector.py`) refreshes Papers (6h), Global AI News (2h), India AI Updates (4h), and 15 Organizations (6h) into SQLite + JSON cache.

---

## Technology Stack

| Layer | Technologies |
|---|---|
| **Frontend** | React 18, TypeScript, Vite 6, Tailwind CSS, Zustand, Framer Motion, Lucide React, ReactMarkdown, highlight.js |
| **Backend** | FastAPI, Uvicorn, SSE-Starlette, Pydantic v2 |
| **Multi-Agent & LLM** | LangGraph, LangChain Core, Groq LPU (`langchain-groq`), `openai/gpt-oss-20b` |
| **RAG & Storage** | FAISS (`faiss-cpu`), HuggingFace `sentence-transformers/all-MiniLM-L6-v2`, SQLite (`chatbot.db`) |
| **Data Collectors** | arXiv API, OpenAlex API, Semantic Scholar API, DuckDuckGo (`ddgs`), RSS (`TechCrunch`, `MIT TR`, `OpenAI`, `DeepMind`, `NVIDIA`, `Hugging Face`, `Google News`, `PIB/IndiaAI`) |
| **Legacy UI (Preserved)** | Streamlit (`frontend/app.py`) |

---

## Project Structure

```text
multi-agent-AI-research-assistant/
├── run_app.ps1                  # One-command Windows PowerShell launcher (FastAPI + React/Vite)
├── stop_app.ps1                 # Safe shutdown script for launcher-started PIDs
├── run.py                       # Legacy Streamlit + FastAPI launcher (:8501)
├── agents/                      # LangGraph supervisor, specialist agents & deep_research.py
├── backend/
│   ├── main.py                  # FastAPI entry point + static SPA serving (web/dist)
│   ├── schemas.py               # Pydantic request/response models
│   └── routers/                 # chat, conversations, doubt, workspace, discovery, india, organizations, library, system
├── core/                        # config, state, graph, memory, context, doubt, discovery, organizations, research_store, export
├── tools/                       # tools.py (FAISS RAG, docs, images, calc, stock), web_search.py, collector.py, mcp_tools.py
├── web/                         # React + Vite + Tailwind frontend (src/pages, components, hooks, store, lib)
├── frontend/                    # Preserved legacy Streamlit UI
├── docs/screenshots/            # Verified UI screenshots
└── tests/                       # Pytest & evaluation tests
```

---

## Installation & Quick Start (Windows PowerShell)

### Prerequisites
- Python 3.10+
- Node.js 18+ & npm
- A free [Groq API Key](https://console.groq.com)

### 1. First-Time Setup

```powershell
# Clone repository
git clone https://github.com/rahulbicky/multi-agent-AI-research-assistant.git
cd multi-agent-AI-research-assistant

# Python virtual environment & backend dependencies
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

# Frontend dependencies
cd web
npm install
cd ..

# Environment configuration
Copy-Item .env.example .env
# Edit .env and set GROQ_API_KEY=your_key_here
```

### 2. One-Command Startup (`.\run_app.ps1`)

```powershell
.\run_app.ps1
```

- Starts **FastAPI** at `http://127.0.0.1:8000` (Swagger docs at `http://127.0.0.1:8000/docs`)
- Starts **React + Vite** at `http://localhost:5173` (proxying `/api` → `:8000`)
- Waits for health checks and opens the browser automatically
- Press `Ctrl+C` (or run `.\stop_app.ps1` when launched with `.\run_app.ps1 -Detached`) to stop safely.

*(Legacy Streamlit UI remains available via `python run.py` on port `8501`.)*

---

## Environment Variables

| Variable | Required | Default | Purpose |
|---|---|---|---|
| `GROQ_API_KEY` | Yes | `""` | Groq API key for LLM inference |
| `GROQ_MODEL` | No | `openai/gpt-oss-20b` | Default Groq chat/agent model |
| `GROQ_VISION_MODEL` | No | `""` | Optional vision-capable Groq model for image analysis |
| `TAVILY_API_KEY` | No | `""` | Optional Tavily fallback for web search |
| `SEMANTIC_SCHOLAR_API_KEY` | No | `""` | Optional higher rate limits for Semantic Scholar |
| `ALPHAVANTAGE_API_KEY` | No | `""` | Optional stock price tool |
| `DB_PATH` | No | `chatbot.db` | SQLite database path |
| `VECTOR_STORE_DIR` | No | `data/vector_stores` | Isolated FAISS index directory |

---

## API Overview

- **Chat & Streaming**: `POST /api/chat/stream`, `POST /api/chat/regenerate`, `POST /api/chat/edit`, `POST /api/chat/stop`, `POST /api/chat/feedback`
- **Conversations**: `GET /api/conversations`, `GET /api/conversations/{thread_id}/messages`, `POST /api/conversations/{thread_id}/rename`, `DELETE /api/conversations/{thread_id}`, `GET /api/conversations/{thread_id}/export`
- **Floating Chat & Ask Doubt**: `POST /api/doubt/answer`, `POST /api/doubt/contextual`, `GET /api/doubt/{thread_id}/{message_index}`, `DELETE /api/doubt/{thread_id}/{message_index}`
- **Workspace & Projects**: `GET /api/workspace/tools`, `POST /api/workspace/run`, `GET/POST /api/workspace/projects`, `PATCH/DELETE /api/workspace/projects/{project_id}`
- **Discovery & Organizations**: `GET /api/discovery/papers`, `GET /api/discovery/news`, `GET /api/discovery/models`, `GET /api/discovery/github`, `POST /api/discovery/analyze`, `GET /api/india/ecosystem`, `GET /api/india/updates`, `GET /api/organizations`, `GET /api/organizations/{org_id}`, `POST /api/organizations/refresh`
- **Library & Export**: `GET/POST /api/library/items`, `GET /api/library/reports`, `GET /api/library/reports/{report_id}/export?fmt=md|pdf|docx`, `POST /api/library/documents/upload`
- **Health**: `GET /api/health`, `GET /api/ready`

---

## Known Limitations & Future Scope

- **Image Understanding**: Requires a vision-capable model enabled on `GROQ_API_KEY` (`GROQ_VISION_MODEL`) or local Tesseract OCR (`pytesseract`); otherwise only image metadata is extracted.
- **Groq On-Demand TPM**: Rapid consecutive multi-source research queries on the free-tier `8,000 TPM` limit can trigger transient `429` retry delays.
- **Background Scheduler**: The in-process collector thread runs while FastAPI is alive; production deployments should also schedule `python -m tools.collector --once` via cron/Task Scheduler.
- **Future Scope**: Multi-user OAuth authentication, live BibTeX import/export, and dedicated WebSocket/Redis pub-sub for distributed background workers.
