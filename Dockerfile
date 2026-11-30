# syntax=docker/dockerfile:1
# Multi-Agent AI Research Assistant — production image
# Builds the React SPA, then serves the API + SPA from a single FastAPI process.

# ── Stage 1: build the React SPA ─────────────────────────────────────────────
FROM node:20-alpine AS webbuild
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci
COPY web/ ./
RUN npm run build

# ── Stage 2: Python runtime (serves API + built SPA) ─────────────────────────
FROM python:3.11-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    DEBIAN_FRONTEND=noninteractive

WORKDIR /app

# System dependencies (gcc for wheels, curl for the healthcheck)
RUN apt-get update && apt-get install -y --no-install-recommends gcc curl \
    && rm -rf /var/lib/apt/lists/*

# Python dependencies first (layer caching)
COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -r requirements.txt

# Application code
COPY . .

# Built SPA from the web build stage (overrides any host copy)
COPY --from=webbuild /web/dist ./web/dist

# Persistent data directory (DB, FAISS indexes, feed cache)
RUN mkdir -p /app/data

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=10s --start-period=90s --retries=3 \
    CMD curl -f http://localhost:8000/api/health || exit 1

CMD ["uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8000"]