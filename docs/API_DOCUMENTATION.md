# API Documentation

Base URL: `http://127.0.0.1:8000` (interactive Swagger UI at `/docs`).

## Authentication & Headers
- **Bearer Auth (`Authorization: Bearer <token>`):** Issued by `/api/auth/register` and `/api/auth/login`. When `AUTH_REQUIRED=true` (or `LOCAL_SINGLE_USER=false`), all protected endpoints require a valid Bearer token. Unverified `X-User-Id` headers are ignored.
- **Internal Token (`X-Internal-Token`):** Optional shared secret verified in constant time when `INTERNAL_TOKEN` is set.
- **Rate Limiting:** `/api/chat/*`, `/api/doubt/*`, `/api/workspace/run`, `/api/library/documents/upload`, and `/api/auth/*` enforce `RATE_LIMIT_RPM` (default `60` req/min per IP/group), returning HTTP `429` with `Retry-After`.

## Endpoint Groups

| Prefix | Endpoints | Description |
| :--- | :--- | :--- |
| `/api/auth` | `POST /register`, `POST /login`, `GET /me`, `POST /logout` | Account registration, PBKDF2 verification, HMAC-SHA256 Bearer tokens |
| `/api/system` | `GET /info`, `GET /stats`, `GET/POST /settings`, `GET /notifications`, `POST /notifications/read`, `GET /activities`, `GET/POST /followed-topics` | System diagnostics, quick stats, notifications, followed topics |
| `/api/chat` | `POST /stream`, `POST /regenerate`, `POST /edit`, `POST /stop`, `POST /feedback`, `GET /feedback/{thread_id}/{message_index}` | SSE multi-agent streaming, rewind, per-(user, thread) stop flags, feedback |
| `/api/conversations` | `GET /`, `GET /search`, `GET /{id}/messages`, `POST /{id}/rename`, `DELETE /{id}`, `GET /{id}/export` | Thread listing, message/citation hydration, `.md`/`.txt` export |
| `/api/doubt` | `GET /{thread_id}/{idx}`, `DELETE /{thread_id}/{idx}`, `POST /answer`, `POST /contextual` | Non-blocking SSE (`iterate_in_threadpool`) contextual Ask Doubt & Floating Chat |
| `/api/workspace` | `GET /tools`, `POST /run`, `GET/POST /projects`, `PATCH/DELETE /projects/{id}` | 8 research tools + workspace-scoped projects CRUD |
| `/api/discovery` | `GET /categories`, `/papers`, `/news`, `/models`, `/github`, `/all`, `POST /refresh`, `/summarize`, `/analyze`, `/digest`, `GET /search` | Unified live AI research feeds and structured paper analysis |
| `/api/india` | `GET /filters`, `/ecosystem`, `/updates` | IndiaAI ecosystem registry and live updates |
| `/api/organizations` | `GET /`, `POST /refresh`, `GET /{org_id}` | AI labs & institutions intelligence with bounded background refresh |
| `/api/library` | `GET/POST /items`, `POST /items/{id}/note`, `DELETE /items/{id}`, `GET /check`, `GET /reports`, `DELETE /reports/{id}`, `GET /reports/{id}/export`, `GET/POST /notes`, `POST /notes/{id}/append`, `GET /notes/{id}/export`, `POST /notes/{id}/ai`, `DELETE /notes/{id}`, `GET /documents`, `POST /documents/upload` | Workspace-scoped library, `.md`/`.pdf`/`.docx` report & note exports, AI note summarize/Q&A, streaming 1 MiB chunk upload (`413` on oversize) |
