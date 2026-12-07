"""
core/auth.py
============
Zero-dependency authentication and session token management:
- Salted PBKDF2-HMAC-SHA256 password hashing (120,000 iterations)
- HMAC-SHA256 signed bearer tokens with expiration and constant-time verification
- Thread-safe SQLite `users` table (RLock + timeout=15.0 + WAL)
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import logging
import secrets
import sqlite3
import threading
import time
import uuid
from typing import Optional

from core.config import settings

logger = logging.getLogger(__name__)

_AUTH_LOCK = threading.RLock()
_AUTH_CONN: Optional[sqlite3.Connection] = None
_RUNTIME_SECRET: Optional[str] = None

_PBKDF2_ITERATIONS = 120_000
_DEFAULT_TOKEN_TTL_SECONDS = 7 * 24 * 3600  # 7 days


def _get_signing_secret() -> bytes:
    global _RUNTIME_SECRET
    configured = (getattr(settings, "auth_secret", "") or "").strip()
    if configured:
        return configured.encode("utf-8")
    with _AUTH_LOCK:
        if _RUNTIME_SECRET is None:
            _RUNTIME_SECRET = secrets.token_urlsafe(32)
            logger.warning("AUTH_SECRET not set; using ephemeral per-process signing key.")
        return _RUNTIME_SECRET.encode("utf-8")


def _get_conn() -> sqlite3.Connection:
    global _AUTH_CONN
    with _AUTH_LOCK:
        if _AUTH_CONN is None:
            _AUTH_CONN = sqlite3.connect(
                settings.db_path,
                check_same_thread=False,
                timeout=15.0,
            )
            _AUTH_CONN.row_factory = sqlite3.Row
            try:
                _AUTH_CONN.execute("PRAGMA journal_mode=WAL")
                _AUTH_CONN.execute("PRAGMA synchronous=NORMAL")
            except sqlite3.Error:
                pass
            _AUTH_CONN.execute(
                """
                CREATE TABLE IF NOT EXISTS users (
                    user_id       TEXT PRIMARY KEY,
                    username      TEXT UNIQUE NOT NULL,
                    password_hash TEXT NOT NULL,
                    role          TEXT NOT NULL DEFAULT 'user',
                    created_at    TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            _AUTH_CONN.commit()
        return _AUTH_CONN


def hash_password(password: str, salt: Optional[str] = None) -> str:
    """Hash a password with a 16-byte random salt using PBKDF2-HMAC-SHA256."""
    if not password or len(password) < 8:
        raise ValueError("Password must be at least 8 characters long.")
    salt_hex = salt or secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        bytes.fromhex(salt_hex),
        _PBKDF2_ITERATIONS,
    )
    return f"pbkdf2_sha256${_PBKDF2_ITERATIONS}${salt_hex}${dk.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Verify a plaintext password against a stored PBKDF2 hash in constant time."""
    try:
        alg, iters_s, salt_hex, expected_hex = stored_hash.split("$", 3)
        if alg != "pbkdf2_sha256":
            return False
        dk = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            bytes.fromhex(salt_hex),
            int(iters_s),
        )
        return hmac.compare_digest(dk.hex(), expected_hex)
    except Exception:
        return False


def register_user(username: str, password: str) -> dict:
    """Create a new user account; raises ValueError on invalid or duplicate username."""
    clean_user = (username or "").strip().lower()
    if not clean_user or len(clean_user) < 3 or len(clean_user) > 48:
        raise ValueError("Username must be 3-48 characters.")
    if not all(c.isalnum() or c in "._-" for c in clean_user):
        raise ValueError("Username may only contain letters, numbers, '.', '_', '-'.")

    pw_hash = hash_password(password)
    uid = f"usr_{uuid.uuid4().hex[:12]}"
    conn = _get_conn()
    with _AUTH_LOCK:
        existing = conn.execute(
            "SELECT 1 FROM users WHERE username = ?",
            (clean_user,),
        ).fetchone()
        if existing:
            raise ValueError("Username already exists.")
        with conn:
            conn.execute(
                "INSERT INTO users (user_id, username, password_hash, role) VALUES (?, ?, ?, 'user')",
                (uid, clean_user, pw_hash),
            )
    return {"user_id": uid, "username": clean_user, "role": "user"}


def authenticate_user(username: str, password: str) -> Optional[dict]:
    """Authenticate username/password; returns user dict or None."""
    clean_user = (username or "").strip().lower()
    if not clean_user or not password:
        return None
    conn = _get_conn()
    with _AUTH_LOCK:
        row = conn.execute(
            "SELECT user_id, username, password_hash, role FROM users WHERE username = ?",
            (clean_user,),
        ).fetchone()
    if not row or not verify_password(password, row["password_hash"]):
        return None
    return {"user_id": row["user_id"], "username": row["username"], "role": row["role"]}


def get_user_by_id(user_id: str) -> Optional[dict]:
    conn = _get_conn()
    with _AUTH_LOCK:
        row = conn.execute(
            "SELECT user_id, username, role, created_at FROM users WHERE user_id = ?",
            (user_id,),
        ).fetchone()
    return dict(row) if row else None


def _b64url_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64url_decode(s: str) -> bytes:
    pad = "=" * (-len(s) % 4)
    return base64.urlsafe_b64decode((s + pad).encode("ascii"))


def create_access_token(user_id: str, username: str, ttl_seconds: int = _DEFAULT_TOKEN_TTL_SECONDS) -> str:
    """Create a signed HMAC-SHA256 bearer token."""
    now = int(time.time())
    payload = {
        "sub": user_id,
        "username": username,
        "iat": now,
        "exp": now + ttl_seconds,
    }
    body = _b64url_encode(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
    sig = hmac.new(_get_signing_secret(), body.encode("ascii"), hashlib.sha256).digest()
    return f"{body}.{_b64url_encode(sig)}"


def verify_access_token(token: str) -> Optional[dict]:
    """Verify token signature and expiration; returns payload dict or None."""
    if not token or "." not in token:
        return None
    try:
        body, sig_b64 = token.split(".", 1)
        expected_sig = hmac.new(_get_signing_secret(), body.encode("ascii"), hashlib.sha256).digest()
        provided_sig = _b64url_decode(sig_b64)
        if not hmac.compare_digest(expected_sig, provided_sig):
            return None
        payload = json.loads(_b64url_decode(body).decode("utf-8"))
        if int(payload.get("exp", 0)) < int(time.time()):
            return None
        if not payload.get("sub"):
            return None
        return payload
    except Exception:
        return None
