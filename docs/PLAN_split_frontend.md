# Plan — React + FastAPI frontend (P0)

## Reality check
- A React 18 + TS + Tailwind + Vite SPA (`web/`) and a FastAPI backend (`backend/`)
  already exist and build/run. This is the non-competing path; we extend it, not
  create a second frontend.
- No browser/Playwright tool is available in this environment → screenshots and
  visual parity must be verified by the user with Playwright.

## Reusable backend (do not rewrite)
core/graph.py, agents/*, tools/web_search.py, tools/tools.py (ingest/FAISS),
core/memory.py (checkpointer, threads, titles, feedback, doubt), core/doubt.py,
core/export.py, core/research_store.py, core/discovery.py, core/config.py.

## Phases
- P0 (this): plan + `scripts/claim_history.py` (done).
- P1 backend: identity cookie, threads, chat SSE (agent_step/token/sources/done/error),
  Stop, documents+jobs, settings. Most exists in `backend/routers/*`.
- P2 shell: tokens, Light/Dark, sidebar (grouped history, search, ⋮), header, routing.
- P3 chat: streaming, markdown, actions, sources, edit/regenerate, composer, right rail.
- P4 docs/actions/export/notifications. P5 other pages + scoped chats. P6 perf/QA.

## Identity fix
`frontend/app.py` now uses a 1-year `uid` cookie / `LOCAL_SINGLE_USER`; `claim_history.py`
reattaches orphans. Backend should switch to a signed httpOnly cookie.

## Verification available here
`npm run typecheck`/`build` (web), `backend` import + `/api/health`, `AppTest`,
`tests/eval_search.py`. Browser/axe pending user run.