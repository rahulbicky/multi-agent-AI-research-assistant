"""
run.py
======
Dev launcher: starts the FastAPI backend (uvicorn) first, waits for /ready,
then runs the thin Streamlit UI. Both are shut down cleanly on exit.

Usage:
    python run.py [extra streamlit args]

Env:
    API_URL        (default http://127.0.0.1:8000/api)
    INTERNAL_TOKEN (optional shared token; must match the API)
"""

from __future__ import annotations

import atexit
import os
import subprocess
import sys
import time
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parent
APP_PATH = ROOT / "frontend" / "app.py"
API_HOST = "127.0.0.1"
API_PORT = int(os.getenv("API_PORT", "8000"))
READY_URL = f"http://{API_HOST}:{API_PORT}/api/ready"

_api_proc: subprocess.Popen | None = None


def _api_up() -> bool:
    try:
        return httpx.get(READY_URL, timeout=1.0).status_code == 200
    except Exception:
        return False


def _stop_api() -> None:
    global _api_proc
    if _api_proc and _api_proc.poll() is None:
        _api_proc.terminate()
        try:
            _api_proc.wait(timeout=10)
        except Exception:
            _api_proc.kill()
    _api_proc = None


def _start_api() -> None:
    global _api_proc
    if _api_up():
        print("[run] API already running — reusing it.")
        return
    print("[run] Starting FastAPI backend on :%d …" % API_PORT)
    _api_proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "backend.main:app", "--host", API_HOST, "--port", str(API_PORT)],
        cwd=str(ROOT),
    )
    for _ in range(180):
        if _api_up():
            print("[run] API ready.")
            return
        if _api_proc.poll() is not None:
            raise SystemExit("[run] API process exited during startup.")
        time.sleep(1)
    raise SystemExit("[run] API did not become ready in time.")


def main() -> None:
    _start_api()
    atexit.register(_stop_api)
    try:
        from streamlit.web import cli as stcli

        sys.argv = ["streamlit", "run", str(APP_PATH), *sys.argv[1:]]
        stcli.main()
    except KeyboardInterrupt:
        pass
    finally:
        _stop_api()


if __name__ == "__main__":
    main()