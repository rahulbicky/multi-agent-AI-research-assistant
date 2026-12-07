"""
core/research_store.py
======================
SQLite persistence layer for the AI Research Discovery Platform.

Stores and queries real data without fabrication:
- Discovery items & feed refresh metadata (papers, global news, India AI updates, models, GitHub AI projects)
- Research Library (saved papers & bookmarks)
- Research Reports (generated analyses, comparisons, literature reviews, digests)
- Research Notes
- Research Activity Log (analyses, comparisons, reports, library actions, chats)
- Followed Research Topics & Important Update Notifications
- Quick Stats computed directly from live database and vector store counts
"""

from __future__ import annotations

import hashlib
import json
import logging
import sqlite3
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from core.config import settings

logger = logging.getLogger(__name__)

_STORE_LOCK = threading.RLock()
_CONNS: dict[str, sqlite3.Connection] = {}


def _get_conn(db_path: Optional[str] = None) -> sqlite3.Connection:
    """Return a thread-safe SQLite connection for the configured database path."""
    path = str(db_path or settings.db_path)
    with _STORE_LOCK:
        conn = _CONNS.get(path)
        if conn is None:
            conn = sqlite3.connect(path, check_same_thread=False, timeout=15.0)
            conn.row_factory = sqlite3.Row
            try:
                conn.execute("PRAGMA journal_mode=WAL")
            except sqlite3.Error:
                pass
            _ensure_tables(conn)
            _CONNS[path] = conn
        return conn


def _ensure_tables(conn: sqlite3.Connection) -> None:
    """Create all Research Platform tables and indexes if missing."""
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS discovery_items (
            item_key        TEXT PRIMARY KEY,
            feed_type       TEXT NOT NULL,
            title           TEXT NOT NULL,
            subtitle        TEXT DEFAULT '',
            category        TEXT DEFAULT '',
            status          TEXT DEFAULT '',
            source          TEXT DEFAULT '',
            url             TEXT DEFAULT '',
            published_date  TEXT DEFAULT '',
            published_ts    REAL DEFAULT 0.0,
            summary         TEXT DEFAULT '',
            groq_summary    TEXT DEFAULT '',
            extra_json      TEXT DEFAULT '{}',
            fetched_at      TEXT DEFAULT ''
        );
        CREATE INDEX IF NOT EXISTS idx_discovery_feed_ts
            ON discovery_items(feed_type, published_ts DESC);

        CREATE TABLE IF NOT EXISTS discovery_meta (
            feed_type              TEXT PRIMARY KEY,
            last_updated_iso       TEXT DEFAULT '',
            last_updated_epoch     REAL DEFAULT 0.0,
            refresh_interval_hours REAL DEFAULT 4.0,
            sources_used           TEXT DEFAULT '[]',
            last_error             TEXT DEFAULT '',
            item_count             INTEGER DEFAULT 0
        );

        CREATE TABLE IF NOT EXISTS research_library (
            lib_id          TEXT PRIMARY KEY,
            workspace_id    TEXT NOT NULL DEFAULT 'default',
            item_type       TEXT NOT NULL,
            title           TEXT NOT NULL,
            url             TEXT DEFAULT '',
            source          TEXT DEFAULT '',
            category        TEXT DEFAULT '',
            authors         TEXT DEFAULT '',
            published_date  TEXT DEFAULT '',
            summary         TEXT DEFAULT '',
            groq_summary    TEXT DEFAULT '',
            notes           TEXT DEFAULT '',
            saved_at        TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        CREATE INDEX IF NOT EXISTS idx_library_ws_type
            ON research_library(workspace_id, item_type, saved_at DESC);

        CREATE TABLE IF NOT EXISTS research_reports (
            report_id       TEXT PRIMARY KEY,
            workspace_id    TEXT NOT NULL DEFAULT 'default',
            title           TEXT NOT NULL,
            report_type     TEXT NOT NULL,
            prompt          TEXT DEFAULT '',
            content         TEXT NOT NULL,
            sources_json    TEXT DEFAULT '[]',
            created_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        CREATE INDEX IF NOT EXISTS idx_reports_ws_created
            ON research_reports(workspace_id, created_at DESC);

        CREATE TABLE IF NOT EXISTS research_notes (
            note_id             TEXT PRIMARY KEY,
            workspace_id        TEXT NOT NULL DEFAULT 'default',
            title               TEXT NOT NULL,
            content             TEXT NOT NULL,
            tags                TEXT DEFAULT '',
            linked_url          TEXT DEFAULT '',
            linked_source_title TEXT DEFAULT '',
            folder              TEXT DEFAULT 'General',
            pinned              INTEGER DEFAULT 0,
            created_at          TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at          TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS research_activity (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            workspace_id    TEXT NOT NULL DEFAULT 'default',
            activity_type   TEXT NOT NULL,
            title           TEXT NOT NULL,
            detail          TEXT DEFAULT '',
            target_page     TEXT DEFAULT '',
            created_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        CREATE INDEX IF NOT EXISTS idx_activity_ws_created
            ON research_activity(workspace_id, id DESC);

        CREATE TABLE IF NOT EXISTS followed_topics (
            workspace_id    TEXT NOT NULL DEFAULT 'default',
            topic           TEXT NOT NULL,
            followed_at     TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            PRIMARY KEY (workspace_id, topic)
        );

        CREATE TABLE IF NOT EXISTS feed_notifications (
            notif_id        TEXT PRIMARY KEY,
            title           TEXT NOT NULL,
            feed_type       TEXT NOT NULL,
            url             TEXT DEFAULT '',
            is_read         INTEGER DEFAULT 0,
            created_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS research_projects (
            project_id      TEXT PRIMARY KEY,
            workspace_id    TEXT NOT NULL DEFAULT 'default',
            name            TEXT NOT NULL,
            topic           TEXT DEFAULT '',
            description     TEXT DEFAULT '',
            created_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        """
    )
    # Safe column migrations for upgraded Research Notebook fields
    note_cols = {c[1] for c in conn.execute("PRAGMA table_info(research_notes)").fetchall()}
    for col_name, col_def in (
        ("linked_source_title", "TEXT DEFAULT ''"),
        ("folder", "TEXT DEFAULT 'General'"),
        ("pinned", "INTEGER DEFAULT 0"),
    ):
        if col_name not in note_cols:
            conn.execute(f"ALTER TABLE research_notes ADD COLUMN {col_name} {col_def}")
    conn.commit()


def _make_item_key(feed_type: str, title: str, url: str) -> str:
    raw = f"{feed_type}|{(url or '').strip().lower()}|{(title or '').strip().lower()}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:24]


# ---------------------------------------------------------------------------
# Discovery Feeds Persistence
# ---------------------------------------------------------------------------

def save_discovery_feed(
    feed_type: str,
    items: List[dict],
    last_updated_iso: str,
    last_updated_epoch: float,
    refresh_interval_hours: float,
    sources_used: Optional[List[str]] = None,
    last_error: str = "",
    db_path: Optional[str] = None,
) -> None:
    """Persist fetched feed items and metadata atomically in SQLite."""
    conn = _get_conn(db_path)
    sources_json = json.dumps(list(sources_used or []), ensure_ascii=False)

    with _STORE_LOCK:
        # Preserve any previously cached Groq summaries for identical item keys
        existing_summaries: dict[str, str] = {}
        try:
            for row in conn.execute(
                "SELECT item_key, groq_summary FROM discovery_items WHERE feed_type = ? AND groq_summary != ''",
                (feed_type,),
            ).fetchall():
                existing_summaries[row["item_key"]] = row["groq_summary"]
        except sqlite3.Error:
            pass

        with conn:
            conn.execute("DELETE FROM discovery_items WHERE feed_type = ?", (feed_type,))
            for item in items:
                title = item.get("title") or item.get("headline") or ""
                url = item.get("url") or ""
                key = _make_item_key(feed_type, title, url)
                groq_sum = item.get("groq_summary") or existing_summaries.get(key, "")
                extra = {
                    k: v
                    for k, v in item.items()
                    if k
                    not in {
                        "title",
                        "headline",
                        "authors",
                        "publisher",
                        "category",
                        "status",
                        "source",
                        "url",
                        "published_date",
                        "published_ts",
                        "summary",
                        "groq_summary",
                    }
                }
                conn.execute(
                    """
                    INSERT OR REPLACE INTO discovery_items (
                        item_key, feed_type, title, subtitle, category, status,
                        source, url, published_date, published_ts, summary,
                        groq_summary, extra_json, fetched_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        key,
                        feed_type,
                        title,
                        item.get("authors") or item.get("publisher") or "",
                        item.get("category") or "",
                        item.get("status") or "",
                        item.get("source") or item.get("publisher") or "",
                        url,
                        item.get("published_date") or "",
                        float(item.get("published_ts") or 0.0),
                        item.get("summary") or "",
                        groq_sum,
                        json.dumps(extra, ensure_ascii=False),
                        last_updated_iso,
                    ),
                )

                # Record concise unread notification for latest top entries (deduped by PK)
                if len(items) > 0 and title and feed_type in {"research_papers", "global_ai_news", "india_ai_updates"}:
                    conn.execute(
                        """
                        INSERT OR IGNORE INTO feed_notifications (notif_id, title, feed_type, url)
                        VALUES (?, ?, ?, ?)
                        """,
                        (key, title, feed_type, url),
                    )

            conn.execute(
                """
                INSERT OR REPLACE INTO discovery_meta (
                    feed_type, last_updated_iso, last_updated_epoch,
                    refresh_interval_hours, sources_used, last_error, item_count
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    feed_type,
                    last_updated_iso,
                    float(last_updated_epoch or 0.0),
                    float(refresh_interval_hours),
                    sources_json,
                    last_error or "",
                    len(items),
                ),
            )


def load_discovery_feed(feed_type: str, db_path: Optional[str] = None) -> Optional[dict]:
    """Load cached feed items and metadata from SQLite, or None if not stored yet."""
    conn = _get_conn(db_path)
    with _STORE_LOCK:
        meta = conn.execute(
            "SELECT * FROM discovery_meta WHERE feed_type = ?",
            (feed_type,),
        ).fetchone()
        rows = conn.execute(
            """
            SELECT * FROM discovery_items
            WHERE feed_type = ?
            ORDER BY published_ts DESC, rowid ASC
            """,
            (feed_type,),
        ).fetchall()

    if not meta and not rows:
        return None

    items: List[dict] = []
    for r in rows:
        extra = {}
        try:
            extra = json.loads(r["extra_json"] or "{}")
        except Exception:
            extra = {}

        entry: Dict[str, Any] = {
            **extra,
            "item_key": r["item_key"],
            "title": r["title"],
            "headline": r["title"],
            "category": r["category"],
            "status": r["status"],
            "source": r["source"],
            "url": r["url"],
            "published_date": r["published_date"],
            "published_ts": float(r["published_ts"] or 0.0),
            "summary": r["summary"],
            "groq_summary": r["groq_summary"] or "",
        }
        if feed_type == "research_papers":
            entry["authors"] = r["subtitle"]
        else:
            entry["publisher"] = r["subtitle"] or r["source"]
        items.append(entry)

    try:
        sources_used = json.loads((meta["sources_used"] if meta else "") or "[]")
    except Exception:
        sources_used = []

    last_err = (meta["last_error"] if meta else "") or ""
    return {
        "feed_name": feed_type,
        "last_updated_iso": (meta["last_updated_iso"] if meta else "") or "",
        "last_updated_epoch": float(meta["last_updated_epoch"] if meta else 0.0),
        "refresh_interval_hours": float(meta["refresh_interval_hours"] if meta else 4.0),
        "sources_used": sources_used,
        "errors": [last_err] if last_err else [],
        "items": items,
    }


def update_item_groq_summary(
    item_key: str,
    groq_summary: str,
    db_path: Optional[str] = None,
) -> None:
    """Persist an AI-generated summary for a discovery item in SQLite."""
    conn = _get_conn(db_path)
    with _STORE_LOCK:
        with conn:
            conn.execute(
                "UPDATE discovery_items SET groq_summary = ? WHERE item_key = ?",
                (groq_summary.strip(), item_key),
            )
            conn.execute(
                "UPDATE research_library SET groq_summary = ? WHERE lib_id = ?",
                (groq_summary.strip(), item_key),
            )


def search_discovery_items(query: str, limit: int = 24, db_path: Optional[str] = None) -> List[dict]:
    """Search across persisted papers, news, India AI updates, models, and GitHub projects."""
    q = (query or "").strip().lower()
    if not q:
        return []
    conn = _get_conn(db_path)
    like = f"%{q}%"
    with _STORE_LOCK:
        rows = conn.execute(
            """
            SELECT * FROM discovery_items
            WHERE LOWER(title) LIKE ?
               OR LOWER(summary) LIKE ?
               OR LOWER(category) LIKE ?
               OR LOWER(source) LIKE ?
               OR LOWER(subtitle) LIKE ?
            ORDER BY published_ts DESC
            LIMIT ?
            """,
            (like, like, like, like, like, limit),
        ).fetchall()
    return [dict(r) for r in rows]


# ---------------------------------------------------------------------------
# Research Library (Saved Papers & Bookmarks)
# ---------------------------------------------------------------------------

def save_to_library(
    item: dict,
    item_type: str = "paper",
    workspace_id: str = "default",
    notes: str = "",
    db_path: Optional[str] = None,
) -> str:
    """Save a research paper, news story, India AI update, model, or GitHub repo to Library."""
    title = (item.get("title") or item.get("headline") or "").strip()
    url = (item.get("url") or "").strip()
    if not title:
        raise ValueError("Cannot save an item with an empty title.")

    lib_id = item.get("item_key") or _make_item_key(item_type, title, url)
    conn = _get_conn(db_path)
    with _STORE_LOCK:
        with conn:
            conn.execute(
                """
                INSERT INTO research_library (
                    lib_id, workspace_id, item_type, title, url, source,
                    category, authors, published_date, summary, groq_summary, notes
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(lib_id) DO UPDATE SET
                    notes = CASE WHEN excluded.notes != '' THEN excluded.notes ELSE research_library.notes END,
                    groq_summary = CASE WHEN excluded.groq_summary != '' THEN excluded.groq_summary ELSE research_library.groq_summary END
                """,
                (
                    lib_id,
                    workspace_id,
                    item_type,
                    title,
                    url,
                    item.get("source") or item.get("publisher") or "",
                    item.get("category") or "",
                    item.get("authors") or item.get("publisher") or "",
                    item.get("published_date") or "",
                    item.get("summary") or "",
                    item.get("groq_summary") or "",
                    notes or "",
                ),
            )
    log_activity(
        activity_type="bookmark" if item_type != "paper" else "saved_paper",
        title=title,
        detail=f"Saved {item_type} from {item.get('source') or item.get('publisher') or 'feed'}",
        target_page="Research Library",
        workspace_id=workspace_id,
        db_path=db_path,
    )
    return lib_id


def list_library_items(
    item_type: Optional[str] = None,
    workspace_id: str = "default",
    search_query: str = "",
    db_path: Optional[str] = None,
) -> List[dict]:
    """List saved papers or bookmarks ordered most recent first."""
    conn = _get_conn(db_path)
    sql = "SELECT * FROM research_library WHERE workspace_id = ?"
    params: List[Any] = [workspace_id]
    if item_type == "bookmarks":
        sql += " AND item_type != 'paper'"
    elif item_type:
        sql += " AND item_type = ?"
        params.append(item_type)
    if search_query.strip():
        like = f"%{search_query.strip().lower()}%"
        sql += " AND (LOWER(title) LIKE ? OR LOWER(summary) LIKE ? OR LOWER(category) LIKE ? OR LOWER(notes) LIKE ?)"
        params.extend([like, like, like, like])
    sql += " ORDER BY saved_at DESC"
    with _STORE_LOCK:
        rows = conn.execute(sql, params).fetchall()
    return [dict(r) for r in rows]


def is_in_library(
    title: str,
    url: str = "",
    item_type: str = "paper",
    item_key: str = "",
    workspace_id: str = "default",
    db_path: Optional[str] = None,
) -> bool:
    conn = _get_conn(db_path)
    key = item_key or _make_item_key(item_type, title, url)
    with _STORE_LOCK:
        row = conn.execute(
            "SELECT 1 FROM research_library WHERE (lib_id = ? OR (LOWER(title) = ? AND workspace_id = ?)) LIMIT 1",
            (key, title.strip().lower(), workspace_id),
        ).fetchone()
    return row is not None


def update_library_note(
    lib_id: str,
    notes: str,
    workspace_id: Optional[str] = None,
    db_path: Optional[str] = None,
) -> bool:
    conn = _get_conn(db_path)
    with _STORE_LOCK:
        with conn:
            if workspace_id:
                cur = conn.execute(
                    "UPDATE research_library SET notes = ? WHERE lib_id = ? AND workspace_id = ?",
                    (notes, lib_id, workspace_id),
                )
            else:
                cur = conn.execute("UPDATE research_library SET notes = ? WHERE lib_id = ?", (notes, lib_id))
            return cur.rowcount > 0


def remove_from_library(
    lib_id: str,
    workspace_id: Optional[str] = None,
    db_path: Optional[str] = None,
) -> bool:
    conn = _get_conn(db_path)
    with _STORE_LOCK:
        with conn:
            if workspace_id:
                cur = conn.execute(
                    "DELETE FROM research_library WHERE lib_id = ? AND workspace_id = ?",
                    (lib_id, workspace_id),
                )
            else:
                cur = conn.execute("DELETE FROM research_library WHERE lib_id = ?", (lib_id,))
            return cur.rowcount > 0


# ---------------------------------------------------------------------------
# Research Reports
# ---------------------------------------------------------------------------

def save_research_report(
    title: str,
    report_type: str,
    content: str,
    prompt: str = "",
    sources: Optional[List[str]] = None,
    workspace_id: str = "default",
    db_path: Optional[str] = None,
) -> str:
    report_id = f"rep_{uuid.uuid4().hex[:12]}"
    conn = _get_conn(db_path)
    with _STORE_LOCK:
        with conn:
            conn.execute(
                """
                INSERT INTO research_reports (
                    report_id, workspace_id, title, report_type, prompt, content, sources_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    report_id,
                    workspace_id,
                    title.strip()[:160] or "Research Output",
                    report_type,
                    prompt,
                    content,
                    json.dumps(list(sources or []), ensure_ascii=False),
                ),
            )
    log_activity(
        activity_type=report_type.lower().replace(" ", "_"),
        title=title.strip()[:120] or report_type,
        detail=f"Generated {report_type}",
        target_page="Research History",
        workspace_id=workspace_id,
        db_path=db_path,
    )
    return report_id


def list_research_reports(
    report_type: Optional[str] = None,
    workspace_id: str = "default",
    limit: int = 50,
    db_path: Optional[str] = None,
) -> List[dict]:
    conn = _get_conn(db_path)
    sql = "SELECT * FROM research_reports WHERE workspace_id = ?"
    params: List[Any] = [workspace_id]
    if report_type:
        sql += " AND report_type = ?"
        params.append(report_type)
    sql += " ORDER BY created_at DESC LIMIT ?"
    params.append(limit)
    with _STORE_LOCK:
        rows = conn.execute(sql, params).fetchall()
    out = []
    for r in rows:
        item = dict(r)
        try:
            item["sources"] = json.loads(item.get("sources_json") or "[]")
        except Exception:
            item["sources"] = []
        out.append(item)
    return out


def get_research_report(
    report_id: str,
    workspace_id: str = "default",
    db_path: Optional[str] = None,
) -> Optional[dict]:
    """Fetch a single research report by ID and workspace (no row limit)."""
    conn = _get_conn(db_path)
    with _STORE_LOCK:
        row = conn.execute(
            "SELECT * FROM research_reports WHERE report_id = ? AND workspace_id = ?",
            (report_id, workspace_id),
        ).fetchone()
    if not row:
        return None
    item = dict(row)
    try:
        item["sources"] = json.loads(item.get("sources_json") or "[]")
    except Exception:
        item["sources"] = []
    return item


def delete_research_report(
    report_id: str,
    workspace_id: Optional[str] = None,
    db_path: Optional[str] = None,
) -> bool:
    conn = _get_conn(db_path)
    with _STORE_LOCK:
        with conn:
            if workspace_id:
                cur = conn.execute(
                    "DELETE FROM research_reports WHERE report_id = ? AND workspace_id = ?",
                    (report_id, workspace_id),
                )
            else:
                cur = conn.execute("DELETE FROM research_reports WHERE report_id = ?", (report_id,))
            return cur.rowcount > 0


# ---------------------------------------------------------------------------
# Research Notes
# ---------------------------------------------------------------------------

def save_research_note(
    title: str,
    content: str,
    tags: str = "",
    linked_url: str = "",
    note_id: Optional[str] = None,
    workspace_id: str = "default",
    db_path: Optional[str] = None,
    *,
    linked_source_title: str = "",
    folder: str = "General",
    pinned: bool = False,
) -> str:
    nid = note_id or f"note_{uuid.uuid4().hex[:12]}"
    clean_folder = (folder or "General").strip() or "General"
    conn = _get_conn(db_path)
    with _STORE_LOCK:
        if note_id:
            existing = conn.execute(
                "SELECT workspace_id FROM research_notes WHERE note_id = ?",
                (note_id,),
            ).fetchone()
            if existing and existing["workspace_id"] != workspace_id:
                raise PermissionError("Note belongs to another workspace.")
        with conn:
            conn.execute(
                """
                INSERT INTO research_notes (
                    note_id, workspace_id, title, content, tags,
                    linked_url, linked_source_title, folder, pinned
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(note_id) DO UPDATE SET
                    title = excluded.title,
                    content = excluded.content,
                    tags = excluded.tags,
                    linked_url = excluded.linked_url,
                    linked_source_title = excluded.linked_source_title,
                    folder = excluded.folder,
                    pinned = excluded.pinned,
                    updated_at = CURRENT_TIMESTAMP
                """,
                (
                    nid,
                    workspace_id,
                    title.strip() or "Untitled Note",
                    content.strip(),
                    tags.strip(),
                    linked_url.strip(),
                    linked_source_title.strip(),
                    clean_folder,
                    1 if pinned else 0,
                ),
            )
    log_activity(
        activity_type="research_note",
        title=title.strip() or "Untitled Note",
        detail=f"Saved note ({clean_folder})",
        target_page="Research Notebook",
        workspace_id=workspace_id,
        db_path=db_path,
    )
    return nid


def get_research_note(
    note_id: str,
    workspace_id: str = "default",
    db_path: Optional[str] = None,
) -> Optional[dict]:
    conn = _get_conn(db_path)
    with _STORE_LOCK:
        row = conn.execute(
            "SELECT * FROM research_notes WHERE note_id = ? AND workspace_id = ?",
            (note_id, workspace_id),
        ).fetchone()
    if not row:
        return None
    item = dict(row)
    item["pinned"] = bool(item.get("pinned", 0))
    return item


def append_to_research_note(
    note_id: str,
    snippet: str,
    source_url: str = "",
    source_title: str = "",
    workspace_id: str = "default",
    db_path: Optional[str] = None,
) -> bool:
    """Append selected content & optional citation to an existing note in the same workspace."""
    conn = _get_conn(db_path)
    with _STORE_LOCK:
        row = conn.execute(
            "SELECT content, linked_url, linked_source_title FROM research_notes WHERE note_id = ? AND workspace_id = ?",
            (note_id, workspace_id),
        ).fetchone()
        if not row:
            return False
        existing_content = (row["content"] or "").rstrip()
        addition = snippet.strip()
        if source_url or source_title:
            cite_label = source_title.strip() or source_url.strip()
            cite_line = f"\n\n> Source: [{cite_label}]({source_url.strip()})" if source_url.strip() else f"\n\n> Source: {cite_label}"
            addition = f"{addition}{cite_line}"
        new_content = f"{existing_content}\n\n---\n\n{addition}" if existing_content else addition
        new_url = row["linked_url"] or source_url.strip()
        new_src_title = row["linked_source_title"] or source_title.strip()
        with conn:
            conn.execute(
                """
                UPDATE research_notes
                SET content = ?, linked_url = ?, linked_source_title = ?, updated_at = CURRENT_TIMESTAMP
                WHERE note_id = ? AND workspace_id = ?
                """,
                (new_content, new_url, new_src_title, note_id, workspace_id),
            )
    return True


def list_research_notes(
    workspace_id: str = "default",
    q: str = "",
    folder: str = "",
    tag: str = "",
    db_path: Optional[str] = None,
) -> List[dict]:
    conn = _get_conn(db_path)
    sql = "SELECT * FROM research_notes WHERE workspace_id = ?"
    params: List[Any] = [workspace_id]
    if folder and folder.lower() != "all":
        sql += " AND LOWER(COALESCE(folder, 'General')) = ?"
        params.append(folder.strip().lower())
    if tag:
        sql += " AND LOWER(COALESCE(tags, '')) LIKE ?"
        params.append(f"%{tag.strip().lower()}%")
    if q:
        ql = f"%{q.strip().lower()}%"
        sql += " AND (LOWER(title) LIKE ? OR LOWER(content) LIKE ? OR LOWER(COALESCE(tags, '')) LIKE ?)"
        params.extend([ql, ql, ql])
    sql += " ORDER BY COALESCE(pinned, 0) DESC, updated_at DESC"
    with _STORE_LOCK:
        rows = conn.execute(sql, params).fetchall()
    out = []
    for r in rows:
        item = dict(r)
        item["pinned"] = bool(item.get("pinned", 0))
        out.append(item)
    return out


def delete_research_note(
    note_id: str,
    workspace_id: Optional[str] = None,
    db_path: Optional[str] = None,
) -> bool:
    conn = _get_conn(db_path)
    with _STORE_LOCK:
        with conn:
            if workspace_id:
                cur = conn.execute(
                    "DELETE FROM research_notes WHERE note_id = ? AND workspace_id = ?",
                    (note_id, workspace_id),
                )
            else:
                cur = conn.execute("DELETE FROM research_notes WHERE note_id = ?", (note_id,))
            return cur.rowcount > 0


# ---------------------------------------------------------------------------
# Research Projects
# ---------------------------------------------------------------------------

def create_research_project(
    name: str,
    topic: str = "",
    description: str = "",
    workspace_id: str = "default",
    db_path: Optional[str] = None,
) -> dict:
    pid = f"proj_{uuid.uuid4().hex[:10]}"
    now = datetime.now(timezone.utc).isoformat()
    conn = _get_conn(db_path)
    with _STORE_LOCK:
        with conn:
            conn.execute(
                """
                INSERT INTO research_projects (project_id, workspace_id, name, topic, description, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (pid, workspace_id, name.strip() or "Untitled Project", topic.strip(), description.strip(), now, now),
            )
    return {
        "project_id": pid,
        "workspace_id": workspace_id,
        "name": name.strip() or "Untitled Project",
        "topic": topic.strip(),
        "description": description.strip(),
        "created_at": now,
        "updated_at": now,
    }


def list_research_projects(workspace_id: str = "default", db_path: Optional[str] = None) -> List[dict]:
    conn = _get_conn(db_path)
    with _STORE_LOCK:
        rows = conn.execute(
            "SELECT * FROM research_projects WHERE workspace_id = ? ORDER BY updated_at DESC",
            (workspace_id,),
        ).fetchall()
    return [dict(r) for r in rows]


def rename_research_project(
    project_id: str,
    name: str,
    workspace_id: Optional[str] = None,
    db_path: Optional[str] = None,
) -> bool:
    now = datetime.now(timezone.utc).isoformat()
    conn = _get_conn(db_path)
    with _STORE_LOCK:
        with conn:
            if workspace_id:
                cur = conn.execute(
                    "UPDATE research_projects SET name = ?, updated_at = ? WHERE project_id = ? AND workspace_id = ?",
                    (name.strip(), now, project_id, workspace_id),
                )
            else:
                cur = conn.execute(
                    "UPDATE research_projects SET name = ?, updated_at = ? WHERE project_id = ?",
                    (name.strip(), now, project_id),
                )
            return cur.rowcount > 0


def delete_research_project(
    project_id: str,
    workspace_id: Optional[str] = None,
    db_path: Optional[str] = None,
) -> bool:
    conn = _get_conn(db_path)
    with _STORE_LOCK:
        with conn:
            if workspace_id:
                cur = conn.execute(
                    "DELETE FROM research_projects WHERE project_id = ? AND workspace_id = ?",
                    (project_id, workspace_id),
                )
            else:
                cur = conn.execute("DELETE FROM research_projects WHERE project_id = ?", (project_id,))
            return cur.rowcount > 0


# ---------------------------------------------------------------------------
# Research Activity Timeline
# ---------------------------------------------------------------------------

def log_activity(
    activity_type: str,
    title: str,
    detail: str = "",
    target_page: str = "",
    workspace_id: str = "default",
    db_path: Optional[str] = None,
) -> None:
    conn = _get_conn(db_path)
    with _STORE_LOCK:
        with conn:
            conn.execute(
                """
                INSERT INTO research_activity (workspace_id, activity_type, title, detail, target_page)
                VALUES (?, ?, ?, ?, ?)
                """,
                (workspace_id, activity_type, title[:160], detail[:300], target_page),
            )


def list_recent_activities(
    activity_type: Optional[str] = None,
    workspace_id: str = "default",
    limit: int = 40,
    db_path: Optional[str] = None,
) -> List[dict]:
    conn = _get_conn(db_path)
    sql = "SELECT * FROM research_activity WHERE workspace_id = ?"
    params: List[Any] = [workspace_id]
    if activity_type:
        sql += " AND activity_type = ?"
        params.append(activity_type)
    sql += " ORDER BY id DESC LIMIT ?"
    params.append(limit)
    with _STORE_LOCK:
        rows = conn.execute(sql, params).fetchall()
    return [dict(r) for r in rows]


# ---------------------------------------------------------------------------
# Followed Topics & Feed Notifications
# ---------------------------------------------------------------------------

def get_followed_topics(workspace_id: str = "default", db_path: Optional[str] = None) -> List[str]:
    conn = _get_conn(db_path)
    with _STORE_LOCK:
        rows = conn.execute(
            "SELECT topic FROM followed_topics WHERE workspace_id = ? ORDER BY followed_at ASC",
            (workspace_id,),
        ).fetchall()
    return [r["topic"] for r in rows]


def set_followed_topics(
    topics: List[str],
    workspace_id: str = "default",
    db_path: Optional[str] = None,
) -> None:
    conn = _get_conn(db_path)
    with _STORE_LOCK:
        with conn:
            conn.execute("DELETE FROM followed_topics WHERE workspace_id = ?", (workspace_id,))
            for topic in topics:
                t = (topic or "").strip()
                if t:
                    conn.execute(
                        "INSERT OR IGNORE INTO followed_topics (workspace_id, topic) VALUES (?, ?)",
                        (workspace_id, t),
                    )


def list_notifications(limit: int = 12, unread_only: bool = False, db_path: Optional[str] = None) -> List[dict]:
    conn = _get_conn(db_path)
    sql = "SELECT * FROM feed_notifications"
    if unread_only:
        sql += " WHERE is_read = 0"
    sql += " ORDER BY created_at DESC, rowid DESC LIMIT ?"
    with _STORE_LOCK:
        rows = conn.execute(sql, (limit,)).fetchall()
    return [dict(r) for r in rows]


def count_unread_notifications(db_path: Optional[str] = None) -> int:
    conn = _get_conn(db_path)
    with _STORE_LOCK:
        row = conn.execute("SELECT COUNT(*) FROM feed_notifications WHERE is_read = 0").fetchone()
    return int(row[0] if row else 0)


def mark_notifications_read(db_path: Optional[str] = None) -> None:
    conn = _get_conn(db_path)
    with _STORE_LOCK:
        with conn:
            conn.execute("UPDATE feed_notifications SET is_read = 1 WHERE is_read = 0")


# ---------------------------------------------------------------------------
# Quick Stats (100% Real DB & Filesystem Counts)
# ---------------------------------------------------------------------------

def count_uploaded_documents(current_docs: Optional[List[dict]] = None) -> int:
    """Count unique indexed documents persisted on disk plus any in-memory session docs."""
    seen: set[tuple[str, str]] = set()
    vs_root = Path(settings.vector_store_dir)
    if vs_root.exists():
        for meta_file in vs_root.glob("*/*/metadata.json"):
            try:
                entries = json.loads(meta_file.read_text(encoding="utf-8"))
                if isinstance(entries, list):
                    thread_key = f"{meta_file.parent.parent.name}:{meta_file.parent.name}"
                    for entry in entries:
                        fname = str((entry or {}).get("filename") or "").strip()
                        if fname:
                            seen.add((thread_key, fname))
            except Exception:
                continue
    for d in current_docs or []:
        fname = str((d or {}).get("filename") or "").strip()
        if fname:
            seen.add(("active_session", fname))
    return len(seen)


def list_all_uploaded_documents(user_id: Optional[str] = None) -> List[dict]:
    """Return metadata for persisted uploaded documents, scoped by user_id when provided."""
    docs: List[dict] = []
    vs_root = Path(settings.vector_store_dir)
    if not vs_root.exists():
        return docs
    pattern = f"{re.sub(r'[^a-zA-Z0-9_\\-]', '_', user_id)}/*/metadata.json" if user_id else "*/*/metadata.json"
    for meta_file in sorted(vs_root.glob(pattern), key=lambda p: p.stat().st_mtime, reverse=True):
        try:
            entries = json.loads(meta_file.read_text(encoding="utf-8"))
            if isinstance(entries, list):
                uid_dir = meta_file.parent.parent.name
                tid_dir = meta_file.parent.name
                for entry in entries:
                    if isinstance(entry, dict) and entry.get("filename"):
                        docs.append({
                            **entry,
                            "store_user": uid_dir,
                            "store_thread": tid_dir,
                        })
        except Exception:
            continue
    return docs


def get_quick_stats(
    current_docs: Optional[List[dict]] = None,
    india_registry_count: int = 0,
    workspace_id: str = "default",
    db_path: Optional[str] = None,
) -> Dict[str, int]:
    """Compute Quick Stats strictly from live SQLite tables and filesystem metadata."""
    conn = _get_conn(db_path)
    with _STORE_LOCK:
        saved_papers = int(
            conn.execute(
                "SELECT COUNT(*) FROM research_library WHERE workspace_id = ? AND item_type = 'paper'",
                (workspace_id,),
            ).fetchone()[0]
        )
        bookmarks = int(
            conn.execute(
                "SELECT COUNT(*) FROM research_library WHERE workspace_id = ? AND item_type != 'paper'",
                (workspace_id,),
            ).fetchone()[0]
        )
        available_news = int(
            conn.execute(
                "SELECT COUNT(*) FROM discovery_items WHERE feed_type = 'global_ai_news'",
            ).fetchone()[0]
        )
        india_live_updates = int(
            conn.execute(
                "SELECT COUNT(*) FROM discovery_items WHERE feed_type = 'india_ai_updates'",
            ).fetchone()[0]
        )
        research_papers = int(
            conn.execute(
                "SELECT COUNT(*) FROM discovery_items WHERE feed_type = 'research_papers'",
            ).fetchone()[0]
        )
        reports_count = int(
            conn.execute(
                "SELECT COUNT(*) FROM research_reports WHERE workspace_id = ?",
                (workspace_id,),
            ).fetchone()[0]
        )

    return {
        "saved_papers": saved_papers,
        "bookmarks": bookmarks,
        "available_news": available_news,
        "india_updates": india_live_updates if india_live_updates > 0 else india_registry_count,
        "india_live_updates": india_live_updates,
        "research_papers": research_papers,
        "research_reports": reports_count,
        "uploaded_documents": count_uploaded_documents(current_docs),
    }
