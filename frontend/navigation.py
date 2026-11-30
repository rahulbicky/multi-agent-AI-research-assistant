"""
frontend/navigation.py
======================
Centralized page identifiers, navigation metadata, and composer visibility rules.
"""

from __future__ import annotations

PAGE_HOME = "home"
PAGE_CHAT = "chat"
PAGE_RESEARCH_WORKSPACE = "research_workspace"
PAGE_AI_INTELLIGENCE_HUB = "ai_intelligence_hub"
PAGE_INDIA_AI_DISCOVERY = "india_ai_discovery"
PAGE_RESEARCH_LIBRARY = "research_library"
PAGE_RESEARCH_HISTORY = "research_history"

ALL_PAGES = frozenset({
    PAGE_HOME,
    PAGE_CHAT,
    PAGE_RESEARCH_WORKSPACE,
    PAGE_AI_INTELLIGENCE_HUB,
    PAGE_INDIA_AI_DISCOVERY,
    PAGE_RESEARCH_LIBRARY,
    PAGE_RESEARCH_HISTORY,
})

# Specialized workspace pages that render their own domain-specific assistants/composers
WORKSPACE_PAGES = frozenset({
    PAGE_RESEARCH_WORKSPACE,
    PAGE_AI_INTELLIGENCE_HUB,
    PAGE_INDIA_AI_DISCOVERY,
    PAGE_RESEARCH_LIBRARY,
    PAGE_RESEARCH_HISTORY,
})

# Pages where the universal floating AI chat composer is visible
UNIVERSAL_COMPOSER_PAGES = frozenset({
    PAGE_HOME,
    PAGE_CHAT,
})

# Map any legacy session-state page IDs to canonical identifiers
LEGACY_PAGE_ALIASES = {
    "workspace": PAGE_RESEARCH_WORKSPACE,
    "intelligence": PAGE_AI_INTELLIGENCE_HUB,
    "india_ai": PAGE_INDIA_AI_DISCOVERY,
    "library": PAGE_RESEARCH_LIBRARY,
    "history": PAGE_RESEARCH_HISTORY,
}

# Primary sidebar navigation items (canonical page ID, display label)
SIDEBAR_NAV_ITEMS = [
    (PAGE_HOME, "🏠  Home"),
    (PAGE_RESEARCH_WORKSPACE, "🔬  Research Workspace"),
    (PAGE_AI_INTELLIGENCE_HUB, "🌐  AI Intelligence Hub"),
    (PAGE_INDIA_AI_DISCOVERY, "🇮🇳  India AI Discovery"),
    (PAGE_RESEARCH_LIBRARY, "📚  Research Library"),
    (PAGE_RESEARCH_HISTORY, "🕘  Research History"),
]


def normalize_page_id(page_id: str | None) -> str:
    """Normalize a page identifier (including legacy aliases) to a canonical page ID."""
    if not page_id:
        return PAGE_HOME
    mapped = LEGACY_PAGE_ALIASES.get(page_id, page_id)
    return mapped if mapped in ALL_PAGES else PAGE_HOME


def should_show_universal_composer(active_page: str | None) -> bool:
    """Return True for Home and Main Chat; False for specialized workspace pages."""
    return normalize_page_id(active_page) in UNIVERSAL_COMPOSER_PAGES


def is_wide_layout_page(active_page: str | None) -> bool:
    """Return True for Home and specialized workspace pages that use the wide layout."""
    page = normalize_page_id(active_page)
    return page == PAGE_HOME or page in WORKSPACE_PAGES
