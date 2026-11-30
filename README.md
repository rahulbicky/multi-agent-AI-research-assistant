<div align="center">

# 🧠 Multi-Agent AI Research Assistant

**A production-oriented AI Research Intelligence Platform powered by LangGraph, FastAPI, React, FAISS RAG, and live academic/ecosystem discovery.**

[![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115.6-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![LangGraph](https://img.shields.io/badge/LangGraph-0.6.1-1C3C3C)](https://langchain-ai.github.io/langgraph/)
[![React](https://img.shields.io/badge/React-18.3-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-5.7-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Vite](https://img.shields.io/badge/Vite-6.0-646CFF?logo=vite&logoColor=white)](https://vitejs.dev/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

[Overview](#2-project-overview) • [Features](#4-key-features) • [Screenshots](#5-application-screenshots) • [Architecture](#6-system-architecture-diagram) • [Quick Start](#10-installation-instructions) • [API Docs](#14-api-documentation)

</div>

---

## Table of Contents

1. [Project Title & Tagline](#1-project-title--tagline)
2. [Project Overview](#2-project-overview)
3. [Problem Statement](#3-problem-statement)
4. [Key Features](#4-key-features)
5. [Application Screenshots](#5-application-screenshots)
6. [System Architecture Diagram](#6-system-architecture-diagram)
7. [LangGraph Multi-Agent Workflow](#7-langgraph-multi-agent-workflow)
8. [Technology Stack](#8-technology-stack)
9. [Project Folder Structure](#9-project-folder-structure)
10. [Installation Instructions](#10-installation-instructions)
11. [Environment Variables](#11-environment-variables)
12. [How to Run the Application](#12-how-to-run-the-application)
13. [Feature Explanations with Examples](#13-feature-explanations-with-examples)
14. [API Documentation](#14-api-documentation)
15. [Research Data Sources](#15-research-data-sources)
16. [Testing Instructions](#16-testing-instructions)
17. [Known Limitations](#17-known-limitations)
18. [Future Scope](#18-future-scope)
19. [License](#19-license)
20. [Author Information](#20-author-information)

---

## 1. Project Title & Tagline

**Multi-Agent AI Research Assistant** — *Multi-agent research orchestration, document RAG, structured paper analysis, and live AI ecosystem intelligence in a unified React + FastAPI workspace.*

---

## 2. Project Overview

The **Multi-Agent AI Research Assistant** combines a ChatGPT/Claude-style conversational interface with specialized research tooling. Under the hood, a **LangGraph** supervisor routes user requests across dedicated agents—**General**, **Research**, **Document RAG**, and **Coding**—backed by SQLite conversation checkpointing, per-thread **FAISS** vector stores, and a multi-stage **Deep Research** pipeline (`Planner → Collector → Synthesizer → Verifier`).

Alongside interactive chat, the platform includes:
- A **Research Workspace** with 8 structured research workflows (Deep Research, Paper Analysis, Paper Comparison, Research Gap Finder, Literature Review, Research Idea Generator, Methodology Analyzer, Research Report Generator).
- Live intelligence feeds across **arXiv**, **OpenAlex**, **Semantic Scholar**, **Hugging Face**, **GitHub**, AI news RSS feeds, and an **India AI Discovery** tracker.
- **Organization Intelligence** tracking labs and ecosystems (OpenAI, Anthropic, Google DeepMind, Meta AI, NVIDIA, Microsoft, Hugging Face, Sarvam AI, Krutrim, AI4Bharat, and more).
- A **Global Floating Chat** drawer and contextual **Ask AI / Ask Doubt** windows available across every page, plus **.MD / .PDF / .DOCX** report exports.

---

## 3. Problem Statement

Modern AI engineers, students, and researchers typically juggle disconnected tools to do everyday research work:
- General chatbots lack persistent document-grounded RAG, structured paper extraction, or verification against retrieved sources.
- Academic search portals return raw paper lists without methodology breakdowns, cross-paper comparisons, or explicit vs. inferred gap separation.
- Ecosystem tracking across arXiv preprints, open-source models, GitHub repositories, AI lab updates, and regional initiatives (such as IndiaAI) requires constant manual context switching.

This project unifies **conversational AI, grounded document QA, structured multi-agent research pipelines, and live AI ecosystem tracking** into a single full-stack platform.

---

## 4. Key Features

- **Supervisor-Routed Multi-Agent Chat**: Automatically routes queries to `general`, `research`, `rag`, or `coding` agents with SSE token/status streaming (`POST /api/chat/stream`), conversation persistence in SQLite, search, rename, delete, and file attachments.
- **Multi-Stage Deep Research Pipeline**: Plans sub-questions, queries live web/academic search and uploaded FAISS RAG documents, synthesizes cited findings, and runs a verification pass (`agents/deep_research.py`).
- **8 Structured Research Workspace Tools**: Deep Research, 18-point Paper Analysis, Paper Comparison matrix, Research Gap Finder, 11-section Literature Review, Research Idea Generator, Methodology Analyzer, and Research Report Generator.
- **Document & Multimodal RAG**: Upload `.pdf`, `.txt`, `.md`, `.csv`, `.xlsx`, `.docx`, and images; extracts text and indexes chunks into per-thread **FAISS** vector stores using `sentence-transformers` (`all-MiniLM-L6-v2` by default).
- **AI Intelligence Hub & Paper Analyzer**: Live aggregated feeds for research papers, AI news, Hugging Face trending models, and GitHub AI repositories, with one-click structured **Analyze** modal and **Ask AI** follow-ups.
- **India AI Discovery & Organization Intelligence**: Dedicated views for sovereign AI initiatives (IndiaAI Mission, Bhashini, AIKosh, Sarvam AI, Krutrim, AI4Bharat) and global AI labs with live updates, repositories, and models.
- **Global Floating Chat & Contextual Ask Doubt**: Persistent floating AI composer and slide-over **Ask AI** drawer that preserves page context (active paper, report, organization, or highlighted text) without losing your place.
- **Library, Projects & Multi-Format Export**: Save reports to Research Projects, browse activity history, and export reports as **Markdown (`.md`)**, **PDF (`.pdf`)**, or **Word (`.docx`)**.
- **Responsive UI with Light & Dark Themes**: Built with React 18, TypeScript, Tailwind CSS, Zustand, and Framer Motion.

---

## 5. Application Screenshots

All screenshots below are captured directly from the live React + FastAPI application (`http://localhost:5173`).

### Homepage & Universal AI Composer
![Homepage](docs/screenshots/homepage.png)

### Main AI Chat Interface (Streaming, Sidebar History & Routing)
![Main Chat Interface](docs/screenshots/chat-interface.png)

### Research Workspace (8 Specialized Multi-Agent Tools)
![Research Workspace](docs/screenshots/research-workspace.png)

### Deep Research Output & Verification
![Deep Research](docs/screenshots/deep-research.png)

### Paper Comparison Matrix (`BERT` vs `RoBERTa`)
![Paper Comparison](docs/screenshots/paper-comparison.png)

### AI Intelligence Hub (Papers, News, Models & Repositories)
![AI Intelligence Hub](docs/screenshots/ai-intelligence-hub.png)

### Structured Paper Analysis Modal
![Paper Analysis Modal](docs/screenshots/paper-analysis.png)

### India AI Discovery
![India AI Discovery](docs/screenshots/india-ai-discovery.png)

### Organization Intelligence Tracker
![Organization Intelligence](docs/screenshots/organizations-tracker.png)

### Global Floating Chat & Contextual Ask Doubt
| Global Floating Chat | Contextual Ask Doubt |
| :---: | :---: |
| ![Global Floating Chat](docs/screenshots/floating-chat.png) | ![Contextual Ask Doubt](docs/screenshots/contextual-doubt-window.png) |

### Dark Mode & Mobile Responsive Layout
| Dark Mode | Mobile Layout |
| :---: | :---: |
| ![Dark Mode](docs/screenshots/dark-mode.png) | ![Mobile Layout](docs/screenshots/mobile-layout.png) |

---

## 6. System Architecture Diagram

```mermaid
flowchart TB
    subgraph Client["React + Vite Frontend (web/ :5173)"]
        UI["Pages: Home, Chat, Workspace, Intelligence,\nIndia AI, Organizations, Library, History, Settings"]
        Overlay["Global Floating Chat & Contextual Ask Doubt Drawer"]
        Store["Zustand State + SSE Stream Client"]
        UI --- Overlay --> Store
    end

    subgraph API["FastAPI Backend (backend/ :8000)"]
        Routers["9 API Routers:\nsystem, chat, conversations, doubt,\nworkspace, discovery, india, library, organizations"]
        Export["Export Engine (.md / .pdf / .docx)"]
        Scheduler["Background Feed Collector\n(Papers 6h | News 2h | IndiaAI 4h)"]
    end

    subgraph Orchestration["LangGraph Multi-Agent Orchestration (core/graph.py)"]
        Sup["Supervisor Node\n(Query Classifier & Router)"]
        Gen["General Agent"]
        Res["Research Agent\n+ Synthesis Node"]
        RAG["RAG Agent"]
        Cod["Coding Agent"]
        DR["Deep Research Pipeline\n(Plan → Collect → Synthesize → Verify)"]
        Sup --> Gen & Res & RAG & Cod
    end

    subgraph Data["Tools, Storage & External Intelligence"]
        LLM["Groq LLM API\n(langchain-groq)"]
        FAISS["FAISS Vector Stores\n(HuggingFace Embeddings)"]
        SQLite["SQLite Checkpointer & App DB\n(chatbot.db)"]
        Search["DuckDuckGo Search + Trafilatura"]
        Sources["arXiv | OpenAlex | Semantic Scholar\nHugging Face | GitHub | RSS Feeds"]
    end

    Store -- "HTTP / SSE (/api/*)" --> Routers
    Routers --> Orchestration
    Routers --> Export
    Scheduler --> Sources
    Orchestration --> LLM
    Gen & Res & DR --> Search
    RAG & DR --> FAISS
    Routers & Orchestration --> SQLite
    Routers --> Sources
```

---

## 7. LangGraph Multi-Agent Workflow

Conversation execution in [`core/graph.py`](core/graph.py) uses a compiled `StateGraph(AgentState)` with SQLite checkpointing (`chatbot.db`):

```mermaid
flowchart LR
    START((START)) --> SUP["supervisor_node\n(classifies query, sets next_agent)"]
    SUP -->|"general"| GEN["general_node"]
    GEN <-->|"tool calls"| GTOOLS["general_tools"]
    GEN --> END1((END))

    SUP -->|"research"| RES["research_node"]
    RES <-->|"search / fetch tools"| RTOOLS["research_tools"]
    RES -->|"ready to answer"| RSYN["research_synthesis_node"]
    RSYN --> END2((END))

    SUP -->|"rag"| RAG["rag_node"]
    RAG <-->|"vector retrieve"| RAGTOOLS["rag_tools"]
    RAG --> END3((END))

    SUP -->|"coding"| COD["coding_node"]
    COD <-->|"coding tools"| CTOOLS["coding_tools"]
    COD --> END4((END))
```

In addition, **Deep Research** (`agents/deep_research.py`) runs a dedicated 4-step pipeline when invoked from `/workspace`:
1. **Planner**: Decomposes the topic into focused research sub-questions.
2. **Collector**: Gathers evidence across DuckDuckGo web/academic search and uploaded thread FAISS RAG documents.
3. **Synthesizer**: Produces a structured report with inline citations and trade-off analysis.
4. **Verifier**: Audits claims against retrieved sources to separate verified evidence from gaps.

---

## 8. Technology Stack

| Layer | Technologies |
| :--- | :--- |
| **Frontend** | React 18, TypeScript 5.7, Vite 6, Tailwind CSS 3.4, React Router 6, Zustand 5, Framer Motion 11, Lucide Icons, `react-markdown`, `remark-gfm`, `rehype-highlight` |
| **Backend API** | FastAPI 0.115.6, Uvicorn, `sse-starlette` (Server-Sent Events), Pydantic, `python-multipart` |
| **Agent Orchestration** | LangGraph 0.6.1, LangChain 0.3.27, `langgraph-checkpoint-sqlite`, `langchain-mcp-adapters` |
| **LLM & Embeddings** | Groq (`langchain-groq`), HuggingFace `sentence-transformers` (`all-MiniLM-L6-v2` default), `langchain-huggingface` |
| **RAG & Document Parsing** | `faiss-cpu`, `pypdf`, `python-docx`, `openpyxl`, `trafilatura` |
| **Search & Feeds** | `ddgs` (DuckDuckGo), `httpx`, `requests`, arXiv API, OpenAlex API, Semantic Scholar API, GitHub API, Hugging Face Hub API |
| **Exports & Storage** | SQLite (`chatbot.db`, `aiosqlite`), `reportlab` (PDF), `python-docx` (DOCX) |

---

## 9. Project Folder Structure

```text
multi-agent-AI-research-assistant/
├── agents/                     # Specialized LangGraph agents & pipelines
│   ├── coding_agent.py         # Coding & technical debugging agent
│   ├── deep_research.py        # 4-stage Plan → Collect → Synthesize → Verify pipeline
│   ├── general_agent.py        # General assistant + date/time/web tool use
│   ├── rag_agent.py            # Document-grounded FAISS retrieval agent
│   ├── research_agent.py       # Academic/web research + synthesis node
│   └── supervisor.py           # Query classifier & multi-agent router
├── backend/                    # FastAPI server & REST/SSE endpoints
│   ├── main.py                 # App entrypoint, CORS, routers, SPA serving
│   ├── deps.py                 # User/workspace dependency helpers
│   ├── schemas.py              # Pydantic request/response models
│   └── routers/                # chat, conversations, discovery, doubt, india, library, organizations, system, workspace
├── core/                       # Shared graph, state, persistence, RAG & intelligence services
│   ├── config.py               # Environment configuration & model settings
│   ├── context.py              # Thread/document context helpers
│   ├── discovery.py            # arXiv, OpenAlex, Semantic Scholar, HF, GitHub & RSS aggregators
│   ├── doubt.py                # Contextual Ask Doubt service
│   ├── export.py               # .md, .pdf (reportlab), and .docx generators
│   ├── graph.py                # Compiled LangGraph multi-agent workflow
│   ├── memory.py               # SQLite checkpointer & thread state management
│   ├── organizations.py        # AI organization profiles & live ecosystem updates
│   ├── research_store.py       # Saved reports, projects, papers & activity log
│   ├── state.py                # AgentState TypedDict definition
│   └── style.py                # Shared system prompt styling
├── tools/                      # Agent tools & background schedulers
│   ├── collector.py            # Scheduled background feed collector
│   ├── mcp_tools.py            # Optional MCP adapter loader
│   ├── tools.py                # Document ingestion, FAISS indexing & agent toolkits
│   └── web_search.py           # DuckDuckGo & web page extraction helpers
├── web/                        # React + TypeScript + Vite frontend
│   ├── package.json            # Frontend dependencies & scripts
│   ├── vite.config.ts          # Dev server (:5173) & /api proxy to :8000
│   └── src/
│       ├── pages/              # HomePage, ChatPage, WorkspacePage, IntelligencePage, IndiaPage, OrganizationsPage, LibraryPage, HistoryPage, SettingsPage
│       ├── components/         # chat/, common/, discovery/, layout/, ui/
│       ├── hooks/              # Custom React hooks
│       ├── lib/                # API client & helpers
│       └── store/              # Zustand state stores
├── tests/                      # Automated tests & search evaluation suite
│   ├── test_response_style.py  # Unit tests for response formatting & style
│   ├── eval_search.py          # Search evaluation runner
│   └── eval_set.yaml           # Evaluation query cases
├── docs/screenshots/           # Verified application screenshots for documentation
├── run_app.ps1                 # One-command Windows launcher (FastAPI + React/Vite)
├── stop_app.ps1                # Clean shutdown script for background processes
├── requirements.txt            # Python backend & AI dependencies
├── .env.example                # Environment variable template
└── LICENSE                     # MIT License
```

---

## 10. Installation Instructions

### Prerequisites
- **Python 3.11+**
- **Node.js 18+** and **npm**
- A **Groq API Key** ([console.groq.com](https://console.groq.com/))

### 1. Clone the Repository
```bash
git clone https://github.com/rahulbicky/multi-agent-AI-research-assistant.git
cd multi-agent-AI-research-assistant
```

### 2. Set Up the Python Virtual Environment
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 3. Install Frontend Dependencies
```powershell
cd web
npm install
cd ..
```

### 4. Configure Environment Variables
```powershell
Copy-Item .env.example .env
```
Edit `.env` and set your `GROQ_API_KEY`.

---

## 11. Environment Variables

Defined in [`.env.example`](.env.example):

| Variable | Required | Default / Description |
| :--- | :---: | :--- |
| `GROQ_API_KEY` | **Yes** | Your Groq API key used by `langchain-groq`. |
| `GROQ_MODEL` | No | Default: `openai/gpt-oss-20b`. |
| `GROQ_TEMPERATURE` | No | Default: `0.2`. |
| `GROQ_MAX_TOKENS` | No | Default: `1500`. |
| `EMBEDDING_MODEL` | No | Default: `sentence-transformers/all-MiniLM-L6-v2`. |
| `VECTOR_STORE_DIR` | No | Directory for per-thread FAISS indexes (`data/vector_stores`). |
| `SQLITE_DB_PATH` | No | SQLite database path (defaults to `chatbot.db`). |
| `CHUNK_SIZE` | No | Document chunk size (`1000`). |
| `CHUNK_OVERLAP` | No | Document chunk overlap (`200`). |
| `MAX_HISTORY_MESSAGES` | No | Trimmed conversation window (`20`). |
| `SEARCH_MAX_RESULTS` | No | Max web/academic search results per query (`5`). |
| `MCP_SERVER_URL` | No | Optional MCP server endpoint (`http://127.0.0.1:8000/mcp`). |
| `MCP_ENABLED` | No | Enable/disable MCP tool loading (`true` / `false`). |
| `GITHUB_TOKEN` | No | Optional GitHub PAT for higher API rate limits in discovery feeds. |
| `OPENALEX_EMAIL` | No | Optional polite-pool email for OpenAlex API requests. |
| `SEMANTIC_SCHOLAR_API_KEY` | No | Optional API key for Semantic Scholar higher rate limits. |

---

## 12. How to Run the Application

### Windows One-Command Launcher (Recommended)

Start both the FastAPI backend (`http://127.0.0.1:8000`) and React + Vite frontend (`http://localhost:5173`):

```powershell
.\run_app.ps1
```

Useful launcher flags:
- `.\run_app.ps1 -Detached` — Start both servers in the background and return the shell prompt.
- `.\run_app.ps1 -NoBrowser` — Start servers without automatically opening the browser.
- `.\stop_app.ps1` — Stop both background processes cleanly.

### Manual Startup (Two Terminals)

**Terminal 1 — FastAPI Backend:**
```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --reload
```

**Terminal 2 — React + Vite Frontend:**
```powershell
cd web
npm run dev
```

Access the app at **http://localhost:5173** and interactive Swagger API docs at **http://127.0.0.1:8000/docs**.

---

## 13. Feature Explanations with Examples

### 1. Universal AI Chat + Document RAG (`/chat`)
- **Example**: Upload a PDF paper or `.docx` report via the paperclip button, then ask *"Summarize the evaluation methodology and list any reported limitations."*
- The **Supervisor** detects active thread documents and routes to the **RAG Agent**, which queries the thread's FAISS index and responds with grounded citations.

### 2. Deep Research (`/workspace` → Deep Research)
- **Example**: Enter `"Agentic RAG with verification"` and click **Run & Save Report**.
- The **Deep Research** pipeline breaks the topic into sub-questions, pulls web/academic results, synthesizes a structured brief with trade-offs, runs verification, and saves the report to your **Research Library**.

### 3. Paper Comparison (`/workspace` → Paper Comparison)
- **Example**: Primary = `BERT`, Secondary = `RoBERTa`.
- Generates a structured comparison matrix covering Research Problem, Objectives, Methodology, Model Architecture, Datasets, Evaluation Metrics, Results, Limitations, and Research Progression.

### 4. AI Intelligence Hub & One-Click Paper Analysis (`/intelligence`)
- Browse live papers from arXiv, OpenAlex, and Semantic Scholar alongside trending Hugging Face models, GitHub repositories, and AI news.
- Click **Analyze** on any paper to inspect Problem, Methodology, Datasets, and Related Areas, or click **Ask AI** to open a contextual doubt drawer pre-loaded with that paper.

### 5. India AI Discovery & Organization Intelligence (`/india`, `/organizations`)
- Explore India's AI ecosystem (IndiaAI Mission, Bhashini, AIKosh, Sarvam AI, Krutrim, AI4Bharat) or inspect global AI labs with filtered news, papers, repositories, and models.

---

## 14. API Documentation

The FastAPI backend exposes interactive OpenAPI docs at **`/docs`** and mounts 9 modular routers under `/api`:

| Router Prefix | Key Endpoints | Purpose |
| :--- | :--- | :--- |
| `/api` | `GET /api/health`, `GET /api/ready`, `GET /api/system/status` | Health checks, model/backend status, system config |
| `/api/chat` | `POST /api/chat/stream`, `POST /api/chat/upload`, `GET /api/chat/documents` | SSE streaming multi-agent chat & FAISS document ingestion |
| `/api/conversations` | `GET /api/conversations`, `POST /api/conversations`, `GET/PATCH/DELETE /api/conversations/{id}` | Conversation CRUD, search & message history |
| `/api/doubt` | `POST /api/doubt/ask` | Contextual Ask Doubt with page/selection context |
| `/api/workspace` | `GET /api/workspace/tools`, `POST /api/workspace/run`, `/api/workspace/projects` | 8 research workflows + Research Projects CRUD |
| `/api/discovery` | `GET /api/discovery/feed`, `POST /api/discovery/analyze`, `POST /api/discovery/refresh` | Unified research feeds & structured paper analysis |
| `/api/india` | `GET /api/india/feed` | Curated + live India AI ecosystem feed |
| `/api/organizations` | `GET /api/organizations`, `GET /api/organizations/{id}` | Tracked AI labs, models, papers & repositories |
| `/api/library` | `GET /api/library/reports`, `GET /api/library/export/{id}` | Saved reports, activity history & `.md`/`.pdf`/`.docx` export |

---

## 15. Research Data Sources

Live discovery and research workflows integrate with the following public sources:
- **Academic Papers**: [arXiv API](https://export.arxiv.org/api/query), [OpenAlex API](https://api.openalex.org/works), [Semantic Scholar Graph API](https://api.semanticscholar.org/graph/v1/paper/search)
- **Models & Open Source**: [Hugging Face Hub API](https://huggingface.co/api/models), [GitHub Search API](https://api.github.com/search/repositories)
- **AI News & Blogs (RSS)**: TechCrunch AI, MIT Technology Review, OpenAI News, Google AI Blog, Hugging Face Blog, Google News AI search feed
- **Web Search & Extraction**: DuckDuckGo (`ddgs`) + `trafilatura`
- **India AI Ecosystem**: Official portal references including [indiaai.gov.in](https://indiaai.gov.in), [bhashini.gov.in](https://bhashini.gov.in), [meity.gov.in](https://www.meity.gov.in), [cdac.in](https://www.cdac.in), and [pib.gov.in](https://www.pib.gov.in)

---

## 16. Testing Instructions

### Backend Unit Tests
```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_response_style.py -v
```

### Search & Routing Evaluation
```powershell
.\.venv\Scripts\python.exe tests/eval_search.py
```

### Frontend TypeScript & Production Build Check
```powershell
cd web
npm run typecheck
npm run build
```

---

## 17. Known Limitations

- **Groq On-Demand Rate Limits**: Under the default Groq `openai/gpt-oss-20b` tier (`8,000 TPM`), heavy back-to-back Deep Research or multi-tool synthesis calls can occasionally trigger transient rate-limit or `tool_use_failed` errors.
- **External API Rate Limits**: Unauthenticated requests to GitHub, Semantic Scholar, or DuckDuckGo may be throttled under heavy refresh intervals; adding optional API tokens in `.env` improves reliability.
- **Single-User Local Persistence**: State is stored locally in `chatbot.db` (SQLite) and `data/vector_stores/` (FAISS) without multi-tenant authentication.

---

## 18. Future Scope

- Multi-provider LLM fallback (Groq + OpenAI / Anthropic / local Ollama) with automatic rate-limit failover.
- Multi-user authentication and cloud-backed vector storage (pgvector / Qdrant).
- Automated citation graph visualization and BibTeX library export.
- Streaming sub-step progress events inside the Research Workspace Deep Research view.

---

## 19. License

This project is licensed under the **MIT License** — see the [LICENSE](LICENSE) file for details.

---

## 20. Author Information

- **Author**: Rahul Kumar ([@rahulbicky](https://github.com/rahulbicky))
- **Repository**: [github.com/rahulbicky/multi-agent-AI-research-assistant](https://github.com/rahulbicky/multi-agent-AI-research-assistant)
