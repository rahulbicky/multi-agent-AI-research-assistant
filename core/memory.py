"""
core/memory.py
==============
SQLite checkpointer factory with per-user isolation.

Each unique (user_id, thread_id) pair is stored as a separate LangGraph
checkpoint thread — complete isolation at the database level.

Conversation management
------------------------
Thread titles are stored in a lightweight ``thread_titles`` table that this
module owns.  The LangGraph ``checkpoints`` / ``writes`` tables remain
untouched by application code — deletions use direct SQL to avoid
re-implementing LangGraph internals.

Migration path to PostgreSQL
------------------------------
Install `langgraph-checkpoint-postgres` and replace SqliteSaver with
AsyncPostgresSaver from that package. The rest of the code is identical.
"""

from __future__ import annotations

import logging
import sqlite3
import threading

from langgraph.checkpoint.sqlite import SqliteSaver

from core.config import settings

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Single shared SQLite connection (thread-safe for read-heavy Streamlit use)
# ---------------------------------------------------------------------------

_connection: sqlite3.Connection | None = None
_checkpointer: SqliteSaver | None = None
_DB_LOCK = threading.RLock()

# Maximum allowed length for a conversation title (characters)
MAX_TITLE_LENGTH = 120


def _get_connection() -> sqlite3.Connection:
    """Return (and lazily initialise) the shared SQLite connection."""
    with _DB_LOCK:
        global _connection
        if _connection is None:
            get_checkpointer()  # initialises _connection as a side-effect
        assert _connection is not None
        return _connection


def _ensure_title_table(conn: sqlite3.Connection) -> None:
    """
    Create the ``thread_titles`` metadata table if it does not yet exist.

    Schema
    ------
    composite_thread_id  TEXT  PRIMARY KEY  — "{user_id}:{thread_id}"
    title                TEXT  NOT NULL     — human-readable conversation name
    updated_at           TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    """
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS thread_titles (
            composite_thread_id TEXT PRIMARY KEY,
            title               TEXT NOT NULL,
            updated_at          TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    try:
        cols = [c[1] for c in conn.execute("PRAGMA table_info(thread_titles)").fetchall()]
        if "updated_at" not in cols:
            conn.execute("ALTER TABLE thread_titles ADD COLUMN updated_at TIMESTAMP")
            conn.execute("UPDATE thread_titles SET updated_at = CURRENT_TIMESTAMP WHERE updated_at IS NULL")
    except Exception as exc:
        logger.warning("Column migration note for thread_titles: %s", exc)
    conn.commit()


def _ensure_settings_table(conn: sqlite3.Connection) -> None:
    """
    Create the ``user_settings`` table for persisting preferences like theme.
    """
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS user_settings (
            setting_key   TEXT PRIMARY KEY,
            setting_value TEXT NOT NULL
        )
        """
    )
    conn.commit()


def get_checkpointer() -> SqliteSaver:
    """
    Return the singleton SqliteSaver.

    Uses a re-entrant lock, a 15-second busy timeout, and WAL journal mode
    so concurrent FastAPI threadpool requests share SQLite safely.
    """
    global _connection, _checkpointer

    with _DB_LOCK:
        if _checkpointer is None:
            logger.info("Initialising SQLite checkpointer at %s", settings.db_path)
            _connection = sqlite3.connect(
                database=settings.db_path,
                check_same_thread=False,
                timeout=15.0,
            )
            try:
                _connection.execute("PRAGMA journal_mode=WAL")
                _connection.execute("PRAGMA synchronous=NORMAL")
            except sqlite3.Error as exc:
                logger.warning("Could not configure SQLite WAL pragmas: %s", exc)
            _checkpointer = SqliteSaver(conn=_connection)
            # Ensure our auxiliary tables exist on first connection
            _ensure_title_table(_connection)
            _ensure_settings_table(_connection)

        return _checkpointer


def make_config(user_id: str, thread_id: str) -> dict:
    """
    Build a LangGraph run config that isolates this (user, thread) pair.

    The composite key ``{user_id}:{thread_id}`` is used as the LangGraph
    thread_id so that two different users with the same thread UUID never
    share state.
    """
    composite_thread_id = f"{user_id}:{thread_id}"
    return {
        "configurable": {"thread_id": composite_thread_id},
        "metadata": {"user_id": user_id, "thread_id": thread_id},
        "recursion_limit": settings.max_agent_steps,
        "run_name": "chat_turn",
    }


def list_user_threads(user_id: str) -> list[str]:
    """
    Return all thread_ids that belong to a specific user.

    Queries SQLite directly so legacy/unrecognized checkpoint serialization rows
    for other threads never break thread listing, and strictly scopes results
    to ``{user_id}:`` to preserve user isolation.
    """
    prefix = f"{user_id}:"
    threads: list[str] = []
    with _DB_LOCK:
        conn = _get_connection()

        try:
            rows = conn.execute(
                "SELECT DISTINCT thread_id FROM checkpoints WHERE thread_id LIKE ?",
                (f"{prefix}%",),
            ).fetchall()
            for (composite,) in rows:
                if isinstance(composite, str) and composite.startswith(prefix):
                    raw_tid = composite[len(prefix):]
                    if raw_tid and raw_tid not in threads:
                        threads.append(raw_tid)
        except Exception as exc:
            logger.warning("Could not list threads from checkpoints for user %s: %s", user_id, exc)

        try:
            _ensure_title_table(conn)
            title_rows = conn.execute(
                "SELECT composite_thread_id FROM thread_titles WHERE composite_thread_id LIKE ? ORDER BY updated_at DESC",
                (f"{prefix}%",),
            ).fetchall()
            for (composite,) in title_rows:
                if isinstance(composite, str) and composite.startswith(prefix):
                    raw_tid = composite[len(prefix):]
                    if raw_tid and raw_tid not in threads:
                        threads.append(raw_tid)
        except Exception as exc:
            logger.warning("Could not list threads from thread_titles for user %s: %s", user_id, exc)

    return threads


# ---------------------------------------------------------------------------
# Title management
# ---------------------------------------------------------------------------

def save_thread_title(user_id: str, thread_id: str, title: str) -> None:
    """
    Persist the display title for a (user_id, thread_id) pair.

    Validates:
    - ``title`` is non-empty after stripping whitespace.
    - ``title`` does not exceed MAX_TITLE_LENGTH characters.
    - Only the owner ``user_id`` can write this record (composite key
      embeds the user_id so another user's key would never match).
    """
    title = title.strip()
    if not title:
        raise ValueError("Conversation title cannot be empty.")
    if len(title) > MAX_TITLE_LENGTH:
        raise ValueError(
            f"Title too long ({len(title)} chars). Maximum is {MAX_TITLE_LENGTH}."
        )

    composite = f"{user_id}:{thread_id}"
    with _DB_LOCK:
        conn = _get_connection()
        _ensure_title_table(conn)
        conn.execute(
            """
            INSERT INTO thread_titles (composite_thread_id, title, updated_at)
            VALUES (?, ?, CURRENT_TIMESTAMP)
            ON CONFLICT(composite_thread_id) DO UPDATE SET
                title = excluded.title,
                updated_at = CURRENT_TIMESTAMP
            """,
            (composite, title),
        )
        conn.commit()
    logger.info("Saved title for %s: %r", composite, title)


def touch_thread(user_id: str, thread_id: str) -> None:
    """Update the updated_at timestamp for a conversation thread."""
    composite = f"{user_id}:{thread_id}"
    with _DB_LOCK:
        conn = _get_connection()
        _ensure_title_table(conn)
        conn.execute(
            "UPDATE thread_titles SET updated_at = CURRENT_TIMESTAMP WHERE composite_thread_id = ?",
            (composite,),
        )
        conn.commit()


def get_thread_title(user_id: str, thread_id: str) -> str | None:
    """
    Return the persisted title for a (user_id, thread_id) pair, or None if
    no title has been saved yet.
    """
    composite = f"{user_id}:{thread_id}"
    with _DB_LOCK:
        conn = _get_connection()
        _ensure_title_table(conn)
        row = conn.execute(
            "SELECT title FROM thread_titles WHERE composite_thread_id = ?",
            (composite,),
        ).fetchone()
    return row[0] if row else None


def load_all_thread_titles(user_id: str) -> dict[str, str]:
    """
    Return a mapping of ``{thread_id: title}`` for every thread that has a
    persisted title for this user, ordered by most recently updated.
    """
    prefix = f"{user_id}:"
    with _DB_LOCK:
        conn = _get_connection()
        _ensure_title_table(conn)
        rows = conn.execute(
            """
            SELECT composite_thread_id, title
            FROM thread_titles
            WHERE composite_thread_id LIKE ?
            ORDER BY updated_at DESC
            """,
            (f"{prefix}%",),
        ).fetchall()
    result: dict[str, str] = {}
    for composite, title in rows:
        if composite.startswith(prefix):
            tid = composite[len(prefix):]
            result[tid] = title
    return result


def load_all_threads_detailed(user_id: str) -> list[dict]:
    """
    Return all threads for a user ordered by updated_at descending.
    Each item is: {"thread_id": tid, "title": title, "updated_at": str}
    """
    prefix = f"{user_id}:"
    with _DB_LOCK:
        conn = _get_connection()
        _ensure_title_table(conn)
        rows = conn.execute(
            """
            SELECT composite_thread_id, title, COALESCE(updated_at, CURRENT_TIMESTAMP)
            FROM thread_titles
            WHERE composite_thread_id LIKE ?
            ORDER BY updated_at DESC
            """,
            (f"{prefix}%",),
        ).fetchall()
    result = []
    for composite, title, updated_at in rows:
        if composite.startswith(prefix):
            tid = composite[len(prefix):]
            result.append({
                "thread_id": tid,
                "title": title,
                "updated_at": str(updated_at),
            })
    return result


# ---------------------------------------------------------------------------
# Thread deletion
# ---------------------------------------------------------------------------

def delete_thread(user_id: str, thread_id: str) -> bool:
    """
    Permanently remove all LangGraph checkpoint data and the title record for
    a (user_id, thread_id) pair from the SQLite database.

    Safety
    ------
    - The composite key ``{user_id}:{thread_id}`` is used for all DELETE
      statements so that one user can never accidentally delete another's data.
    - Deletions from ``checkpoints``, ``writes``, and ``thread_titles`` are
      all performed inside a single transaction; on failure the transaction is
      rolled back and no partial state is left.
    - If the thread does not exist the function returns False without error.

    Returns True on success, False if the thread did not exist.
    """
    composite = f"{user_id}:{thread_id}"
    with _DB_LOCK:
        conn = _get_connection()
        _ensure_title_table(conn)

        try:
            with conn:                      # transaction — auto-commit or rollback
                # Remove all checkpoints for this thread
                cur = conn.execute(
                    "DELETE FROM checkpoints WHERE thread_id = ?", (composite,)
                )
                deleted_checkpoints = cur.rowcount

                # Remove all write records for this thread
                conn.execute(
                    "DELETE FROM writes WHERE thread_id = ?", (composite,)
                )

                # Remove the title record
                conn.execute(
                    "DELETE FROM thread_titles WHERE composite_thread_id = ?",
                    (composite,),
                )

                # Remove any message feedback
                conn.execute(
                    "DELETE FROM message_feedback WHERE composite_thread_id = ?",
                    (composite,),
                )

                # Remove any contextual doubt conversations and messages
                _ensure_doubt_tables(conn)
                conn.execute(
                    """
                    DELETE FROM doubt_messages WHERE doubt_id IN (
                        SELECT doubt_id FROM doubt_conversations WHERE user_id = ? AND parent_thread_id = ?
                    )
                    """,
                    (user_id, thread_id),
                )
                conn.execute(
                    "DELETE FROM doubt_conversations WHERE user_id = ? AND parent_thread_id = ?",
                    (user_id, thread_id),
                )

            if deleted_checkpoints == 0:
                logger.warning(
                    "delete_thread: no checkpoints found for %s — may already be deleted",
                    composite,
                )
                return False

            logger.info(
                "Deleted thread %s: removed %d checkpoint row(s)",
                composite, deleted_checkpoints,
            )
            return True

        except sqlite3.Error as exc:
            logger.error("delete_thread failed for %s: %s", composite, exc)
            raise RuntimeError(f"Failed to delete conversation: {exc}") from exc


# ---------------------------------------------------------------------------
# Conversation Search
# ---------------------------------------------------------------------------

def search_user_threads(user_id: str, query: str) -> list[str]:
    """
    Search conversation titles and message content for a user.
    Returns a deduplicated list of matching raw thread_ids.
    """
    cleaned_query = (query or "").strip().lower()
    if not cleaned_query:
        return list_user_threads(user_id)

    prefix = f"{user_id}:"
    matching_threads: list[str] = []
    with _DB_LOCK:
        conn = _get_connection()
        _ensure_title_table(conn)

        # 1. Search in thread_titles table
        try:
            cur = conn.execute(
                "SELECT composite_thread_id FROM thread_titles WHERE composite_thread_id LIKE ? AND LOWER(title) LIKE ?",
                (f"{prefix}%", f"%{cleaned_query}%"),
            )
            for (comp,) in cur.fetchall():
                if comp.startswith(prefix):
                    tid = comp[len(prefix):]
                    if tid not in matching_threads:
                        matching_threads.append(tid)
        except sqlite3.Error as exc:
            logger.warning("Error searching thread titles: %s", exc)

        # 2. Search in writes table (channel='messages')
        try:
            q_bytes = f"%{cleaned_query}%".encode("utf-8")
            cur = conn.execute(
                "SELECT DISTINCT thread_id FROM writes WHERE thread_id LIKE ? AND channel='messages' AND value LIKE ?",
                (f"{prefix}%", q_bytes),
            )
            for (comp,) in cur.fetchall():
                if comp.startswith(prefix):
                    tid = comp[len(prefix):]
                    if tid not in matching_threads:
                        matching_threads.append(tid)
        except sqlite3.Error as exc:
            logger.warning("Error searching message writes: %s", exc)

    return matching_threads


# ---------------------------------------------------------------------------
# User Preferences / Settings (e.g. Theme)
# ---------------------------------------------------------------------------

def get_user_setting(user_id: str, key: str, default: str = "") -> str:
    """Retrieve a persisted user preference from SQLite."""
    composite = f"{user_id}:{key}"
    with _DB_LOCK:
        conn = _get_connection()
        _ensure_settings_table(conn)
        row = conn.execute(
            "SELECT setting_value FROM user_settings WHERE setting_key = ?",
            (composite,),
        ).fetchone()
        if row:
            return row[0]
        # Check global fallback setting
        row_global = conn.execute(
            "SELECT setting_value FROM user_settings WHERE setting_key = ?",
            (key,),
        ).fetchone()
    return row_global[0] if row_global else default


def set_user_setting(user_id: str, key: str, value: str) -> None:
    """Save a user preference persistently in SQLite."""
    composite = f"{user_id}:{key}"
    with _DB_LOCK:
        conn = _get_connection()
        _ensure_settings_table(conn)
        conn.execute(
            "INSERT OR REPLACE INTO user_settings (setting_key, setting_value) VALUES (?, ?)",
            (composite, str(value)),
        )
        conn.commit()


# ---------------------------------------------------------------------------
# Message Feedback (Thumbs Up / Down)
# ---------------------------------------------------------------------------

def _ensure_feedback_table(conn: sqlite3.Connection) -> None:
    """Create message_feedback table if it does not exist."""
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS message_feedback (
            composite_thread_id TEXT,
            message_index       INTEGER,
            feedback            TEXT NOT NULL,
            created_at          TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            PRIMARY KEY (composite_thread_id, message_index)
        )
        """
    )
    conn.commit()


def save_message_feedback(user_id: str, thread_id: str, message_index: int, feedback: str) -> None:
    """Save user thumbs up / down feedback for an assistant response."""
    composite = f"{user_id}:{thread_id}"
    with _DB_LOCK:
        conn = _get_connection()
        _ensure_feedback_table(conn)
        conn.execute(
            """
            INSERT OR REPLACE INTO message_feedback (composite_thread_id, message_index, feedback)
            VALUES (?, ?, ?)
            """,
            (composite, message_index, feedback),
        )
        conn.commit()


def get_message_feedback(user_id: str, thread_id: str, message_index: int) -> str | None:
    """Retrieve saved feedback ('like' | 'dislike') for a message, or None."""
    composite = f"{user_id}:{thread_id}"
    with _DB_LOCK:
        conn = _get_connection()
        _ensure_feedback_table(conn)
        row = conn.execute(
            "SELECT feedback FROM message_feedback WHERE composite_thread_id = ? AND message_index = ?",
            (composite, message_index),
        ).fetchone()
    return row[0] if row else None


# ---------------------------------------------------------------------------
# Checkpoint Rewinding (Regenerate / Edit Message)
# ---------------------------------------------------------------------------

def rewind_for_regeneration(user_id: str, thread_id: str) -> str | None:
    """
    Rewind the checkpoint state for a thread to regenerate the last AI response.
    Removes the last turn (the last HumanMessage and all subsequent AI/tool messages).
    Returns the content of the removed HumanMessage so the caller can re-stream it,
    or None if no HumanMessage was found.
    """
    from langchain_core.messages import HumanMessage, RemoveMessage
    from core.graph import chatbot

    config = make_config(user_id, thread_id)
    state = chatbot.get_state(config)
    msgs = state.values.get("messages", [])
    if not msgs:
        return None

    last_human_idx = None
    for i in range(len(msgs) - 1, -1, -1):
        if isinstance(msgs[i], HumanMessage):
            last_human_idx = i
            break

    if last_human_idx is None:
        return None

    last_user_prompt = str(msgs[last_human_idx].content)
    to_remove = msgs[last_human_idx:]
    chatbot.update_state(
        config,
        {"messages": [RemoveMessage(id=m.id) for m in to_remove if getattr(m, "id", None)]},
    )
    return last_user_prompt


def rewind_for_edit(user_id: str, thread_id: str, user_message_index: int) -> bool:
    """
    Rewind the checkpoint state to allow editing a previous user message.
    `user_message_index` is the 0-based index of the HumanMessage among all HumanMessages.
    Removes that HumanMessage and all subsequent messages.
    Returns True on success, False if the target index is invalid.
    """
    from langchain_core.messages import HumanMessage, RemoveMessage
    from core.graph import chatbot

    config = make_config(user_id, thread_id)
    state = chatbot.get_state(config)
    msgs = state.values.get("messages", [])
    if not msgs:
        return False

    human_count = 0
    target_idx = None
    for i, m in enumerate(msgs):
        if isinstance(m, HumanMessage):
            if human_count == user_message_index:
                target_idx = i
                break
            human_count += 1

    if target_idx is None:
        return False

    to_remove = msgs[target_idx:]
    chatbot.update_state(
        config,
        {"messages": [RemoveMessage(id=m.id) for m in to_remove if getattr(m, "id", None)]},
    )
    return True


# ---------------------------------------------------------------------------
# Contextual Doubt Window (Task 5)
# ---------------------------------------------------------------------------

def _ensure_doubt_tables(conn: sqlite3.Connection) -> None:
    """
    Ensure the tables for contextual doubt conversations exist in SQLite.

    doubt_conversations:
        doubt_id TEXT PRIMARY KEY ("{user_id}:{parent_thread_id}:{message_index}")
        user_id TEXT NOT NULL
        parent_thread_id TEXT NOT NULL
        message_index INTEGER NOT NULL
        original_prompt TEXT
        original_response TEXT
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP

    doubt_messages:
        id                  INTEGER PRIMARY KEY AUTOINCREMENT
        doubt_id            TEXT NOT NULL
        role                TEXT NOT NULL ('user' | 'assistant')
        content             TEXT NOT NULL
        created_at          TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    """
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS doubt_conversations (
            doubt_id            TEXT PRIMARY KEY,
            user_id             TEXT NOT NULL,
            parent_thread_id    TEXT NOT NULL,
            message_index       INTEGER NOT NULL,
            original_prompt     TEXT,
            original_response   TEXT,
            created_at          TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS doubt_messages (
            id                  INTEGER PRIMARY KEY AUTOINCREMENT,
            doubt_id            TEXT NOT NULL,
            role                TEXT NOT NULL,
            content             TEXT NOT NULL,
            created_at          TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_doubt_messages_doubt_id ON doubt_messages(doubt_id)"
    )
    conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_doubt_conv_lookup ON doubt_conversations(user_id, parent_thread_id, message_index)"
    )
    conn.commit()


def make_doubt_id(user_id: str, thread_id: str, message_index: int) -> str:
    """Generate the unique composite doubt ID for an assistant message."""
    return f"{user_id}:{thread_id}:{message_index}"


def save_doubt_meta(
    user_id: str,
    thread_id: str,
    message_index: int,
    original_prompt: str,
    original_response: str,
) -> str:
    """
    Save metadata for a contextual doubt conversation attached to an assistant message.
    Returns the composite doubt_id.
    """
    doubt_id = make_doubt_id(user_id, thread_id, message_index)
    with _DB_LOCK:
        conn = _get_connection()
        _ensure_doubt_tables(conn)
        conn.execute(
            """
            INSERT OR REPLACE INTO doubt_conversations (
                doubt_id, user_id, parent_thread_id, message_index, original_prompt, original_response
            ) VALUES (?, ?, ?, ?, ?, ?)
            """,
            (doubt_id, user_id, thread_id, message_index, original_prompt, original_response),
        )
        conn.commit()
    return doubt_id


def get_doubt_meta(user_id: str, thread_id: str, message_index: int) -> dict | None:
    """
    Retrieve stored metadata for a doubt conversation.
    Returns a dict with {doubt_id, original_prompt, original_response, created_at} or None.
    """
    doubt_id = make_doubt_id(user_id, thread_id, message_index)
    with _DB_LOCK:
        conn = _get_connection()
        _ensure_doubt_tables(conn)
        row = conn.execute(
            """
            SELECT doubt_id, original_prompt, original_response, created_at
            FROM doubt_conversations
            WHERE doubt_id = ?
            """,
            (doubt_id,),
        ).fetchone()
    if not row:
        return None
    return {
        "doubt_id": row[0],
        "original_prompt": row[1] or "",
        "original_response": row[2] or "",
        "created_at": row[3],
    }


def add_doubt_message(
    user_id: str,
    thread_id: str,
    message_index: int,
    role: str,
    content: str,
) -> None:
    """Append a user or assistant message to the doubt conversation."""
    doubt_id = make_doubt_id(user_id, thread_id, message_index)
    with _DB_LOCK:
        conn = _get_connection()
        _ensure_doubt_tables(conn)
        conn.execute(
            """
            INSERT INTO doubt_messages (doubt_id, role, content)
            VALUES (?, ?, ?)
            """,
            (doubt_id, role, content),
        )
        conn.commit()


def get_doubt_messages(user_id: str, thread_id: str, message_index: int) -> list[dict]:
    """
    Return all messages in the doubt conversation for an assistant response,
    ordered chronologically.
    Returns list of dicts: [{"role": str, "content": str, "created_at": str}]
    """
    doubt_id = make_doubt_id(user_id, thread_id, message_index)
    with _DB_LOCK:
        conn = _get_connection()
        _ensure_doubt_tables(conn)
        rows = conn.execute(
            """
            SELECT role, content, created_at
            FROM doubt_messages
            WHERE doubt_id = ?
            ORDER BY id ASC
            """,
            (doubt_id,),
        ).fetchall()
    return [{"role": r[0], "content": r[1], "created_at": r[2]} for r in rows]


def clear_doubt_messages(user_id: str, thread_id: str, message_index: int) -> None:
    """Clear all messages for a specific doubt conversation."""
    doubt_id = make_doubt_id(user_id, thread_id, message_index)
    with _DB_LOCK:
        conn = _get_connection()
        _ensure_doubt_tables(conn)
        conn.execute("DELETE FROM doubt_messages WHERE doubt_id = ?", (doubt_id,))
        conn.commit()
