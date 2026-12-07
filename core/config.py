"""
core/config.py
==============
Central configuration for the Multi-Agent AI Research Chatbot.

All environment variables are read here. Import `settings` anywhere
in the application instead of calling os.getenv() directly.
"""

from __future__ import annotations

import logging
import os
from dataclasses import dataclass, field
from typing import Optional

from dotenv import load_dotenv

load_dotenv()

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------

LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO").upper()
logging.basicConfig(
    level=getattr(logging, LOG_LEVEL, logging.INFO),
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Settings dataclass
# ---------------------------------------------------------------------------

@dataclass
class Settings:
    # ── LLM ─────────────────────────────────────────────────────────────────
    groq_api_key: str = field(
        default_factory=lambda: os.getenv("GROQ_API_KEY", "")
    )
    groq_model: str = field(
        default_factory=lambda: os.getenv("GROQ_MODEL", "openai/gpt-oss-20b")
    )
    groq_temperature: float = field(
        default_factory=lambda: float(os.getenv("GROQ_TEMPERATURE", "0"))
    )

    # ── Embeddings (local, no API key required) ──────────────────────────────
    embedding_model: str = field(
        default_factory=lambda: os.getenv(
            "EMBEDDING_MODEL", "sentence-transformers/all-MiniLM-L6-v2"
        )
    )

    # ── Database ─────────────────────────────────────────────────────────────
    db_path: str = field(
        default_factory=lambda: os.getenv("DB_PATH", "chatbot.db")
    )

    # ── Persistent Vector Store ──────────────────────────────────────────────
    vector_store_dir: str = field(
        default_factory=lambda: os.getenv("VECTOR_STORE_DIR", "data/vector_stores")
    )

    # ── Alpha Vantage (optional) ─────────────────────────────────────────────
    alphavantage_api_key: Optional[str] = field(
        default_factory=lambda: os.getenv("ALPHAVANTAGE_API_KEY") or None
    )

    # ── MCP (optional) ───────────────────────────────────────────────────────
    mcp_server_url: Optional[str] = field(
        default_factory=lambda: os.getenv(
            "MCP_SERVER_URL", "http://127.0.0.1:8000/mcp"
        )
    )
    mcp_enabled: bool = field(
        default_factory=lambda: os.getenv("MCP_ENABLED", "true").lower() == "true"
    )

    # ── LangSmith tracing (optional) ─────────────────────────────────────────
    langsmith_api_key: Optional[str] = field(
        default_factory=lambda: os.getenv("LANGSMITH_API_KEY") or None
    )
    langsmith_project: str = field(
        default_factory=lambda: os.getenv(
            "LANGSMITH_PROJECT", "Multi-Agent-AI-Chatbot"
        )
    )
    langsmith_tracing: bool = field(
        default_factory=lambda: os.getenv("LANGSMITH_TRACING", "false").lower()
        == "true"
    )

    # ── HuggingFace (optional) ───────────────────────────────────────────────
    hf_token: Optional[str] = field(
        default_factory=lambda: os.getenv("HF_TOKEN") or None
    )

    # ── Discovery Feeds & Caching ────────────────────────────────────────────
    semantic_scholar_api_key: Optional[str] = field(
        default_factory=lambda: os.getenv("SEMANTIC_SCHOLAR_API_KEY") or None
    )
    feed_cache_dir: str = field(
        default_factory=lambda: os.getenv("FEED_CACHE_DIR", "data/feeds_cache")
    )
    research_feed_refresh_hours: float = field(
        default_factory=lambda: float(os.getenv("RESEARCH_FEED_REFRESH_HOURS", "6"))
    )
    global_news_refresh_hours: float = field(
        default_factory=lambda: float(os.getenv("GLOBAL_NEWS_REFRESH_HOURS", "2"))
    )
    india_ai_refresh_hours: float = field(
        default_factory=lambda: float(os.getenv("INDIA_AI_REFRESH_HOURS", "4"))
    )

    # ── App & HTTPS deployment settings ──────────────────────────────────────
    app_domain: str = field(
        default_factory=lambda: os.getenv("APP_DOMAIN", "localhost")
    )
    cors_origins: str = field(
        default_factory=lambda: os.getenv(
            "CORS_ORIGINS",
            "http://localhost:5173,http://127.0.0.1:5173,http://localhost:8000,http://127.0.0.1:8000",
        )
    )
    log_level: str = field(
        default_factory=lambda: os.getenv("LOG_LEVEL", "INFO").upper()
    )
    max_pdf_size_mb: int = field(
        default_factory=lambda: int(os.getenv("MAX_PDF_SIZE_MB", "50"))
    )

    # ── Backend/Frontend split (FastAPI + thin Streamlit) ────────────────────
    api_url: str = field(
        default_factory=lambda: os.getenv("API_URL", "http://127.0.0.1:8000/api")
    )
    internal_token: Optional[str] = field(
        default_factory=lambda: os.getenv("INTERNAL_TOKEN") or None
    )
    groq_router_model: Optional[str] = field(
        default_factory=lambda: os.getenv("GROQ_ROUTER_MODEL") or None
    )
    groq_fallback_models: str = field(
        default_factory=lambda: os.getenv(
            "GROQ_FALLBACK_MODELS",
            "openai/gpt-oss-120b,qwen/qwen3.8-27b",
        )
    )
    max_agent_steps: int = field(
        default_factory=lambda: int(os.getenv("MAX_AGENT_STEPS", "12"))
    )

    # ── Web search ───────────────────────────────────────────────────────────
    search_region: str = field(
        default_factory=lambda: os.getenv("SEARCH_REGION", "in-en")
    )
    search_timeout: float = field(
        default_factory=lambda: float(os.getenv("SEARCH_TIMEOUT", "7"))
    )
    search_backends: str = field(
        default_factory=lambda: os.getenv("SEARCH_BACKENDS", "auto,yahoo")
    )
    timezone: str = field(
        default_factory=lambda: os.getenv("TIMEZONE", "Asia/Kolkata")
    )
    tavily_api_key: Optional[str] = field(
        default_factory=lambda: os.getenv("TAVILY_API_KEY") or None
    )
    local_single_user: bool = field(
        default_factory=lambda: os.getenv("LOCAL_SINGLE_USER", "true").lower() == "true"
    )
    auth_required: bool = field(
        default_factory=lambda: os.getenv("AUTH_REQUIRED", "false").lower() == "true"
    )
    auth_secret: str = field(
        default_factory=lambda: os.getenv("AUTH_SECRET", "")
    )
    rate_limit_rpm: int = field(
        default_factory=lambda: int(os.getenv("RATE_LIMIT_RPM", "60"))
    )

    def validate(self) -> None:
        """Raise ValueError for missing required settings."""
        if not self.groq_api_key:
            raise ValueError(
                "GROQ_API_KEY is not set. Add it to your .env file."
            )
        logger.info("Configuration validated successfully.")
        logger.info("Groq model: %s", self.groq_model)
        logger.info("Database: %s", self.db_path)
        logger.info("Vector store directory: %s", self.vector_store_dir)
        logger.info("MCP enabled: %s, URL: %s", self.mcp_enabled, self.mcp_server_url)
        logger.info(
            "Alpha Vantage stock tool: %s",
            "enabled" if self.alphavantage_api_key else "disabled (no key)",
        )
        logger.info(
            "LangSmith tracing: %s",
            "enabled" if self.langsmith_tracing else "disabled",
        )


# ---------------------------------------------------------------------------
# Singleton — import this everywhere
# ---------------------------------------------------------------------------

settings = Settings()
