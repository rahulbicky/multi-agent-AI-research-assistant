"""FastAPI backend for the Multi-Agent AI Research Platform.

Reuses the existing LangGraph agents, tools and SQLite storage in ``core/``,
``agents/`` and ``tools/`` and exposes them over a modern HTTP + SSE API.
"""

__version__ = "2.0.0"