<div align="center">

# Multi-Agent AI Research Assistant

### A LangGraph-powered assistant that routes every question to a specialist agent for web research, document analysis, coding, and context-aware conversation.

*Supervisor routing · Groq LPU · FAISS RAG · DuckDuckGo · Streamlit*

[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://python.org)
[![LangGraph](https://img.shields.io/badge/LangGraph-0.6.1-FF6B35?style=for-the-badge&logo=graphql&logoColor=white)](https://langchain-ai.github.io/langgraph/)
[![Groq](https://img.shields.io/badge/Groq-LPU%20Inference-F55036?style=for-the-badge&logo=groq&logoColor=white)](https://groq.com)
[![Streamlit](https://img.shields.io/badge/Streamlit-1.47.1-FF4B4B?style=for-the-badge&logo=streamlit&logoColor=white)](https://streamlit.io)
[![FAISS](https://img.shields.io/badge/FAISS-Vector%20Search-0064E1?style=for-the-badge&logo=meta&logoColor=white)](https://github.com/facebookresearch/faiss)
[![SQLite](https://img.shields.io/badge/SQLite-Persistence-003B57?style=for-the-badge&logo=sqlite&logoColor=white)](https://sqlite.org)
[![License: MIT](https://img.shields.io/badge/License-MIT-22C55E?style=for-the-badge)](LICENSE)

</div>

---

## Overview

**Multi-Agent AI Research Assistant** is a full-stack AI application that does more than chat. Instead of sending every query to a single model, a **Supervisor Agent** classifies each request and routes it to the right specialist — a **Research Agent** for live web information, a **RAG Agent** for uploaded documents, a **Coding Agent** for programming tasks, or a **General Agent** for open conversation.

**The problem it solves:** a single LLM is asked to be good at everything and ends up generic — it hallucinates on current events, cannot answer questions about your files, and loses its train of thought when you ask follow-ups.

**Why multi-agent helps here:** each specialist has its own system prompt, tools, and temperature, so answers are grounded in real evidence (web results, retrieved document passages) rather than raw model memory. A dedicated **Contextual Doubt Window** lets you clarify any response in an isolated side panel without derailing the main conversation.

---

## Screenshots

> Captured from the live app running at `http://localhost:8501`.

| | |
|:---|:---|
| **Discovery Homepage** — live AI highlights and real database stats | **Research Workspace** — 8 multi-agent research workflows |
| ![Homepage](assets/homepage.png) | ![Research Workspace](assets/research-workspace.png) |
| **Document Analysis (RAG)** — answers grounded in an uploaded file, with citations | **Contextual Doubt Window** — isolated clarification panel |
| ![Document Analysis](assets/document-analysis.png) | ![Contextual Doubt](assets/contextual-doubt.png) |

---

## Key Features

- **Multi-Agent Architecture** — a LangGraph `StateGraph` with one supervisor and four specialist nodes.
- **Supervisor Agent** — LLM-based routing (`temperature=0`) into `research · rag · coding · general`, with graceful fallback.
- **Research Agent** — mandatory DuckDuckGo web search plus a dedicated synthesis pass that produces cited answers.
- **RAG Agent** — FAISS retrieval over uploaded PDF/DOCX/TXT/Markdown files, citing source filename and page.
- **Coding Agent** — code generation, debugging, and review with a calculator tool for arithmetic checks.
- **General Agent** — everyday conversation with optional web search, calculator, and MCP tools.
- **Contextual Doubt Window** — a separate side panel (67 / 33 split) anchored to a specific AI response, backed by its own SQLite tables.
- **Document Analysis** — multi-format ingestion with SHA-256 duplicate detection and per-user, per-thread FAISS indexes.
- **Web Search** — free, key-less DuckDuckGo results with structured, citable sources.
- **Conversation History** — persistent, date-grouped threads with rename, delete, search, and export.

---

## System Architecture

![System Architecture](assets/architecture.png)

The user interacts with a Streamlit frontend, which forwards each message to the LangGraph **Supervisor**. The supervisor routes to one of four specialists; each may call its own tools (web search, calculator, stock, FAISS retrieval, MCP) and return a response to the UI. The **Contextual Doubt Window** runs as a separate path through `core/doubt.py`, and all conversation state is checkpointed to **SQLite** while document embeddings persist in **FAISS**.

---

## Agent Workflow

1. The user sends a message from the Streamlit chat.
2. The **Supervisor Agent** reads the latest message (plus recent context for follow-ups) and classifies it into one of four routes.
3. LangGraph's conditional edge dispatches to the matching specialist node.
4. The specialist reasons, calls tools if needed, and streams a response back to the UI.
5. The exchange is checkpointed to SQLite, so the conversation survives reloads.

```
User → Streamlit → Supervisor ─┬─ research → Research Tools → Synthesis → Response
                               ├─ rag      → RAG Tools (FAISS) → Response
                               ├─ coding   → Calculator → Response
                               └─ general  → Search / Calc / MCP → Response
```

---

## Technology Stack

| Category | Technology |
|:---|:---|
| **Programming Language** | Python 3.10+ |
| **Frontend** | Streamlit 1.47.1 |
| **Agent Framework** | LangGraph 0.6.1 · LangChain 0.3.27 |
| **LLM** | Groq LPU (`openai/gpt-oss-20b` via `langchain-groq`) |
| **Embeddings** | `sentence-transformers/all-MiniLM-L6-v2` (local, no API key) |
| **Vector Database** | FAISS (`faiss-cpu`), persisted per user and thread |
| **Database** | SQLite (`chatbot.db`) via `langgraph-checkpoint-sqlite` |
| **External Tools & APIs** | DuckDuckGo (`ddgs`), Alpha Vantage (stocks), MCP servers, Semantic Scholar (optional) |

---

## Installation & Setup

**Prerequisites:** Python 3.10+, pip, and a free [Groq API key](https://console.groq.com).

```bash
# 1. Clone
git clone https://github.com/rahulbicky/multi-agent-AI-research-assistant.git
cd multi-agent-AI-research-assistant

# 2. Virtual environment
python -m venv .venv
# Windows:  .\.venv\Scripts\Activate.ps1
# macOS/Linux:  source .venv/bin/activate

# 3. Install dependencies
pip install --upgrade pip
pip install -r requirements.txt

# 4. Configure environment variables
cp .env.example .env        # Windows: Copy-Item .env.example .env
#   Then edit .env and set your key:
#   GROQ_API_KEY=your_key_here

# 5. Run
python run.py               # equivalent to: streamlit run frontend/app.py
```

Open **http://localhost:8501**. The embedding model (~90 MB) downloads automatically on first run and is cached locally.

> **Never commit `.env`.** It is gitignored, along with `chatbot.db` and `data/`. All secrets are read from environment variables via `core/config.py`.

---

## Future Improvements

- **Select-to-Ask** — highlight text in a response to open a pre-filled doubt.
- **Hybrid retrieval** — combine BM25 keyword search with FAISS for better recall.
- **Reranking** — a cross-encoder to improve passage relevance before generation.
- **User authentication** — for persistent multi-user deployments.

---

<div align="center">

Built with **LangGraph** · **Groq** · **FAISS** · **Streamlit**

[MIT License](LICENSE) — © 2026 Rahul Kumar

</div>