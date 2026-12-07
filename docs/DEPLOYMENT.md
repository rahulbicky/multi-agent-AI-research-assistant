# Deployment Guide

## 1. Local Windows Development (`run_app.ps1`)
```powershell
.\run_app.ps1              # Starts FastAPI (:8000) and React/Vite (:5173)
.\run_app.ps1 -Detached    # Background mode
.\stop_app.ps1             # Clean shutdown
```
By default, `LOCAL_SINGLE_USER=true` and `AUTH_REQUIRED=false` allow seamless single-user local usage without login friction.

## 2. Docker & Docker Compose
1. Copy `.env.example` to `.env` and set:
   - `GROQ_API_KEY=<your-key>`
   - `AUTH_SECRET=<random-32+-char-secret>`
   - `AUTH_REQUIRED=true` and `LOCAL_SINGLE_USER=false` (recommended for shared/hosted deployments)
   - `CORS_ORIGINS=https://your-domain.example`
2. Build and start:
```bash
docker compose up --build -d
```
3. Verify health:
```bash
curl http://127.0.0.1:8000/api/health
curl http://127.0.0.1:8000/api/ready
```

## 3. Continuous Integration (`.github/workflows/ci.yml`)
Every push/PR to `main` automatically runs:
- Backend & security `pytest` suites (`tests/test_phase1_stability.py`, `test_phase2_verification.py`, `test_phase3_multiagent.py`, `test_security_hardening.py`, `test_response_style.py`).
- Frontend `npm ci`, `npm run typecheck`, and `npm run build` in `web/`.
