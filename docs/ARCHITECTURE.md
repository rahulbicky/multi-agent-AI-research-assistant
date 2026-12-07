# System Architecture

## 1. High-Level Layers
The application separates presentation, API orchestration, agent reasoning, and persistence:

1. **Frontend (`web/src/`):** React 18 + TypeScript + Vite SPA using Zustand stores (`useUI`, `useFloatingChat`), React Router (`10` pages under `AppShell`, including `/notebook` Research Notebook), a contextual `SelectionToolbar` + `SaveToNoteDialog` on AI responses, and an `AbortController`-aware SSE streaming hook (`useChatEngine.ts`).
2. **API Layer (`backend/`):** FastAPI server (`backend/main.py`) with CORS, sliding-window rate limiting (`_rate_limit_middleware`), optional `X-Internal-Token` verification (`hmac.compare_digest`), Bearer token auth (`backend/deps.py`, `backend/routers/auth.py`), and 10 modular routers.
3. **Agent Orchestration (`core/graph.py`, `agents/`):**
   - **Main Chat Graph:** `supervisor_node` routes trivial greetings via deterministic fast-path (`general`), single-domain queries to `general`, `research`, `rag`, or `coding`, and cross-domain queries to `collaborative_node`.
   - **Bounded Execution:** `_agent_tools_condition` enforces `MAX_TOOL_LOOPS_PER_TURN = 3`, and `make_config()` sets `recursion_limit = settings.max_agent_steps` (`12`).
   - **Deep Research Graph (`agents/deep_research.py`):** 4-stage sequential `StateGraph` (`planner → collector → synthesizer → verifier`).
4. **LLM & Fallback Layer (`core/llm.py`):** `FallbackChatModel` wraps `ChatGroq` with automatic fallback across compatible Groq models (`openai/gpt-oss-20b` → `openai/gpt-oss-120b` → `qwen/qwen3.8-27b`).
5. **Storage & Feeds (`core/memory.py`, `core/research_store.py`, `tools/tools.py`):**
   - **SQLite (`chatbot.db`):** Thread-safe `RLock` + `WAL` mode + `15s` timeout across `core/memory.py`, `core/research_store.py`, and `core/auth.py`.
   - **FAISS (`data/vector_stores/<user>/<thread>/`):** Per-user, per-thread vector indexes with symlink/path-confinement checks.
