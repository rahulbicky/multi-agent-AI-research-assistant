"""Shared FastAPI dependencies with authenticated user & scoped workspace resolution."""

from __future__ import annotations

from fastapi import Depends, Header, HTTPException, Query

from core import auth
from core.config import settings

DEFAULT_USER_ID = "local"
DEFAULT_WORKSPACE_ID = "default"


def get_user_id(authorization: str | None = Header(default=None)) -> str:
    """
    Resolve the authenticated user id from an ``Authorization: Bearer <token>`` header.

    Unverified ``X-User-Id`` headers are never trusted. When no Bearer token is
    supplied:
      - If ``AUTH_REQUIRED=true`` (or ``LOCAL_SINGLE_USER=false``), raises HTTP 401.
      - Otherwise (local single-user desktop mode), returns ``"local"``.
    """
    if authorization and authorization.lower().startswith("bearer "):
        token = authorization[7:].strip()
        payload = auth.verify_access_token(token)
        if not payload:
            raise HTTPException(status_code=401, detail="Invalid or expired authentication token.")
        return str(payload["sub"])

    if settings.auth_required or not settings.local_single_user:
        raise HTTPException(status_code=401, detail="Authentication required.")
    return DEFAULT_USER_ID


def get_workspace_id(
    workspace_id: str = Query(default=DEFAULT_WORKSPACE_ID),
    user_id: str = Depends(get_user_id),
) -> str:
    """
    Resolve the research workspace id, isolated per authenticated user when
    running with user accounts.
    """
    clean_ws = (workspace_id or DEFAULT_WORKSPACE_ID).strip() or DEFAULT_WORKSPACE_ID
    if user_id == DEFAULT_USER_ID:
        return clean_ws
    prefix = f"{user_id}:"
    return clean_ws if clean_ws.startswith(prefix) else f"{prefix}{clean_ws}"
