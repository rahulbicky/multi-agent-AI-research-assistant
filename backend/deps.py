"""Shared FastAPI dependencies.

The platform is single-user local by default, but the user id can be supplied
via the ``X-User-Id`` header so the data model (which is already isolated by a
``"{user_id}:{thread_id}"`` composite key) can support multi-user deployments
later without any schema change.
"""

from __future__ import annotations

from fastapi import Header, Query

DEFAULT_USER_ID = "local"
DEFAULT_WORKSPACE_ID = "default"


def get_user_id(x_user_id: str | None = Header(default=None)) -> str:
    """Resolve the current user id from the ``X-User-Id`` header."""
    return (x_user_id or DEFAULT_USER_ID).strip() or DEFAULT_USER_ID


def get_workspace_id(
    workspace_id: str = Query(default=DEFAULT_WORKSPACE_ID),
) -> str:
    """Resolve the research workspace id (scopes library/reports/notes)."""
    return (workspace_id or DEFAULT_WORKSPACE_ID).strip() or DEFAULT_WORKSPACE_ID