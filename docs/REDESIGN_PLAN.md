# AI Chat Redesign — Implementation Plan

Goal: premium purple "AI research workspace" chat (Claude/Perplexity/NotebookLM feel)
on the existing Streamlit + LangGraph app, both themes, no feature regressions, no fake data.

## Constraints / compromises (Streamlit reality)
- No pixel-perfect free layout: use `st.container(key=...)` CSS hooks, `st.tabs`, `st.dialog`,
  `st.popover`, and templated `st.markdown(unsafe_allow_html=True)` for cards.
- No browser tool in this environment → verification is `py_compile` + headless Streamlit
  startup log (no exceptions), not screenshots.
- Per-message activity is kept in session state (survives reruns); DB persistence is a
  follow-up (documented), to avoid destructive migrations.

## File-by-file
- frontend/styles/chat.css (NEW) — reference tokens: deep-violet sidebar (both themes),
  3-zone layout, right-rail cards, activity timeline, doc-intelligence, composer pill,
  follow-up chips, status dots, reduced-motion. Loaded by theme.py.
- frontend/theme.py — append chat.css contents to returned CSS; add `--rail-width`.
- frontend/activity.py (NEW) — ActivityStep + record/render helpers (real events only).
- frontend/doc_intel.py (NEW) — per-document Summary / Extract Text / Key Findings /
  Citations via existing retriever + Groq; cached by doc hash in session.
- core/export.py — add PDF (reportlab) + DOCX (python-docx) with graceful fallback.
- core/state.py, agents/supervisor.py — unchanged (preferred_agent already supported).
- frontend/app.py — layout refactor (main | right rail tabs Activity/Documents/Doubt),
  real activity capture in stream loop, route selector (preferred_agent), settings dialog,
  composer attachment chips + "/" commands, follow-up chips.
- requirements.txt — add reportlab, python-docx (optional, guarded imports).

## New session keys (additive, non-breaking)
- `_rail_tab` (activity|documents|doubt), `activity_by_msg` (dict idx->steps),
  `_forced_route` (auto|research|rag|coding|general), `_followups` (per msg idx).

## Risks
- Layout refactor could affect Doubt Window → keep same SQLite doubt calls, just move UI.
- CSS specificity vs existing theme → new rules scoped under `.st-key-*` / new classes.
- Optional deps missing → clear, friendly error, never crash.

## Verification
- py_compile all changed files; run `streamlit run frontend/app.py` headless, assert no
  startup exception in logs; keep existing flows (chat, doubt, upload, nav) intact.