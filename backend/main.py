"""FastAPI application entry point.

Run with either::

    python -m backend.main            # from the project root
    uvicorn backend.main:app --reload # from the project root

The React SPA (in ``web/``) is served from ``web/dist`` when it has been built;
during development the Vite dev server proxies ``/api`` to this app.
"""

from __future__ import annotations

from collections import defaultdict, deque
from contextlib import asynccontextmanager
import hmac
import logging
import sys
import threading
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from fastapi import FastAPI, Request  # noqa: E402
from fastapi.middleware.cors import CORSMiddleware  # noqa: E402
from fastapi.middleware.gzip import GZipMiddleware  # noqa: E402
from fastapi.responses import FileResponse, JSONResponse  # noqa: E402
from fastapi.staticfiles import StaticFiles  # noqa: E402

from backend.routers import (  # noqa: E402
    auth,
    chat,
    conversations,
    discovery,
    doubt,
    india,
    library,
    organizations,
    system,
    workspace,
)
from core.config import settings  # noqa: E402
from tools.collector import ensure_background_scheduler_started  # noqa: E402

logger = logging.getLogger("api")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    ensure_background_scheduler_started()
    yield


app = FastAPI(
    title="Multi-Agent AI Research Assistant",
    version="2.0.0",
    description="Claude-inspired Multi-Agent AI Research Platform — LangGraph + FastAPI.",
    lifespan=lifespan,
)

_raw_origins = [o.strip() for o in settings.cors_origins.split(",") if o.strip()]
_allow_origins = _raw_origins or ["http://localhost:5173", "http://127.0.0.1:5173"]

app.add_middleware(
    CORSMiddleware,
    allow_origins=_allow_origins,
    allow_credentials=_allow_origins != ["*"],
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-Internal-Token"],
)

app.add_middleware(GZipMiddleware, minimum_size=1024)

_RATE_LOCK = threading.Lock()
_RATE_BUCKETS: dict[str, deque[float]] = defaultdict(deque)
_RATE_LIMITED_PREFIXES = (
    "/api/chat/",
    "/api/doubt/",
    "/api/workspace/run",
    "/api/library/documents/upload",
    "/api/auth/",
)


@app.middleware("http")
async def _rate_limit_middleware(request: Request, call_next):
    """Sliding-window per-client rate limiter for expensive LLM/upload/auth routes."""
    rpm = getattr(settings, "rate_limit_rpm", 60)
    path = request.url.path
    if rpm > 0 and any(path.startswith(p) for p in _RATE_LIMITED_PREFIXES):
        client_ip = (request.client.host if request.client else None) or "unknown"
        bucket_key = f"{client_ip}:{path.split('/')[2] if len(path.split('/')) > 2 else 'api'}"
        now = time.monotonic()
        cutoff = now - 60.0
        with _RATE_LOCK:
            q = _RATE_BUCKETS[bucket_key]
            while q and q[0] < cutoff:
                q.popleft()
            if len(q) >= rpm:
                retry_after = max(1, int(60 - (now - q[0])))
                return JSONResponse(
                    {"detail": "Rate limit exceeded. Please wait before retrying."},
                    status_code=429,
                    headers={"Retry-After": str(retry_after)},
                )
            q.append(now)
    return await call_next(request)


@app.middleware("http")
async def _timing_middleware(request: Request, call_next):
    """Add X-Process-Time and log slow requests (>1s)."""
    start = time.perf_counter()
    response = await call_next(request)
    elapsed = time.perf_counter() - start
    response.headers["X-Process-Time"] = f"{elapsed:.4f}"
    if elapsed > 1.0:
        logger.warning("slow request %s %s %.2fs", request.method, request.url.path, elapsed)
    return response


@app.middleware("http")
async def _auth_middleware(request: Request, call_next):
    """Optional shared-token gate. Only enforced when INTERNAL_TOKEN is set."""
    token = settings.internal_token
    path = request.url.path
    if token and path.startswith("/api") and path not in ("/api/health", "/api/ready"):
        provided = request.headers.get("X-Internal-Token") or ""
        if not hmac.compare_digest(provided, token):
            return JSONResponse({"detail": "unauthorized"}, status_code=401)
    return await call_next(request)

for router in (
    auth.router,
    system.router,
    chat.router,
    conversations.router,
    doubt.router,
    workspace.router,
    discovery.router,
    india.router,
    library.router,
    organizations.router,
):
    app.include_router(router)


@app.get("/api/health", tags=["system"])
def health() -> dict[str, str]:
    return {"status": "ok", "service": "multi-agent-ai-research-platform"}


@app.get("/api/ready", tags=["system"])
def ready() -> dict[str, str]:
    """Readiness probe: DB reachable + graph importable."""
    import sqlite3

    try:
        conn = sqlite3.connect(settings.db_path, timeout=2)
        conn.execute("SELECT 1")
        conn.close()
    except Exception as exc:  # noqa: BLE001
        return JSONResponse({"status": "not_ready", "detail": str(exc)}, status_code=503)
    return {"status": "ready"}


# ── Static SPA serving (production build) ────────────────────────────────────
WEB_DIST = PROJECT_ROOT / "web" / "dist"


if WEB_DIST.exists():
    _assets_dir = WEB_DIST / "assets"
    if _assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=str(_assets_dir)), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    def spa_fallback(full_path: str):
        if full_path.startswith("api/"):
            return JSONResponse({"detail": "Not Found"}, status_code=404)
        dist_root = WEB_DIST.resolve()
        candidate = (WEB_DIST / full_path).resolve()
        if full_path and candidate.is_relative_to(dist_root) and candidate.is_file():
            return FileResponse(str(candidate))
        return FileResponse(str(WEB_DIST / "index.html"))