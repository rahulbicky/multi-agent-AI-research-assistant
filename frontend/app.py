"""
frontend/app.py
================
Multi-Agent AI Research Chatbot — Main Entry Point.

ChatGPT / Gemini-style UI backed by a LangGraph multi-agent system.

Run (from the project root):
    streamlit run frontend/app.py
    # or
    python run.py
"""

from __future__ import annotations

import html
import json
import logging
import re
import sys
import uuid
from datetime import datetime, date, timedelta
from pathlib import Path

# `core/`, `agents/` and `tools/` live at the project root, one level above
# this file. Streamlit only puts this file's own directory on sys.path, so
# the root must be added explicitly for these absolute imports to resolve
# regardless of the working directory the app is launched from.
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import streamlit as st
import streamlit.components.v1 as components
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

from core.config import settings
from core.export import export_to_markdown, export_to_txt, export_to_pdf, export_to_docx
from core.memory import (
    list_user_threads,
    make_config,
    save_thread_title,
    touch_thread,
    get_thread_title,
    load_all_thread_titles,
    load_all_threads_detailed,
    delete_thread,
    search_user_threads,
    get_user_setting,
    set_user_setting,
    save_message_feedback,
    get_message_feedback,
    rewind_for_edit,
    save_doubt_meta,
    get_doubt_meta,
    add_doubt_message,
    get_doubt_messages,
    clear_doubt_messages,
)
from core.doubt import answer_doubt
from core.graph import chatbot
from core.research_store import (
    count_unread_notifications,
    list_notifications,
    log_activity,
    mark_notifications_read,
)
from frontend.homepage import render_homepage
from frontend.navigation import (
    PAGE_AI_INTELLIGENCE_HUB,
    PAGE_CHAT,
    PAGE_HOME,
    PAGE_INDIA_AI_DISCOVERY,
    PAGE_RESEARCH_HISTORY,
    PAGE_RESEARCH_LIBRARY,
    PAGE_RESEARCH_WORKSPACE,
    SIDEBAR_NAV_ITEMS,
    is_wide_layout_page,
    normalize_page_id,
    should_show_universal_composer,
)
from frontend.pages import (
    render_ai_intelligence_hub_page,
    render_india_ai_discovery_page,
    render_research_history_page,
    render_research_library_page,
    render_research_workspace_page,
)
from frontend.theme import get_theme_css
from frontend.activity import ActivityLog, render_activity
from frontend import doc_intel
from tools.collector import ensure_background_scheduler_started
from tools.tools import (
    ingest_document,
    ingest_pdf,
    get_retriever_meta,
    delete_vector_store,
)

logger = logging.getLogger(__name__)

# ─────────────────────────────────────────────────────────────────────────────
# Page config (must be first Streamlit call)
# ─────────────────────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="AI Research Assistant",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ─────────────────────────────────────────────────────────────────────────────
# Message Formatting & Idempotent History Utilities
# ─────────────────────────────────────────────────────────────────────────────

def clean_markdown_content(text: str) -> str:
    """
    Format message text cleanly for Markdown rendering.
    Converts literal HTML <br>, <br/>, <br /> into native Markdown newlines,
    and strips unwanted trailing whitespace so literal tags do not appear.
    """
    if not isinstance(text, str):
        return ""
    return re.sub(r'<br\s*/?>', '\n', text, flags=re.IGNORECASE)


def group_threads_by_date(threads: list[dict]) -> dict[str, list[dict]]:
    """
    Group detailed threads into 'Today', 'Yesterday', 'Previous 7 Days', 'Older'.
    """
    today = date.today()
    yesterday = today - timedelta(days=1)
    seven_days_ago = today - timedelta(days=7)

    groups: dict[str, list[dict]] = {
        "Today": [],
        "Yesterday": [],
        "Previous 7 Days": [],
        "Older": [],
    }

    for item in threads:
        ts_str = item.get("updated_at", "")
        item_date = today
        if ts_str:
            try:
                cleaned_ts = str(ts_str).replace("T", " ")[:19]
                dt = datetime.strptime(cleaned_ts, "%Y-%m-%d %H:%M:%S")
                item_date = dt.date()
            except Exception:
                item_date = today

        if item_date == today:
            groups["Today"].append(item)
        elif item_date == yesterday:
            groups["Yesterday"].append(item)
        elif item_date >= seven_days_ago:
            groups["Previous 7 Days"].append(item)
        else:
            groups["Older"].append(item)

    return {k: v for k, v in groups.items() if v}


def append_user_message(content: str) -> bool:
    """
    Safely append a user message to message_history with idempotency.
    Returns True if appended, False if duplicate was blocked.
    """
    cleaned = clean_markdown_content(str(content or "")).strip()
    if not cleaned:
        return False

    msgs = st.session_state.setdefault("message_history", [])

    # Idempotency guard: block consecutive duplicate user messages
    if msgs and msgs[-1].get("role") == "user" and msgs[-1].get("content") == cleaned:
        logger.warning("Idempotency guard: blocked duplicate user message: '%s'", cleaned[:40])
        return False

    msg_id = f"msg_{uuid.uuid4().hex[:12]}"
    msgs.append({
        "id": msg_id,
        "role": "user",
        "content": cleaned,
        "agent_name": None,
    })
    st.session_state["message_history"] = msgs
    return True


def append_assistant_message(content: str, agent_name: str = "General") -> bool:
    """
    Safely append an assistant message to message_history with idempotency.
    """
    cleaned = clean_markdown_content(str(content or "")).strip()
    if not cleaned:
        return False

    msgs = st.session_state.setdefault("message_history", [])

    # Idempotency guard: block consecutive duplicate assistant messages
    if msgs and msgs[-1].get("role") == "assistant" and msgs[-1].get("content") == cleaned:
        logger.warning("Idempotency guard: blocked duplicate assistant message: '%s'", cleaned[:40])
        return False

    msg_id = f"msg_{uuid.uuid4().hex[:12]}"
    msgs.append({
        "id": msg_id,
        "role": "assistant",
        "content": cleaned,
        "agent_name": agent_name,
    })
    st.session_state["message_history"] = msgs
    return True


# ─────────────────────────────────────────────────────────────────────────────
# Session Initialisation
# ─────────────────────────────────────────────────────────────────────────────

def _resolve_user_id() -> str:
    """Persistent identity: LOCAL_SINGLE_USER, else a 1-year `uid` cookie,
    else a new id (written to the cookie for next load). Fixes history loss
    across refresh / new tabs."""
    if getattr(settings, "local_single_user", False):
        return "local_user"
    try:
        cookies = st.context.cookies
        if cookies and cookies.get("uid"):
            return cookies["uid"]
    except Exception:
        pass
    new_id = f"user_{uuid.uuid4().hex[:12]}"
    try:
        st.markdown(
            f"<script>document.cookie='uid={new_id};max-age=31536000;path=/';</script>",
            unsafe_allow_html=True,
        )
    except Exception:
        pass
    return new_id


def _init_session():
    """Initialise all Streamlit session state variables."""

    # Unique per-browser session user ID
    if "user_id" not in st.session_state:
        st.session_state["user_id"] = _resolve_user_id()

    _uid = st.session_state["user_id"]

    # Start background feed scheduler once per process (non-blocking)
    ensure_background_scheduler_started(poll_seconds=300)

    # Active theme: persisted in SQLite user_settings (default: light matching purple/white homepage)
    if "theme" not in st.session_state:
        saved_theme = get_user_setting(_uid, "theme", default="light")
        st.session_state["theme"] = saved_theme if saved_theme in ("dark", "light") else "light"

    # Current conversation thread
    if "thread_id" not in st.session_state:
        st.session_state["thread_id"] = str(uuid.uuid4())

    # Display-side message history {role, content, agent_name}
    if "message_history" not in st.session_state:
        st.session_state["message_history"] = []

    # Sidebar thread list {thread_id: title}
    if "thread_titles" not in st.session_state:
        existing = list_user_threads(_uid)
        persisted = load_all_thread_titles(_uid)
        st.session_state["thread_titles"] = {
            tid: persisted.get(tid, f"Chat {i + 1}")
            for i, tid in enumerate(existing)
        }

    # Register current thread if not already tracked
    tid = st.session_state["thread_id"]

    # Streaming states
    if "_is_generating" not in st.session_state:
        st.session_state["_is_generating"] = False
    if "_current_stream_text" not in st.session_state:
        st.session_state["_current_stream_text"] = ""
    if "_current_stream_agent" not in st.session_state:
        st.session_state["_current_stream_agent"] = "General"

    # Auto-restore thread messages if thread exists but message_history is empty
    if not st.session_state["message_history"]:
        try:
            cfg = make_config(_uid, tid)
            state = chatbot.get_state(config=cfg)
            raw = state.values.get("messages", [])
            if raw:
                if tid not in st.session_state["thread_titles"]:
                    st.session_state["thread_titles"][tid] = get_thread_title(_uid, tid) or "Chat"
                restored = []
                for m in raw:
                    if isinstance(m, HumanMessage):
                        c = clean_markdown_content(str(m.content or "")).strip()
                        if c and (not restored or restored[-1].get("role") != "user" or restored[-1].get("content") != c):
                            restored.append({
                                "id": getattr(m, "id", None) or f"msg_{uuid.uuid4().hex[:12]}",
                                "role": "user",
                                "content": c,
                                "agent_name": None,
                            })
                    elif isinstance(m, AIMessage) and m.content:
                        tool_calls = getattr(m, "tool_calls", [])
                        c = clean_markdown_content(str(m.content or "")).strip()
                        if tool_calls and not c:
                            continue
                        if c and (not restored or restored[-1].get("role") != "assistant" or restored[-1].get("content") != c):
                            agent = state.values.get("agent_name", "General")
                            restored.append({
                                "id": getattr(m, "id", None) or f"msg_{uuid.uuid4().hex[:12]}",
                                "role": "assistant",
                                "content": c,
                                "agent_name": agent,
                            })
                st.session_state["message_history"] = restored
        except Exception as exc:
            logger.debug("Could not auto-restore session messages: %s", exc)

    # Documents indexed in this session {composite_key: [metadata]}
    if "session_docs" not in st.session_state:
        st.session_state["session_docs"] = {}

    if "pending_upload_confirmation" not in st.session_state:
        st.session_state["pending_upload_confirmation"] = None

    # Search filter query
    if "search_query" not in st.session_state:
        st.session_state["search_query"] = ""

    # Dialog & action trigger states
    for _key in (
        "_rename_tid",
        "_rename_current",
        "_delete_tid",
        "_delete_title",
        "_edit_msg_idx",
        "_edit_msg_content",
        "_trigger_edit",
        "_trigger_card_prompt",
        "_stop_generation",
        "_active_doubt",
        "_pending_doubt_query",
    ):
        if _key not in st.session_state:
            st.session_state[_key] = None

    if "_active_page" not in st.session_state:
        st.session_state["_active_page"] = PAGE_CHAT if st.session_state.get("message_history") else PAGE_HOME
    else:
        st.session_state["_active_page"] = normalize_page_id(st.session_state["_active_page"])
    if "_show_home" not in st.session_state:
        st.session_state["_show_home"] = (st.session_state["_active_page"] == PAGE_HOME)

    # Right intelligence rail + real activity + forced route (additive)
    if "_rail_tab" not in st.session_state:
        st.session_state["_rail_tab"] = "activity"
    if "_rail_collapsed" not in st.session_state:
        st.session_state["_rail_collapsed"] = True
    if "activity_by_msg" not in st.session_state:
        st.session_state["activity_by_msg"] = {}
    if "_forced_route" not in st.session_state:
        st.session_state["_forced_route"] = get_user_setting(_uid, "default_route", default="auto")


_init_session()

user_id = st.session_state["user_id"]
thread_id = st.session_state["thread_id"]
composite_key = f"{user_id}:{thread_id}"
current_theme = st.session_state.get("theme", "light")


# ─────────────────────────────────────────────────────────────────────────────
# Dynamic CSS (Dark / Light theme)
# ─────────────────────────────────────────────────────────────────────────────

_cur_page = normalize_page_id(st.session_state.get("_active_page", PAGE_HOME))
is_home_view = (
    is_wide_layout_page(_cur_page)
    and (st.session_state.get("_active_doubt") is None)
    and (not st.session_state.get("_trigger_card_prompt"))
)
st.markdown(get_theme_css(current_theme, wide_home=is_home_view), unsafe_allow_html=True)

# ─────────────────────────────────────────────────────────────────────────────
# Agent badge helper
# ─────────────────────────────────────────────────────────────────────────────

AGENT_BADGES = {
    "General":  ("badge-general",  "💬 General"),
    "Research": ("badge-research", "🔍 Research"),
    "RAG":      ("badge-rag",      "📄 Document"),
    "Coding":   ("badge-coding",   "💻 Coding"),
}

def render_agent_badge(agent_name: str | None) -> str:
    if not agent_name:
        return ""
    css_class, label = AGENT_BADGES.get(agent_name, ("badge-general", agent_name))
    return f'<span class="agent-badge {css_class}">{label}</span>'


# Friendly icon + label per tool, shown while a tool is executing.
TOOL_STATUS_LABELS = {
    "duckduckgo_search": ("🌐", "Searching the web"),
    "rag_tool": ("📄", "Searching the document"),
    "calculator": ("🧮", "Calculating"),
    "get_stock_price": ("📈", "Fetching stock price"),
}


def tool_status_label(tool_name: str) -> str:
    icon, label = TOOL_STATUS_LABELS.get(tool_name, ("🔧", f"Using `{tool_name}`"))
    return f"{icon} {label}…"


# ─────────────────────────────────────────────────────────────────────────────
# Helper utilities
# ─────────────────────────────────────────────────────────────────────────────

def new_chat():
    """Start a fresh conversation/research thread."""
    st.session_state["_active_doubt"] = None
    st.session_state["_show_home"] = False
    st.session_state["_active_page"] = PAGE_CHAT
    if not st.session_state.get("message_history"):
        return
    new_tid = str(uuid.uuid4())
    st.session_state["thread_id"] = new_tid
    st.session_state["message_history"] = []
    st.session_state["pending_upload_confirmation"] = None


def switch_thread(tid: str):
    """Switch to an existing thread and restore its messages without duplication."""
    st.session_state["thread_id"] = tid
    st.session_state["_active_doubt"] = None
    st.session_state["_show_home"] = False
    st.session_state["_active_page"] = PAGE_CHAT
    # Load from LangGraph checkpointer
    config = make_config(user_id, tid)
    try:
        state = chatbot.get_state(config=config)
        raw_msgs = state.values.get("messages", [])
        restored = []
        for msg in raw_msgs:
            if isinstance(msg, HumanMessage):
                c = clean_markdown_content(str(msg.content or "")).strip()
                if c and (not restored or restored[-1].get("role") != "user" or restored[-1].get("content") != c):
                    restored.append({
                        "id": getattr(msg, "id", None) or f"msg_{uuid.uuid4().hex[:12]}",
                        "role": "user",
                        "content": c,
                        "agent_name": None,
                    })
            elif isinstance(msg, AIMessage) and msg.content:
                tool_calls = getattr(msg, "tool_calls", [])
                c = clean_markdown_content(str(msg.content or "")).strip()
                if tool_calls and not c:
                    continue
                if c and (not restored or restored[-1].get("role") != "assistant" or restored[-1].get("content") != c):
                    agent = state.values.get("agent_name", "General")
                    restored.append({
                        "id": getattr(msg, "id", None) or f"msg_{uuid.uuid4().hex[:12]}",
                        "role": "assistant",
                        "content": c,
                        "agent_name": agent,
                    })
        st.session_state["message_history"] = restored
    except Exception as exc:
        logger.warning("Could not restore thread %s: %s", tid, exc)
        st.session_state["message_history"] = []


def auto_title(text: str) -> str:
    """Generate a short conversation title from the first message."""
    cleaned = text.strip()
    if len(cleaned) <= 40:
        return cleaned
    return cleaned[:37] + "…"


# ─────────────────────────────────────────────────────────────────────────────
# Rename / Delete dialog definitions (must be top-level, before sidebar)
# ─────────────────────────────────────────────────────────────────────────────

@st.dialog("Rename Conversation")
def _rename_dialog():
    """Modal dialog to rename a conversation and persist the new title."""
    tid = st.session_state.get("_rename_tid", "")
    current = st.session_state.get("_rename_current", "")
    new_title = st.text_input("New name", value=current, max_chars=120)
    col1, col2 = st.columns(2)
    with col1:
        if st.button("Save", type="primary", use_container_width=True):
            new_title = new_title.strip()
            if not new_title:
                st.error("Title cannot be empty.")
            else:
                try:
                    save_thread_title(user_id, tid, new_title)
                    st.session_state["thread_titles"][tid] = new_title
                    st.session_state["_rename_tid"] = None
                    st.session_state["_rename_current"] = None
                    st.rerun()
                except ValueError as exc:
                    st.error(str(exc))
    with col2:
        if st.button("Cancel", use_container_width=True):
            st.session_state["_rename_tid"] = None
            st.session_state["_rename_current"] = None
            st.rerun()


@st.dialog("Delete Conversation")
def _delete_dialog():
    """Modal confirmation dialog to permanently delete a conversation."""
    tid = st.session_state.get("_delete_tid", "")
    title = st.session_state.get("_delete_title", "this conversation")
    st.warning(
        f"Permanently delete **\"{title}\"**?\n\n"
        "This cannot be undone. All messages and uploaded documents will be removed."
    )
    col1, col2 = st.columns(2)
    with col1:
        if st.button("Delete", type="primary", use_container_width=True):
            # Remove from SQLite (checkpoints + writes + thread_titles)
            try:
                delete_thread(user_id, tid)
            except Exception as exc:
                st.error(f"Database error: {exc}")
                return
            # Remove FAISS index from disk and in-memory caches
            delete_vector_store(user_id, tid)
            # Update session state
            composite_del = f"{user_id}:{tid}"
            st.session_state["thread_titles"].pop(tid, None)
            st.session_state["session_docs"].pop(composite_del, None)
            # If the deleted thread was the active one, open a fresh thread
            if st.session_state["thread_id"] == tid:
                new_tid = str(uuid.uuid4())
                st.session_state["thread_id"] = new_tid
                st.session_state["message_history"] = []
                st.session_state["_show_home"] = True
                st.session_state["_active_page"] = PAGE_HOME
            st.session_state["_active_doubt"] = None
            st.session_state["_delete_tid"] = None
            st.session_state["_delete_title"] = None
            st.rerun()
    with col2:
        if st.button("Cancel", use_container_width=True):
            st.session_state["_delete_tid"] = None
            st.session_state["_delete_title"] = None
            st.rerun()


@st.dialog("Edit Message")
def _edit_dialog():
    """Modal dialog to edit a previous user message and re-branch the conversation."""
    idx = st.session_state.get("_edit_msg_idx")
    current_text = st.session_state.get("_edit_msg_content", "")
    new_text = st.text_area("Edit your message:", value=current_text, height=130)
    col1, col2 = st.columns(2)
    with col1:
        if st.button("Save & Resubmit", type="primary", use_container_width=True):
            cleaned = new_text.strip()
            if not cleaned:
                st.error("Message cannot be empty.")
            else:
                # Count HumanMessages in message_history up to idx
                human_count = sum(
                    1 for m in st.session_state["message_history"][:idx] if m.get("role") == "user"
                )
                rewind_for_edit(user_id, thread_id, human_count)
                # Slice message_history up to this message
                st.session_state["message_history"] = st.session_state["message_history"][:idx]
                st.session_state["_trigger_edit"] = cleaned
                st.session_state["_active_doubt"] = None
                st.session_state["_edit_msg_idx"] = None
                st.session_state["_edit_msg_content"] = None
                st.rerun()
    with col2:
        if st.button("Cancel", use_container_width=True):
            st.session_state["_edit_msg_idx"] = None
            st.session_state["_edit_msg_content"] = None
            st.rerun()


@st.dialog("📎 Quick Upload Document")
def _quick_upload_dialog():
    """Upload PDF, DOCX, TXT, or MD documents into the current session vector store."""
    st.markdown("Index a document locally with FAISS for RAG & Research Workspace Q&A:")
    files = st.file_uploader(
        "Select files",
        type=["pdf", "docx", "txt", "md"],
        accept_multiple_files=True,
        key="modal_doc_uploader",
    )
    if files:
        cur_tid = st.session_state["thread_id"]
        ckey = f"{user_id}:{cur_tid}"
        sdocs = st.session_state.setdefault("session_docs", {})
        added = 0
        for uf in files:
            if any(d.get("filename") == uf.name for d in sdocs.get(ckey, [])):
                continue
            meta = ingest_document(uf.getvalue(), user_id=user_id, thread_id=cur_tid, filename=uf.name)
            sdocs.setdefault(ckey, []).append(meta)
            log_activity("document_upload", uf.name, f"Indexed {meta.get('chunks', 0)} chunks", "Chat")
            st.success(f"Indexed `{uf.name}` ({meta.get('chunks', 0)} chunks).")
            added += 1
        if added > 0 and st.button("Done", type="primary", use_container_width=True):
            st.session_state["_open_upload_modal"] = False
            st.rerun()
    if st.button("Close", use_container_width=True):
        st.session_state["_open_upload_modal"] = False
        st.rerun()


# ─────────────────────────────────────────────────────────────────────────────
# Settings dialog (profile, theme, default agent route)
# ─────────────────────────────────────────────────────────────────────────────

@st.dialog("Settings")
def _settings_dialog():
    """Profile, appearance and default routing preferences (persisted in user_settings)."""
    st.markdown("**Profile**")
    name = st.text_input("Display name", value=get_user_setting(user_id, "profile_name", default="Researcher"), key="set_name_in")
    st.markdown("**Appearance**")
    theme_choice = st.radio("Theme", ["light", "dark"], index=0 if current_theme == "light" else 1, horizontal=True, key="set_theme_in")
    st.markdown("**Default agent route**")
    route_choice = st.selectbox(
        "Route new questions to",
        ["auto", "research", "rag", "coding", "general"],
        index=["auto", "research", "rag", "coding", "general"].index(st.session_state.get("_forced_route", "auto")),
        key="set_route_in",
        help="Auto lets the Supervisor decide. Other modes force a specialist agent.",
    )
    if st.button("Save Settings", type="primary", use_container_width=True):
        set_user_setting(user_id, "profile_name", name.strip() or "Researcher")
        set_user_setting(user_id, "theme", theme_choice)
        set_user_setting(user_id, "default_route", route_choice)
        st.session_state["theme"] = theme_choice
        st.session_state["_forced_route"] = route_choice
        st.toast("Settings saved")
        st.rerun()


# ─────────────────────────────────────────────────────────────────────────────
# Sidebar
# ─────────────────────────────────────────────────────────────────────────────

with st.sidebar:
    # ── Logo / Branding ──
    st.markdown("""
    <div style="padding: 12px 4px 10px;">
        <div style="display:flex; align-items:center; gap:10px;">
            <div style="
                width:40px; height:40px; border-radius:12px;
                background: linear-gradient(135deg, var(--purple), var(--accent), var(--accent-secondary));
                display:flex; align-items:center; justify-content:center;
                font-size:1.2rem; box-shadow: var(--shadow-accent);
                flex-shrink:0;">🤖</div>
            <div>
                <div style="font-size:1.06rem; font-weight:800; background: linear-gradient(135deg, var(--purple), var(--accent-secondary)); -webkit-background-clip:text; -webkit-text-fill-color:transparent; background-clip:text; letter-spacing:-0.3px;">AI Research Assistant</div>
                <div style="font-size:10px; color:var(--text-secondary); margin-top:1px; font-weight:600; letter-spacing:0.5px; text-transform:uppercase;">Discovery Platform</div>
            </div>
        </div>
    </div>
    """, unsafe_allow_html=True)

    # ── Theme Toggle ──
    with st.container(key="theme_toggle_group"):
        col_th1, col_th2 = st.columns(2)
        with col_th1:
            dark_active = (current_theme == "dark")
            if st.button(
                "🌙 Dark",
                type="primary" if dark_active else "secondary",
                use_container_width=True,
                key="theme_dark_btn",
            ):
                if not dark_active:
                    st.session_state["theme"] = "dark"
                    set_user_setting(user_id, "theme", "dark")
                    st.rerun()
        with col_th2:
            light_active = (current_theme == "light")
            if st.button(
                "☀️ Light",
                type="primary" if light_active else "secondary",
                use_container_width=True,
                key="theme_light_btn",
            ):
                if not light_active:
                    st.session_state["theme"] = "light"
                    set_user_setting(user_id, "theme", "light")
                    st.rerun()

    # ── Left Sidebar Primary Navigation (6 Pages) ──
    st.markdown('<div class="sidebar-section">🧭 Navigation</div>', unsafe_allow_html=True)
    active_nav = normalize_page_id(st.session_state.get("_active_page", PAGE_HOME))
    for page_id, page_label in SIDEBAR_NAV_ITEMS:
        is_nav_cur = (active_nav == page_id)
        if st.button(
            page_label,
            type="primary" if is_nav_cur else "secondary",
            use_container_width=True,
            key=f"nav_btn_{page_id}",
        ):
            if not is_nav_cur:
                st.session_state["_active_page"] = page_id
                st.session_state["_show_home"] = (page_id == PAGE_HOME)
                st.session_state["_active_doubt"] = None
                if page_id == PAGE_HOME:
                    st.session_state["_scroll_home_top"] = True
                st.rerun()

    # ── Quick Actions ──
    st.markdown('<div class="sidebar-section">⚡ Quick Actions</div>', unsafe_allow_html=True)
    if st.button("➕  New Research", use_container_width=True, key="new_chat_btn"):
        new_chat()
        st.rerun()

    qa_c1, qa_c2 = st.columns(2, gap="small")
    with qa_c1:
        if st.button("📎 Upload", use_container_width=True, key="qa_upload_doc", help="Upload document for RAG Q&A"):
            st.session_state["_open_upload_modal"] = True
    with qa_c2:
        if st.button("💭 Ask Doubt", use_container_width=True, key="qa_ask_doubt", help="Open Contextual Doubt Window on latest AI response"):
            msgs_now = st.session_state.get("message_history", [])
            last_ai_idx = next((i for i in range(len(msgs_now) - 1, -1, -1) if msgs_now[i].get("role") == "assistant"), None)
            st.session_state["_active_page"] = PAGE_CHAT
            st.session_state["_show_home"] = False
            if last_ai_idx is not None:
                orig_p = next((msgs_now[k]["content"] for k in range(last_ai_idx - 1, -1, -1) if msgs_now[k].get("role") == "user"), "")
                st.session_state["_active_doubt"] = {
                    "message_index": last_ai_idx,
                    "original_prompt": orig_p,
                    "original_response": msgs_now[last_ai_idx]["content"],
                }
                st.session_state["_rail_tab"] = "doubt"
                st.session_state["_rail_collapsed"] = False
            else:
                st.toast("Start a chat response first, then click ❓ Ask Doubt on any answer!")
            st.rerun()

    if st.session_state.get("_open_upload_modal"):
        _quick_upload_dialog()

    # ── Notifications & User Profile ──
    unread_n = count_unread_notifications()
    notif_lbl = f"🔔 Notifications ({unread_n})" if unread_n else "🔔 Notifications"
    with st.expander(notif_lbl, expanded=False):
        notifs = list_notifications(limit=6)
        if not notifs:
            st.caption("No feed updates recorded yet.")
        else:
            for nf in notifs:
                tag = "🆕 " if nf.get("is_read") == 0 else ""
                st.caption(f"{tag}**{nf['feed_type'].replace('_', ' ').title()}:** {nf['title'][:58]}")
            if unread_n > 0 and st.button("Mark All Read", key="mark_notif_read_btn", use_container_width=True):
                mark_notifications_read()
                st.rerun()

    saved_name = get_user_setting(user_id, "profile_name", default="Researcher")
    with st.expander(f"👤 {saved_name} · Profile & Settings", expanded=False):
        prof_name = st.text_input("Display Name", value=saved_name, key="profile_name_in")
        if st.button("Save Profile", key="save_profile_btn", use_container_width=True):
            set_user_setting(user_id, "profile_name", prof_name.strip() or "Researcher")
            st.toast("Profile updated!")
        st.caption(
            f"Auto-refresh intervals: Papers **{settings.research_feed_refresh_hours:g}h** · "
            f"News **{settings.global_news_refresh_hours:g}h** · IndiaAI **{settings.india_ai_refresh_hours:g}h**"
        )

    if st.button("⚙️  Settings", use_container_width=True, key="open_settings_btn"):
        st.session_state["_open_settings"] = True

    # ── Chat History / Conversations (Grouped by Date) ──
    st.markdown('<div class="sidebar-section">💬 Chat History</div>', unsafe_allow_html=True)

    # Search Conversations
    search_query = st.text_input(
        "Search conversations",
        value=st.session_state.get("search_query", ""),
        placeholder="🔍 Search title or text…",
        label_visibility="collapsed",
        key="chat_search_input",
    )
    st.session_state["search_query"] = search_query

    # Load detailed threads with updated_at timestamp
    all_detailed = load_all_threads_detailed(user_id)
    thread_titles = st.session_state["thread_titles"]

    # Filter by search query if present
    if search_query.strip():
        matching_tids = set(search_user_threads(user_id, search_query))
        filtered_threads = [t for t in all_detailed if t["thread_id"] in matching_tids]
        st.caption(f"Found {len(filtered_threads)} match(es)")
    else:
        filtered_threads = all_detailed

    if not filtered_threads:
        msg = "No matching conversations found." if search_query.strip() else "No conversations yet. Start a New Research!"
        st.markdown(
            f'<div style="color:var(--text-secondary);font-size:12px;padding:8px 4px;">{msg}</div>',
            unsafe_allow_html=True,
        )
    else:
        # Group into Today, Yesterday, Previous 7 Days, Older
        grouped = group_threads_by_date(filtered_threads)
        for group_label, group_items in grouped.items():
            st.markdown(
                f'<div class="sidebar-group-label">{group_label}</div>',
                unsafe_allow_html=True,
            )
            for item in group_items:
                tid = item["thread_id"]
                title = item.get("title") or thread_titles.get(tid, "Chat")
                is_active = (tid == st.session_state["thread_id"])
                display_title = f"▶ {title}" if is_active else title

                col_title, col_rename, col_delete = st.columns([6, 1, 1])
                with col_title:
                    if st.button(
                        display_title,
                        type="primary" if is_active else "secondary",
                        key=f"thread_btn_{tid}",
                        use_container_width=True,
                    ):
                        if not is_active:
                            switch_thread(tid)
                            st.rerun()
                        elif normalize_page_id(st.session_state.get("_active_page", PAGE_HOME)) != PAGE_CHAT:
                            st.session_state["_active_page"] = PAGE_CHAT
                            st.session_state["_show_home"] = False
                            st.session_state["_active_doubt"] = None
                            st.rerun()
                with col_rename:
                    if st.button("✏️", key=f"rename_btn_{tid}", help="Rename conversation"):
                        st.session_state["_rename_tid"] = tid
                        st.session_state["_rename_current"] = title
                with col_delete:
                    if st.button("🗑️", key=f"delete_btn_{tid}", help="Delete conversation"):
                        st.session_state["_delete_tid"] = tid
                        st.session_state["_delete_title"] = title

    # Trigger dialogs if requested
    if st.session_state.get("_rename_tid"):
        _rename_dialog()
    if st.session_state.get("_delete_tid"):
        _delete_dialog()
    if st.session_state.get("_edit_msg_idx") is not None:
        _edit_dialog()
    if st.session_state.get("_open_settings"):
        st.session_state["_open_settings"] = False
        _settings_dialog()

    st.markdown("---")

    # ── Document Upload (Placed below Chat History) ──
    st.markdown('<div class="sidebar-section">📎 Document Upload</div>', unsafe_allow_html=True)
    uploaded_files = st.file_uploader(
        "Upload Documents",
        type=["pdf", "docx", "txt", "md"],
        accept_multiple_files=True,
        label_visibility="collapsed",
        key="doc_uploader",
    )

    session_docs = st.session_state["session_docs"]
    current_docs = session_docs.get(composite_key, [])
    if not current_docs:
        persisted_meta = get_retriever_meta(user_id, thread_id)
        if persisted_meta:
            session_docs[composite_key] = list(persisted_meta)
            current_docs = session_docs[composite_key]

    if uploaded_files:
        for uploaded_file in uploaded_files:
            filename = uploaded_file.name
            already_loaded = any(d.get("filename") == filename for d in current_docs)
            if already_loaded:
                continue

            with st.status(f"Indexing `{filename}`…", expanded=True):
                try:
                    meta = ingest_document(
                        file_bytes=uploaded_file.getvalue(),
                        user_id=user_id,
                        thread_id=thread_id,
                        filename=filename,
                    )
                    if composite_key not in session_docs:
                        session_docs[composite_key] = []
                    session_docs[composite_key] = [
                        d for d in session_docs[composite_key] if d.get("filename") != meta["filename"]
                    ]
                    session_docs[composite_key].append(meta)
                    current_docs = session_docs[composite_key]
                    st.session_state["pending_upload_confirmation"] = meta["filename"]

                    ext = meta.get("doc_type", "txt")
                    icon = "📄" if ext == "pdf" else ("📑" if ext == "docx" else ("🗒️" if ext == "md" else "📝"))
                    st.write(f"✅ {icon} **{meta['filename']}**")
                    if ext == "pdf":
                        pages_info = f"{meta.get('non_empty_pages', meta.get('documents', 1))} usable / {meta.get('documents', 1)} total pages"
                        st.write(f"   {pages_info} · {meta.get('chunks', 0)} chunks")
                    else:
                        st.write(f"   {meta.get('chunks', 0)} chunks")
                    st.success("Ready for search and questions!")
                except Exception as exc:
                    st.error(f"Failed to index `{filename}`: {exc}")

    # Show indexed docs for current thread
    if current_docs:
        st.markdown('<div class="sidebar-section" style="margin-top:8px;">📚 Indexed Documents</div>', unsafe_allow_html=True)
        for doc in current_docs:
            fname = doc.get("filename", "document")
            ext = doc.get("doc_type") or (fname.rsplit(".", 1)[-1].lower() if "." in fname else "txt")
            icon = "📄" if ext == "pdf" else ("📑" if ext == "docx" else ("🗒️" if ext == "md" else "📝"))
            chunks = doc.get("chunks", 0)
            st.caption(f"{icon} **{fname}** ({chunks} chunks)")

    # ── Export Options ──
    if st.session_state.get("message_history"):
        st.markdown("---")
        st.markdown('<div class="sidebar-section">📥 Export Chat</div>', unsafe_allow_html=True)
        curr_title = thread_titles.get(thread_id, "conversation")
        safe_fn = re.sub(r'[^a-zA-Z0-9_\-]', '_', curr_title).strip('_') or "chat"
        col_md, col_txt = st.columns(2)
        with col_md:
            st.download_button(
                "📄 .MD",
                data=export_to_markdown(st.session_state["message_history"], curr_title),
                file_name=f"{safe_fn}.md",
                mime="text/markdown",
                use_container_width=True,
                key="export_md_sidebar_btn",
            )
        with col_txt:
            st.download_button(
                "📝 .TXT",
                data=export_to_txt(st.session_state["message_history"], curr_title),
                file_name=f"{safe_fn}.txt",
                mime="text/plain",
                use_container_width=True,
                key="export_txt_sidebar_btn",
            )
        col_pdf, col_docx = st.columns(2)
        with col_pdf:
            try:
                st.download_button(
                    "📕 .PDF",
                    data=export_to_pdf(st.session_state["message_history"], curr_title),
                    file_name=f"{safe_fn}.pdf",
                    mime="application/pdf",
                    use_container_width=True,
                    key="export_pdf_sidebar_btn",
                )
            except Exception as _pdf_exc:
                st.caption(f"PDF export unavailable: {_pdf_exc}")
        with col_docx:
            try:
                st.download_button(
                    "📘 .DOCX",
                    data=export_to_docx(st.session_state["message_history"], curr_title),
                    file_name=f"{safe_fn}.docx",
                    mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                    use_container_width=True,
                    key="export_docx_sidebar_btn",
                )
            except Exception as _docx_exc:
                st.caption(f"DOCX export unavailable: {_docx_exc}")

    st.markdown("---")

    # ── System Info ──
    st.markdown('<div class="sidebar-section">⚙️ System</div>', unsafe_allow_html=True)
    st.caption(f"Model: `{settings.groq_model}`")
    st.caption(f"Embeddings: `all-MiniLM-L6-v2`")

    from tools.mcp_tools import load_mcp_tools
    mcp = load_mcp_tools()
    if mcp:
        st.caption(f"MCP tools: {len(mcp)} loaded ✅")
    else:
        st.caption("MCP: not connected ⚠️")

    st.caption(f"Session: `{user_id[-8:]}`")
    st.markdown("""
    <div style="padding: 10px 4px 4px; font-size:10px; color:var(--text-secondary); text-align:center;">
        🟠 Multi-Agent AI Research Assistant
    </div>
    """, unsafe_allow_html=True)


# ─────────────────────────────────────────────────────────────────────────────
# Main chat area
# ─────────────────────────────────────────────────────────────────────────────

# Re-read current values (may have changed after sidebar interaction)
thread_id = st.session_state["thread_id"]
composite_key = f"{user_id}:{thread_id}"
message_history = st.session_state["message_history"]

# Validate active doubt state
active_doubt = st.session_state.get("_active_doubt")
if active_doubt is not None:
    d_idx = active_doubt.get("message_index")
    if (
        d_idx is None
        or d_idx >= len(message_history)
        or message_history[d_idx].get("role") != "assistant"
    ):
        st.session_state["_active_doubt"] = None
        active_doubt = None

# Create the 3-zone layout: main chat column + right intelligence rail.
# The rail hosts tabs (Activity | Documents | Doubt) and is collapsible.
_cur_active_page = normalize_page_id(st.session_state.get("_active_page", PAGE_HOME))
rail_visible = (_cur_active_page == PAGE_CHAT) and not st.session_state.get("_rail_collapsed", False)
if rail_visible:
    col_main, col_rail = st.columns([2.7, 1], gap="large")
else:
    col_main = st.container()
    col_rail = None

# Evaluate user inputs and triggers
trigger_edit = st.session_state.pop("_trigger_edit", None)
trigger_card = st.session_state.pop("_trigger_card_prompt", None)

is_generating = st.session_state.get("_is_generating", False)
_show_universal_composer = should_show_universal_composer(_cur_active_page)

# Composer: attachment chips (shown on Home and Chat when documents are active)
if _show_universal_composer and current_docs:
    _chips = "".join(
        f'<span class="file-chip">📎 {html.escape(str(d.get("filename", "")))}</span>'
        for d in current_docs[:6]
    )
    st.markdown(f'<div class="composer-chips">{_chips}</div>', unsafe_allow_html=True)

_composer_placeholder = (
    "Ask anything, attach images or documents, and start a research conversation…"
    if _cur_active_page == PAGE_HOME
    else "Ask anything, or attach a file and ask about it…"
)
user_input = (
    st.chat_input(
        _composer_placeholder,
        disabled=is_generating,
        accept_file="multiple",
        key="universal_chat_composer",
    )
    if _show_universal_composer
    else None
)

prompt_to_stream = None
if trigger_edit:
    prompt_to_stream = trigger_edit
    append_user_message(prompt_to_stream)
    touch_thread(user_id, thread_id)
elif trigger_card:
    prompt_to_stream = trigger_card
    if not message_history:
        auto_t = auto_title(trigger_card)
        st.session_state["thread_titles"][thread_id] = auto_t
        try:
            save_thread_title(user_id, thread_id, auto_t)
        except Exception:
            pass
    append_user_message(prompt_to_stream)
    touch_thread(user_id, thread_id)
elif user_input and not is_generating:
    if hasattr(user_input, "text"):
        _ui_text = user_input.text or ""
        _ui_files = list(getattr(user_input, "files", None) or [])
    elif isinstance(user_input, dict):
        _ui_text = user_input.get("text", "") or ""
        _ui_files = list(user_input.get("files", None) or [])
    elif isinstance(user_input, tuple):
        _ui_text, _ui_files = user_input
    else:
        _ui_text, _ui_files = str(user_input), []
    cleaned_input = clean_markdown_content(_ui_text or "").strip()
    if _ui_files:
        for _uf in _ui_files:
            if any(d.get("filename") == _uf.name for d in current_docs):
                continue
            try:
                _meta = ingest_document(_uf.getvalue(), user_id=user_id, thread_id=thread_id, filename=_uf.name)
                session_docs.setdefault(composite_key, []).append(_meta)
                current_docs = session_docs[composite_key]
                log_activity("document_upload", _uf.name, f"Indexed {_meta.get('chunks', 0)} chunks", "Chat")
            except Exception as _exc:
                st.error(f"Failed to index `{_uf.name}`: {_exc}")
        if not cleaned_input:
            cleaned_input = "Please analyze the attached file(s) and summarize the key points."
    if cleaned_input:
        _cmd = cleaned_input.split(" ", 1)[0].lower()
        _rest = cleaned_input[len(_cmd):].strip()
        _cmds = {
            "/summarize": "Summarize the following and explain its methodology, key results and limitations: ",
            "/compare": "Compare the following in a structured table with pros and cons: ",
            "/gaps": "Identify research gaps and limitations in the following: ",
            "/review": "Write a literature-review style paragraph about: ",
            "/code": "Write, explain and debug the following code/algorithm: ",
            "/web": "Search the web for the latest information on: ",
            "/doc": "Using the uploaded document(s), answer: ",
        }
        if _cmd in _cmds:
            cleaned_input = _cmds[_cmd] + (_rest or cleaned_input[len(_cmd):].strip())
        prompt_to_stream = cleaned_input
        if not message_history:
            auto_t = auto_title(cleaned_input)
            st.session_state["thread_titles"][thread_id] = auto_t
            try:
                save_thread_title(user_id, thread_id, auto_t)
            except Exception:
                pass
        append_user_message(cleaned_input)
        touch_thread(user_id, thread_id)

if prompt_to_stream:
    st.session_state["_show_home"] = False
    st.session_state["_active_page"] = PAGE_CHAT

active_page = normalize_page_id(st.session_state.get("_active_page", PAGE_HOME))
is_chat_page = (active_page == PAGE_CHAT)
show_home = (active_page == PAGE_HOME)

# ── Render Main Chat / Discovery Column ──
with col_main:
    if is_chat_page and active_doubt is not None:
        st.markdown('<span class="chat-scroll-marker" aria-hidden="true"></span>', unsafe_allow_html=True)

    if active_page == PAGE_HOME:
        # ── Welcome / Reference-Aligned AI Research Discovery Homepage ──
        render_homepage(
            current_docs=current_docs,
            recent_threads=all_detailed,
            on_switch_thread=switch_thread,
        )
        if st.session_state.pop("_scroll_home_top", False):
            components.html(
                """
                <script>
                    (function() {
                        const win = window.parent;
                        const doc = win.document;
                        const el = doc.querySelector('[data-testid="stAppScrollToBottomContainer"]') || doc.querySelector('section.stMain');
                        if (!el) return;
                        let active = true;
                        const forceTop = () => {
                            if (!active) return;
                            if (el.scrollTop !== 0) {
                                el.scrollTo({ top: 0, behavior: 'instant' });
                            }
                            win.scrollTo(0, 0);
                        };
                        const cleanup = () => {
                            el.removeEventListener('scroll', onScroll);
                            ['wheel', 'touchstart', 'mousedown', 'keydown'].forEach(
                                ev => win.removeEventListener(ev, stop, { capture: true })
                            );
                        };
                        const stop = () => { active = false; cleanup(); };
                        const onScroll = () => { if (active && el.scrollTop > 0) forceTop(); };
                        el.addEventListener('scroll', onScroll, { passive: true });
                        ['wheel', 'touchstart', 'mousedown', 'keydown'].forEach(
                            ev => win.addEventListener(ev, stop, { capture: true, once: true, passive: true })
                        );
                        forceTop();
                        [50, 180, 380, 650, 1000].forEach(ms => setTimeout(forceTop, ms));
                        setTimeout(() => { active = false; cleanup(); }, 1800);
                    })();
                </script>
                """,
                height=0,
            )
    elif active_page == PAGE_RESEARCH_WORKSPACE:
        render_research_workspace_page(user_id=user_id, thread_id=thread_id, current_docs=current_docs)
    elif active_page == PAGE_AI_INTELLIGENCE_HUB:
        render_ai_intelligence_hub_page()
    elif active_page == PAGE_INDIA_AI_DISCOVERY:
        render_india_ai_discovery_page()
    elif active_page == PAGE_RESEARCH_LIBRARY:
        render_research_library_page(user_id=user_id, thread_id=thread_id, current_docs=current_docs)
    elif active_page == PAGE_RESEARCH_HISTORY:
        render_research_history_page(user_id=user_id, on_switch_thread=switch_thread)
    else:
        # ── Upper-left Back to Home button ──
        if st.button("←", key="back_to_home_btn", help="Back to Home", type="secondary"):
            st.session_state["_show_home"] = True
            st.session_state["_active_page"] = PAGE_HOME
            st.session_state["_active_doubt"] = None
            st.session_state["_scroll_home_top"] = True
            st.rerun()

        if st.button(
            "📑" if st.session_state.get("_rail_collapsed") else "📕",
            key="toggle_rail_btn",
            help="Toggle the Activity / Documents / Doubt rail",
        ):
            st.session_state["_rail_collapsed"] = not st.session_state.get("_rail_collapsed", False)
            st.rerun()

        # Attachment / Document Context Indicator
        if current_docs:
            doc_names = ", ".join(
                f"<code>{html.escape(str(d.get('filename', '')))}</code>" for d in current_docs[:3]
            )
            extra = f" +{len(current_docs) - 3} more" if len(current_docs) > 3 else ""
            st.markdown(
                f'<div style="font-size:11.5px; color:var(--accent); margin-bottom:8px; display:flex; align-items:center; gap:6px;">'
                f'<span>📎</span> <span><b>{len(current_docs)} document(s) active:</b> {doc_names}{extra}</span>'
                f'</div>',
                unsafe_allow_html=True,
            )

        if not message_history and not prompt_to_stream and not st.session_state.get("_is_generating"):
            st.markdown(
                """
                <div class="new-chat-empty-state">
                    <h3>✨ New Research Conversation</h3>
                    <p>Ask anything below — Multi-Agent Research, Document Q&amp;A, Coding Assistant, or General Chat.</p>
                </div>
                """,
                unsafe_allow_html=True,
            )

    # ── Handle interrupted / stopped generation from previous run ──
    if is_chat_page and st.session_state.get("_is_generating"):
        st.session_state["_is_generating"] = False
        partial_text = st.session_state.get("_current_stream_text", "").strip()
        partial_agent = st.session_state.get("_current_stream_agent", "General")
        if partial_text:
            append_assistant_message(
                partial_text + "\n\n*(Generation stopped by user)*",
                agent_name=partial_agent,
            )
        st.session_state["_current_stream_text"] = ""
        st.toast("⏹️ Generation stopped.")

    # ── Render existing messages ──
    rendered_messages = message_history if is_chat_page else []
    for idx, msg in enumerate(rendered_messages):
        role = msg["role"]
        content = clean_markdown_content(msg.get("content", ""))
        agent_name = msg.get("agent_name")

        with st.chat_message(role):
            if role == "assistant" and agent_name:
                st.markdown(render_agent_badge(agent_name), unsafe_allow_html=True)
            st.markdown(content)

            if role == "user":
                _, col_u_edit = st.columns([0.9, 0.1])
                with col_u_edit:
                    if st.button(":material/edit:", key=f"edit_btn_{idx}", help="Edit", type="tertiary"):
                        st.session_state["_edit_msg_idx"] = idx
                        st.session_state["_edit_msg_content"] = content
                        st.session_state["_active_doubt"] = None
                        st.rerun()

            elif role == "assistant":
                is_doubt_active = (
                    active_doubt is not None and active_doubt.get("message_index") == idx
                )
                is_last_ai = (idx == len(rendered_messages) - 1)
                current_fb = get_message_feedback(user_id, thread_id, idx)

                col_fb1, col_fb2, col_regen, col_d = st.columns([0.11, 0.11, 0.14, 0.64])
                with col_fb1:
                    if st.button(
                        ":material/thumb_up:",
                        type="tertiary",
                        key=f"fb_like_{idx}",
                        help="Helpful response",
                    ):
                        save_message_feedback(user_id, thread_id, idx, "like")
                        st.rerun()
                with col_fb2:
                    if st.button(
                        ":material/thumb_down:",
                        type="tertiary",
                        key=f"fb_dislike_{idx}",
                        help="Needs improvement",
                    ):
                        save_message_feedback(user_id, thread_id, idx, "dislike")
                        st.rerun()
                with col_regen:
                    if is_last_ai and st.button(
                        ":material/refresh:",
                        type="tertiary",
                        key=f"regen_btn_{idx}",
                        help="Regenerate response",
                    ):
                        last_user_idx = next(
                            (k for k in range(idx - 1, -1, -1) if rendered_messages[k].get("role") == "user"),
                            None,
                        )
                        if last_user_idx is not None:
                            last_prompt = str(rendered_messages[last_user_idx].get("content", ""))
                            user_turn_num = sum(
                                1 for m in rendered_messages[:last_user_idx] if m.get("role") == "user"
                            )
                            try:
                                rewind_for_edit(user_id, thread_id, user_turn_num)
                            except Exception:
                                pass
                            st.session_state["message_history"] = rendered_messages[:last_user_idx]
                            st.session_state["_active_doubt"] = None
                            st.session_state["_trigger_edit"] = last_prompt
                            st.rerun()
                with col_d:
                    if st.button(
                        ":material/help:",
                        type="tertiary",
                        key=f"doubt_btn_{idx}",
                        help="Ask a doubt about this response",
                    ):
                        if is_doubt_active:
                            st.session_state["_active_doubt"] = None
                        else:
                            doubt_meta = get_doubt_meta(user_id, thread_id, idx)
                            if doubt_meta and doubt_meta.get("original_response") == content:
                                orig_prompt = doubt_meta.get("original_prompt", "")
                            else:
                                orig_prompt = ""
                                for p_i in range(idx - 1, -1, -1):
                                    if message_history[p_i].get("role") == "user":
                                        orig_prompt = str(message_history[p_i].get("content", ""))
                                        break
                                if doubt_meta:
                                    clear_doubt_messages(user_id, thread_id, idx)
                                save_doubt_meta(user_id, thread_id, idx, orig_prompt, content)
                            st.session_state["_active_doubt"] = {
                                "message_index": idx,
                                "original_prompt": orig_prompt,
                                "original_response": content,
                            }
                            st.session_state["_rail_tab"] = "doubt"
                            st.session_state["_rail_collapsed"] = False
                        st.rerun()

    # ── Stream new response if user submitted input ──
    if prompt_to_stream:
        pending_filename = st.session_state.get("pending_upload_confirmation")
        if not pending_filename and current_docs:
            pending_filename = current_docs[-1].get("filename")
        normalized_input = prompt_to_stream.strip().lower().rstrip(".!?")
        if pending_filename and normalized_input in {
            "i have uploaded",
            "i uploaded",
            "uploaded",
            "i uploaded files",
            "i uploaded the document",
            "uploaded documents",
        }:
            st.session_state["pending_upload_confirmation"] = None
            num_docs = len(current_docs)
            if num_docs > 1:
                doc_names = ", ".join(f"`{d.get('filename')}`" for d in current_docs)
                confirmation = (
                    f"✅ **{num_docs} documents indexed and ready** ({doc_names}).\n\n"
                    "You can ask questions comparing them, finding specific facts, or summarizing across documents."
                )
            else:
                confirmation = (
                    f"✅ **{pending_filename}** is uploaded and ready.\n\n"
                    "Try asking: *What is the main topic?* or *Summarize the key findings.*"
                )
            confirmation = clean_markdown_content(confirmation)
            with st.chat_message("assistant"):
                st.markdown(render_agent_badge("RAG"), unsafe_allow_html=True)
                st.markdown(confirmation)
            append_assistant_message(confirmation, agent_name="RAG")
            st.rerun()

        st.session_state["pending_upload_confirmation"] = None
        config = make_config(user_id, thread_id)

        with st.chat_message("assistant"):
            stop_placeholder = st.empty()
            with stop_placeholder:
                if st.button("⏹️ Stop Generating", key="stop_gen_active_btn", type="secondary"):
                    pass

            status_holder = {"box": None, "error": False}
            sources_holder = {"web": [], "rag_sources": {}}
            badge_placeholder = st.empty()
            thinking_placeholder = st.empty()
            thinking_placeholder.markdown(
                """
                <div style="display:flex; align-items:center; gap:8px; padding:6px 0;">
                    <span class="thinking-dot"></span>
                    <span class="thinking-dot"></span>
                    <span class="thinking-dot"></span>
                    <span style="color:var(--accent); font-size:13px; font-weight:600; margin-left:4px;">AI Assistant is thinking…</span>
                </div>
                """,
                unsafe_allow_html=True,
            )

            st.session_state["_is_generating"] = True
            st.session_state["_current_stream_text"] = ""
            st.session_state["_current_stream_agent"] = "General"

            activity = ActivityLog()
            gen_idx = len(message_history)

            def _parse_tool_payload(raw_content) -> dict | None:
                if not isinstance(raw_content, str):
                    return None
                try:
                    payload = json.loads(raw_content)
                    return payload if isinstance(payload, dict) else None
                except (ValueError, TypeError):
                    return None

            def stream_response():
                first_token = True
                try:
                    for message_chunk, metadata in chatbot.stream(
                        {
                            "messages": [HumanMessage(content=prompt_to_stream)],
                            "user_id": user_id,
                            "thread_id": thread_id,
                            "next_agent": None,
                            "preferred_agent": (
                                st.session_state.get("_forced_route")
                                if st.session_state.get("_forced_route") not in (None, "auto")
                                else None
                            ),
                            "agent_name": None,
                            "documents": None,
                        },
                        config=config,
                        stream_mode="messages",
                    ):
                        node_name = metadata.get("langgraph_node", "") if isinstance(metadata, dict) else ""
                        if node_name == "supervisor":
                            if not any(s.label.startswith("Supervisor") for s in activity.steps):
                                activity.add("Supervisor routing request", "Classifying intent")
                            continue

                        if isinstance(message_chunk, ToolMessage):
                            tool_name = getattr(message_chunk, "name", "tool")
                            label = tool_status_label(tool_name)
                            if status_holder["box"] is None:
                                status_holder["box"] = st.status(label, expanded=True)
                            else:
                                status_holder["box"].update(label=label, state="running", expanded=True)

                            payload = _parse_tool_payload(message_chunk.content)
                            detail = ""
                            if payload:
                                if payload.get("error"):
                                    detail = str(payload["error"])[:80]
                                elif payload.get("results"):
                                    detail = f"{len(payload['results'])} results"
                                elif payload.get("passages"):
                                    detail = f"{len(payload['passages'])} passages"
                            activity.add(label, detail)
                            if payload:
                                if payload.get("error"):
                                    status_holder["box"].write(f"⚠️ {payload['error']}")
                                elif tool_name == "duckduckgo_search" and payload.get("results"):
                                    results = payload["results"]
                                    status_holder["box"].write(f"Found {len(results)} result(s)")
                                    for r in results[:5]:
                                        if r.get("title") and r.get("link"):
                                            entry = {"title": r["title"], "link": r["link"]}
                                            if entry not in sources_holder["web"]:
                                                sources_holder["web"].append(entry)
                                elif tool_name == "rag_tool" and payload.get("passages"):
                                    passages = payload["passages"]
                                    status_holder["box"].write(f"Retrieved {len(passages)} passage(s)")
                                    for p in passages:
                                        src = p.get("source") or "Document"
                                        if src not in sources_holder["rag_sources"]:
                                            sources_holder["rag_sources"][src] = set()
                                        if p.get("page"):
                                            sources_holder["rag_sources"][src].add(p["page"])

                        if isinstance(message_chunk, AIMessage) and message_chunk.content:
                            tool_calls = getattr(message_chunk, "tool_calls", [])
                            if tool_calls and not str(message_chunk.content).strip():
                                continue
                            if first_token:
                                thinking_placeholder.empty()
                                first_token = False
                                activity.add("Preparing final response", "Synthesizing answer")
                            chunk_str = str(message_chunk.content)
                            st.session_state["_current_stream_text"] += chunk_str
                            yield chunk_str

                except Exception as exc:
                    logger.error("Graph stream error: %s", exc)
                    thinking_placeholder.empty()
                    status_holder["error"] = True
                    activity.error(str(exc)[:120])
                    if status_holder["box"] is not None:
                        status_holder["box"].update(state="error", expanded=True)
                    yield f"\n\n⚠️ Something went wrong while generating a response: {exc}"

            ai_response = st.write_stream(stream_response())
            thinking_placeholder.empty()
            stop_placeholder.empty()
            st.session_state["_is_generating"] = False
            st.session_state["_current_stream_text"] = ""
            st.session_state["activity_by_msg"][gen_idx] = activity.steps

            if status_holder["box"] is not None:
                if status_holder["error"]:
                    status_holder["box"].update(label="⚠️ Tool error", state="error", expanded=True)
                else:
                    status_holder["box"].update(
                        label="✅ Tool finished", state="complete", expanded=False
                    )

            try:
                final_state = chatbot.get_state(config=config)
                agent_name = final_state.values.get("agent_name", "General")
            except Exception:
                agent_name = "General"

            badge_placeholder.markdown(render_agent_badge(agent_name), unsafe_allow_html=True)

            if sources_holder["web"] or sources_holder["rag_sources"]:
                with st.expander(f"📚 Sources & Citations ({len(sources_holder['web']) + len(sources_holder['rag_sources'])})", expanded=False):
                    if sources_holder["web"]:
                        st.markdown("<div style='font-size:11px; font-weight:700; color:var(--accent); text-transform:uppercase; margin-bottom:6px;'>🌐 Web Sources</div>", unsafe_allow_html=True)
                        for s in sources_holder["web"]:
                            st.markdown(f"- [{s['title']}]({s['link']})")
                    if sources_holder["rag_sources"]:
                        st.markdown("<div style='font-size:11px; font-weight:700; color:var(--accent); text-transform:uppercase; margin-top:8px; margin-bottom:6px;'>📄 Document Passages</div>", unsafe_allow_html=True)
                        for src, pages in sources_holder["rag_sources"].items():
                            ext = src.rsplit(".", 1)[-1].lower() if "." in src else ""
                            icon = "📄" if ext == "pdf" else ("📑" if ext == "docx" else ("🗒️" if ext == "md" else "📝"))
                            if pages:
                                pages_str = ", ".join(f"page {p}" for p in sorted(pages))
                                st.markdown(f"- {icon} **{src}** ({pages_str})")
                            else:
                                st.markdown(f"- {icon} **{src}**")

        clean_ai_response = clean_markdown_content(ai_response or "")
        append_assistant_message(clean_ai_response, agent_name=agent_name)
        st.rerun()

    # Smooth auto-scroll to bottom only when inside an active conversation
    if is_chat_page and message_history:
        st.markdown(
            """
            <script>
                (function() {
                    const mainEl = window.parent.document.querySelector('[data-testid="stAppViewContainer"]') || window.parent.document.body;
                    if (mainEl) {
                        mainEl.scrollTo({ top: mainEl.scrollHeight, behavior: 'smooth' });
                    }
                })();
            </script>
            """,
            unsafe_allow_html=True,
        )

# ── Right Intelligence Rail (Activity | Documents | Doubt) ──
if is_chat_page and col_rail is not None:
    with col_rail:
        if active_doubt is not None:
            tabs = st.tabs(["💭 Doubt", "🔎 Activity", "📁 Documents"])
            tab_doubt, tab_act, tab_docs = tabs[0], tabs[1], tabs[2]
        else:
            tabs = st.tabs(["🔎 Activity", "📁 Documents", "💭 Doubt"])
            tab_act, tab_docs, tab_doubt = tabs[0], tabs[1], tabs[2]

        # 1) Agent Activity — real LangGraph events for the last answer
        with tab_act:
            last_ai = next(
                (i for i in range(len(message_history) - 1, -1, -1) if message_history[i].get("role") == "assistant"),
                None,
            )
            steps = st.session_state.get("activity_by_msg", {}).get(last_ai) if last_ai is not None else None
            st.markdown(
                render_activity(steps or [], running=st.session_state.get("_is_generating", False)),
                unsafe_allow_html=True,
            )

        # 2) Document Intelligence — real indexed docs + working actions
        with tab_docs:
            if not current_docs:
                st.markdown(
                    '<div class="rail-card"><div style="font-size:12px;color:var(--text-secondary);text-align:center;padding:10px;">'
                    "No documents indexed yet. Attach a file to enable document Q&amp;A.</div></div>",
                    unsafe_allow_html=True,
                )
            for d in current_docs:
                fname = d.get("filename", "document")
                chunks = d.get("chunks", 0)
                pages = d.get("non_empty_pages", d.get("documents"))
                meta_bits = [f"{chunks} chunks"]
                if pages:
                    meta_bits.append(f"{pages} pages")
                st.markdown(
                    f'<div class="doc-card"><div class="doc-name">📄 {html.escape(str(fname))}</div>'
                    f'<div class="doc-meta">{" · ".join(meta_bits)} · indexed ✓</div></div>',
                    unsafe_allow_html=True,
                )
                a1, a2 = st.columns(2)
                with a1:
                    if st.button("Summary", key=f"di_sum_{fname}"):
                        st.markdown(doc_intel.summary(user_id, thread_id, fname))
                    if st.button("Key Findings", key=f"di_find_{fname}"):
                        st.markdown(doc_intel.key_findings(user_id, thread_id, fname))
                with a2:
                    if st.button("Extract Text", key=f"di_ext_{fname}"):
                        st.text_area("Extracted text", value=doc_intel.extract_text(user_id, thread_id, fname), height=200, key=f"di_ext_ta_{fname}")
                    if st.button("Citations", key=f"di_cit_{fname}"):
                        st.markdown(doc_intel.citations(user_id, thread_id, fname))

        # 3) Contextual Doubt — existing SQLite-backed flow, unchanged
        with tab_doubt:
            if active_doubt is None:
                st.markdown(
                    '<div class="rail-card"><div style="font-size:12px;color:var(--text-secondary);text-align:center;padding:10px;">'
                    "Click <b>❓ Ask Doubt</b> on any answer to ask a follow-up without changing the main chat.</div></div>",
                    unsafe_allow_html=True,
                )
            else:
                d_idx = active_doubt["message_index"]
                d_prompt = active_doubt.get("original_prompt", "")
                d_resp = active_doubt.get("original_response", "")

                col_dh_title, col_dh_close = st.columns([0.84, 0.16])
                with col_dh_title:
                    st.markdown(
                        '<div style="display:flex;align-items:center;gap:8px;"><span style="font-size:1.1rem;">💭</span>'
                        '<span style="font-weight:700;background:linear-gradient(135deg,var(--doubt-accent),var(--doubt-accent-2));'
                        '-webkit-background-clip:text;-webkit-text-fill-color:transparent;background-clip:text;">Ask Doubt</span></div>',
                        unsafe_allow_html=True,
                    )
                with col_dh_close:
                    if st.button("✕", key="close_doubt_panel_btn", help="Close doubt window"):
                        st.session_state["_active_doubt"] = None
                        st.rerun()

                doubt_messages = get_doubt_messages(user_id, thread_id, d_idx)
                doubt_container = st.container(height=320, key="doubt-chat-history")
                with doubt_container:
                    if not doubt_messages:
                        st.markdown(
                            '<div style="text-align:center;padding:20px 8px;color:var(--text-secondary);font-size:12.5px;">'
                            '<div style="font-size:1.5rem;margin-bottom:6px;">🤔</div>'
                            '<b style="color:var(--text-primary);">Ask a follow-up doubt</b><br>'
                            "Clarify this response without affecting the main chat.</div>",
                            unsafe_allow_html=True,
                        )
                    else:
                        for d_msg in doubt_messages:
                            with st.chat_message(d_msg.get("role", "user")):
                                st.markdown(d_msg.get("content", ""))

                if doubt_messages:
                    if st.button("🗑️ Clear doubts", key=f"clear_doubt_hist_{d_idx}", help="Clear doubt conversation for this response"):
                        clear_doubt_messages(user_id, thread_id, d_idx)
                        st.rerun()

                with st.form(key=f"doubt_form_{d_idx}", clear_on_submit=True):
                    f_col_in, f_col_btn = st.columns([0.72, 0.28])
                    with f_col_in:
                        new_doubt_text = st.text_input(
                            "Your doubt", placeholder="Ask your doubt here...", label_visibility="collapsed",
                            key=f"doubt_text_input_{d_idx}",
                        )
                    with f_col_btn:
                        submit_doubt = st.form_submit_button("Send", type="primary", use_container_width=True)

                if submit_doubt and new_doubt_text and new_doubt_text.strip():
                    query_to_process = new_doubt_text.strip()
                    add_doubt_message(user_id, thread_id, d_idx, "user", query_to_process)
                    history_for_llm = get_doubt_messages(user_id, thread_id, d_idx)[:-1]
                    with doubt_container:
                        with st.chat_message("user"):
                            st.markdown(query_to_process)
                        with st.chat_message("assistant"):
                            with st.spinner("Clarifying..."):
                                answer = answer_doubt(
                                    original_prompt=d_prompt,
                                    original_response=d_resp,
                                    doubt_history=history_for_llm,
                                    new_query=query_to_process,
                                )
                                st.markdown(answer)
                    add_doubt_message(user_id, thread_id, d_idx, "assistant", answer)
                    st.rerun()
