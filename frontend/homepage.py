"""
frontend/homepage.py
====================
Clean Reference-Aligned Homepage for the Multi-Agent AI Research Assistant.

Structure:
1. Hero Section (Title, Tagline, Description, Central Research Search Bar,
   Suggested Search Topics & AI Illustration)
2. Five Main Feature Cards (Research Workspace, AI Intelligence Hub,
   India AI Discovery, Research Library, Research History — each opening its dedicated page)
3. Today's AI Highlights (Compact highlight per stream with 'View All' buttons)
4. Quick Stats (Actual database & feed counts — never fabricated)
"""

from __future__ import annotations

import html
from typing import Callable, List

import streamlit as st

from core.discovery import (
    get_india_ai_ecosystem,
    load_all_discovery_feeds,
)
from core.research_store import (
    get_quick_stats,
    list_all_uploaded_documents,
    search_discovery_items,
)
from frontend.navigation import (
    PAGE_AI_INTELLIGENCE_HUB,
    PAGE_CHAT,
    PAGE_HOME,
    PAGE_INDIA_AI_DISCOVERY,
    PAGE_RESEARCH_HISTORY,
    PAGE_RESEARCH_LIBRARY,
    PAGE_RESEARCH_WORKSPACE,
    normalize_page_id,
)

SUGGESTED_SEARCH_TOPICS = [
    "Agentic AI",
    "RAG & GraphRAG",
    "IndiaAI Mission",
    "Multimodal Reasoning",
    "AI Safety",
]

FEATURE_CARDS = [
    {
        "page": PAGE_RESEARCH_WORKSPACE,
        "key": "open_hub_workspace",
        "icon": "🔬",
        "title": "Research Workspace",
        "desc": "Run specialized multi-agent research workflows, document synthesis, methodology audits, and report generation.",
        "tags": ["Deep Research", "Paper Analysis", "Comparison", "Gap Finder", "Reports"],
        "cta": "Open Workspace →",
    },
    {
        "page": PAGE_AI_INTELLIGENCE_HUB,
        "key": "open_hub_intelligence",
        "icon": "🌐",
        "title": "AI Intelligence Hub",
        "desc": "Explore auto-updated AI papers across 8 fields, top global AI news, trending models, and open-source GitHub AI.",
        "tags": ["AI Papers", "Global News", "New Models", "GitHub AI", "Daily Digest"],
        "cta": "Open Intelligence Hub →",
    },
    {
        "page": PAGE_INDIA_AI_DISCOVERY,
        "key": "open_hub_india_ai",
        "icon": "🇮🇳",
        "title": "India AI Discovery",
        "desc": "Track India's AI policies, IndiaAI Mission, schemes, research centres, startups, and verified official updates.",
        "tags": ["IndiaAI Mission", "Policies", "Schemes", "Startups", "Official PIB"],
        "cta": "Open India AI Hub →",
    },
    {
        "page": PAGE_RESEARCH_LIBRARY,
        "key": "open_hub_library",
        "icon": "📚",
        "title": "Research Library",
        "desc": "Access your saved research papers, uploaded RAG documents, generated reports, personal notes, and bookmarks.",
        "tags": ["Saved Papers", "Documents", "Reports", "Notes", "Bookmarks"],
        "cta": "Open Research Library →",
    },
    {
        "page": PAGE_RESEARCH_HISTORY,
        "key": "open_hub_history",
        "icon": "🕘",
        "title": "Research History",
        "desc": "Revisit prior multi-agent research sessions, paper analyses, research comparisons, and full activity logs.",
        "tags": ["Sessions", "Analyses", "Comparisons", "Reports", "Activity Log"],
        "cta": "Open Research History →",
    },
]

_HERO_SVG = """
<svg viewBox="0 0 300 220" width="100%" height="185" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="AI Research Intelligence Illustration">
  <defs>
    <linearGradient id="agGrad1" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#4F46E5"/>
      <stop offset="55%" stop-color="#7C3AED"/>
      <stop offset="100%" stop-color="#A855F7"/>
    </linearGradient>
    <linearGradient id="agGradSoft" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#6366F1" stop-opacity="0.18"/>
      <stop offset="100%" stop-color="#A855F7" stop-opacity="0.10"/>
    </linearGradient>
  </defs>
  <circle cx="150" cy="110" r="88" fill="url(#agGradSoft)" stroke="#8B5CF6" stroke-opacity="0.25" stroke-width="1.5"/>
  <circle cx="150" cy="110" r="56" fill="none" stroke="#8B5CF6" stroke-opacity="0.32" stroke-dasharray="5 5" stroke-width="1.5"/>
  <line x1="150" y1="110" x2="72" y2="54" stroke="#7C3AED" stroke-opacity="0.45" stroke-width="2"/>
  <line x1="150" y1="110" x2="232" y2="58" stroke="#7C3AED" stroke-opacity="0.45" stroke-width="2"/>
  <line x1="150" y1="110" x2="68" y2="162" stroke="#7C3AED" stroke-opacity="0.45" stroke-width="2"/>
  <line x1="150" y1="110" x2="230" y2="164" stroke="#7C3AED" stroke-opacity="0.45" stroke-width="2"/>
  <rect x="118" y="80" width="64" height="60" rx="16" fill="url(#agGrad1)"/>
  <circle cx="139" cy="105" r="5" fill="#FFFFFF"/>
  <circle cx="161" cy="105" r="5" fill="#FFFFFF"/>
  <path d="M137 121 Q150 130 163 121" fill="none" stroke="#FFFFFF" stroke-width="3" stroke-linecap="round"/>
  <rect x="44" y="34" width="54" height="36" rx="10" fill="#FFFFFF" stroke="#C4B5FD" stroke-width="1.5"/>
  <text x="71" y="57" font-size="13" text-anchor="middle" fill="#4F46E5" font-family="Inter, sans-serif" font-weight="700">Papers</text>
  <rect x="206" y="36" width="54" height="36" rx="10" fill="#FFFFFF" stroke="#C4B5FD" stroke-width="1.5"/>
  <text x="233" y="59" font-size="13" text-anchor="middle" fill="#6D28D9" font-family="Inter, sans-serif" font-weight="700">RAG</text>
  <rect x="38" y="146" width="58" height="36" rx="10" fill="#FFFFFF" stroke="#C4B5FD" stroke-width="1.5"/>
  <text x="67" y="169" font-size="13" text-anchor="middle" fill="#7C3AED" font-family="Inter, sans-serif" font-weight="700">IndiaAI</text>
  <rect x="202" y="146" width="60" height="36" rx="10" fill="#FFFFFF" stroke="#C4B5FD" stroke-width="1.5"/>
  <text x="232" y="169" font-size="13" text-anchor="middle" fill="#9333EA" font-family="Inter, sans-serif" font-weight="700">Agents</text>
</svg>
"""


def _safe_url(raw_url: str) -> str:
    url = (raw_url or "").strip()
    if url.startswith("https://") or url.startswith("http://"):
        return html.escape(url, quote=True)
    return "#"


def _flatten_html(fragment: str) -> str:
    """Strip leading indentation so CommonMark never parses nested HTML as code blocks."""
    return "\n".join(line.strip() for line in fragment.splitlines() if line.strip())


def _section_header(title: str, subtitle: str = "") -> None:
    sub_html = f'<span class="discovery-section-sub">{html.escape(subtitle)}</span>' if subtitle else ""
    st.markdown(
        _flatten_html(
            f"""
            <div class="discovery-section-head">
                <span class="discovery-accent-bar"></span>
                <h2 class="discovery-section-title">{html.escape(title)}</h2>
                {sub_html}
            </div>
            """
        ),
        unsafe_allow_html=True,
    )


def _navigate_to(page_id: str, subtab: str | None = None) -> None:
    canonical = normalize_page_id(page_id)
    st.session_state["_active_page"] = canonical
    st.session_state["_show_home"] = (canonical == PAGE_HOME)
    if subtab:
        st.session_state["_hub_subtab"] = subtab
    st.session_state["_active_doubt"] = None
    st.rerun()


def _trigger_prompt(prompt_text: str) -> None:
    st.session_state["_active_page"] = PAGE_CHAT
    st.session_state["_show_home"] = False
    st.session_state["_trigger_card_prompt"] = prompt_text
    st.rerun()


def _render_feature_card(card: dict) -> None:
    tags_html = "".join(f'<span class="feature-tag-pill">{html.escape(t)}</span>' for t in card["tags"])
    st.markdown(
        _flatten_html(
            f"""
            <div class="feature-hub-card">
                <div>
                    <div class="feature-hub-icon">{card["icon"]}</div>
                    <h3 class="feature-hub-title">{html.escape(card["title"])}</h3>
                    <p class="feature-hub-desc">{html.escape(card["desc"])}</p>
                </div>
                <div class="feature-tag-row">{tags_html}</div>
            </div>
            """
        ),
        unsafe_allow_html=True,
    )
    if st.button(card["cta"], key=card["key"], use_container_width=True):
        _navigate_to(card["page"])


def render_homepage(
    current_docs: List[dict],
    recent_threads: List[dict],
    on_switch_thread: Callable[[str], None],
) -> None:
    """Render the streamlined Homepage aligned with the reference layout."""
    # Non-blocking feed load from SQLite/cache (triggers background update if due)
    feeds = load_all_discovery_feeds(blocking=False)
    papers_list = feeds["research_papers"].get("items", [])
    news_list = feeds["global_ai_news"].get("items", [])
    india_updates = feeds["india_ai_updates"].get("items", [])
    india_ecosystem = get_india_ai_ecosystem()
    stats = get_quick_stats(current_docs=current_docs, india_registry_count=len(india_ecosystem))

    # ── 1. HERO SECTION ───────────────────────────────────────────────────
    with st.container(key="hero-platform-card"):
        h_col_left, h_col_right = st.columns([0.66, 0.34], gap="medium")
        with h_col_left:
            st.markdown(
                _flatten_html(
                    """
                    <div class="hero-pill-badge">✨ Autonomous Multi-Agent Research Discovery Platform</div>
                    <h1 class="hero-title">AI Research Assistant</h1>
                    <div class="hero-tagline">Discover. Analyze. Compare. Innovate.</div>
                    <p class="hero-subtitle">
                        A multi-agent AI platform for research, document intelligence, coding assistance,
                        and staying updated with global and Indian AI developments.
                    </p>
                    """
                ),
                unsafe_allow_html=True,
            )
        with h_col_right:
            st.markdown(f'<div class="hero-illustration-box">{_flatten_html(_HERO_SVG)}</div>', unsafe_allow_html=True)

        # Central Research Search Bar + Search Button
        s_col_in, s_col_btn = st.columns([0.82, 0.18], gap="small")
        with s_col_in:
            hero_query = st.text_input(
                "Search across papers, AI news, IndiaAI initiatives, and uploaded documents",
                value=st.session_state.get("_hero_search_query", ""),
                placeholder="Search research papers, AI news, India AI schemes, or your documents...",
                label_visibility="collapsed",
                key="hero_search_input",
            )
        with s_col_btn:
            search_clicked = st.button("🔍 Search", key="hero_search_btn", use_container_width=True)

        if search_clicked:
            st.session_state["_hero_search_query"] = hero_query.strip()
        elif hero_query != st.session_state.get("_hero_search_query", "") and not hero_query.strip():
            st.session_state["_hero_search_query"] = ""

        # Suggested Search Topics
        topic_cols = st.columns(len(SUGGESTED_SEARCH_TOPICS), gap="small")
        for idx, topic in enumerate(SUGGESTED_SEARCH_TOPICS):
            with topic_cols[idx]:
                if st.button(f"✨ {topic}", key=f"topic_chip_{idx}", use_container_width=True):
                    st.session_state["_hero_search_query"] = topic
                    st.rerun()

    # Render live Global Search Results only when user searches
    active_search = (st.session_state.get("_hero_search_query") or "").strip()
    if active_search:
        _render_hero_search_results(active_search, current_docs, india_ecosystem)

    # ── 2. FIVE MAIN FEATURE CARDS ────────────────────────────────────────
    _section_header(
        "Platform Workspaces",
        "Select a dedicated workspace — keep research, intelligence, and archives cleanly organized",
    )
    row1 = st.columns(3, gap="medium")
    for col, card in zip(row1, FEATURE_CARDS[:3]):
        with col:
            _render_feature_card(card)

    row2 = st.columns([0.5, 1.0, 1.0, 0.5], gap="medium")
    with row2[1]:
        _render_feature_card(FEATURE_CARDS[3])
    with row2[2]:
        _render_feature_card(FEATURE_CARDS[4])

    # ── 3. TODAY'S AI HIGHLIGHTS ──────────────────────────────────────────
    _section_header(
        "Today's AI Highlights",
        "Snapshot of recent papers, global AI breakthroughs & Indian AI announcements",
    )
    hl_cols = st.columns(3, gap="medium")

    # Highlight 1: Research Paper
    with hl_cols[0]:
        top_paper = papers_list[0] if papers_list else None
        if top_paper:
            st.markdown(
                _flatten_html(
                    f"""
                    <div class="highlight-mini-card">
                        <div>
                            <div class="discovery-card-top">
                                <span class="cat-chip">📄 Research Paper</span>
                                <span class="pub-chip">{html.escape(top_paper.get("source", "arXiv"))}</span>
                            </div>
                            <h3 class="discovery-card-title" style="margin-top:8px;">{html.escape(top_paper["title"])}</h3>
                            <p class="discovery-card-summary" style="margin-top:4px;">{html.escape((top_paper.get("summary") or "")[:130])}…</p>
                        </div>
                        <div class="discovery-card-footer">
                            <span class="discovery-card-meta">📅 {html.escape(top_paper.get("published_date") or "Recent")}</span>
                            <a class="source-link-btn" href="{_safe_url(top_paper["url"])}" target="_blank" rel="noopener noreferrer">Read ↗</a>
                        </div>
                    </div>
                    """
                ),
                unsafe_allow_html=True,
            )
        else:
            st.markdown(
                '<div class="highlight-mini-card"><div><span class="cat-chip">📄 Research Paper</span><p class="discovery-card-summary" style="margin-top:10px;">Background collector syncing papers from arXiv &amp; OpenAlex. Open AI Intelligence Hub to inspect or refresh.</p></div></div>',
                unsafe_allow_html=True,
            )
        if st.button("View All Papers →", key="view_all_papers_btn", use_container_width=True):
            _navigate_to(PAGE_AI_INTELLIGENCE_HUB, subtab="papers")

    # Highlight 2: Global AI News
    with hl_cols[1]:
        top_news = news_list[0] if news_list else None
        if top_news:
            st.markdown(
                _flatten_html(
                    f"""
                    <div class="highlight-mini-card">
                        <div>
                            <div class="discovery-card-top">
                                <span class="cat-chip">🌍 Global AI News</span>
                                <span class="pub-chip">{html.escape(top_news.get("publisher", "AI News"))}</span>
                            </div>
                            <h3 class="discovery-card-title" style="margin-top:8px;">{html.escape(top_news["headline"])}</h3>
                            <p class="discovery-card-summary" style="margin-top:4px;">{html.escape((top_news.get("summary") or "")[:130])}…</p>
                        </div>
                        <div class="discovery-card-footer">
                            <span class="discovery-card-meta">📅 {html.escape(top_news.get("published_date") or "Recent")}</span>
                            <a class="source-link-btn" href="{_safe_url(top_news["url"])}" target="_blank" rel="noopener noreferrer">Source ↗</a>
                        </div>
                    </div>
                    """
                ),
                unsafe_allow_html=True,
            )
        else:
            st.markdown(
                '<div class="highlight-mini-card"><div><span class="cat-chip">🌍 Global AI News</span><p class="discovery-card-summary" style="margin-top:10px;">Global AI stories are syncing in the background. Open AI Intelligence Hub to view or refresh.</p></div></div>',
                unsafe_allow_html=True,
            )
        if st.button("View All News →", key="view_all_news_btn", use_container_width=True):
            _navigate_to(PAGE_AI_INTELLIGENCE_HUB, subtab="news")

    # Highlight 3: India AI Announcement
    with hl_cols[2]:
        top_india = india_updates[0] if india_updates else india_ecosystem[0]
        title_txt = top_india.get("headline") or top_india.get("title") or "IndiaAI Mission"
        pub_txt = top_india.get("publisher") or top_india.get("source") or "IndiaAI / PIB"
        date_or_cat = top_india.get("published_date") or top_india.get("category") or "Official"
        st.markdown(
            _flatten_html(
                f"""
                <div class="highlight-mini-card">
                    <div>
                        <div class="discovery-card-top">
                            <span class="cat-chip">🇮🇳 India AI Update</span>
                            <span class="pub-chip">{html.escape(top_india.get("status", "Official"))}</span>
                        </div>
                        <h3 class="discovery-card-title" style="margin-top:8px;">{html.escape(title_txt)}</h3>
                        <p class="discovery-card-summary" style="margin-top:4px;">{html.escape((top_india.get("summary") or "")[:130])}…</p>
                    </div>
                    <div class="discovery-card-footer">
                        <span class="discovery-card-meta">🏛️ {html.escape(pub_txt)} · {html.escape(date_or_cat)}</span>
                        <a class="source-link-btn" href="{_safe_url(top_india["url"])}" target="_blank" rel="noopener noreferrer">Link ↗</a>
                    </div>
                </div>
                """
            ),
            unsafe_allow_html=True,
        )
        if st.button("View All India AI →", key="view_all_india_btn", use_container_width=True):
            _navigate_to(PAGE_INDIA_AI_DISCOVERY)

    # ── 4. QUICK STATS (Real Database & Feed Counts) ──────────────────────
    _section_header(
        "Quick Stats",
        "Live metrics read directly from SQLite storage, active feeds, and indexed FAISS stores",
    )
    st.markdown(
        _flatten_html(
            f"""
            <div class="quick-stats-grid">
                <div class="quick-stat-card">
                    <div class="quick-stat-val">{stats["saved_papers"]}</div>
                    <div class="quick-stat-lbl">Saved Research Papers</div>
                </div>
                <div class="quick-stat-card">
                    <div class="quick-stat-val">{stats["available_news"]}</div>
                    <div class="quick-stat-lbl">Available AI News</div>
                </div>
                <div class="quick-stat-card">
                    <div class="quick-stat-val">{stats["india_updates"]}</div>
                    <div class="quick-stat-lbl">India AI Updates</div>
                </div>
                <div class="quick-stat-card">
                    <div class="quick-stat-val">{stats["research_reports"]}</div>
                    <div class="quick-stat-lbl">Research Reports</div>
                </div>
                <div class="quick-stat-card">
                    <div class="quick-stat-val">{stats["uploaded_documents"]}</div>
                    <div class="quick-stat-lbl">Uploaded Documents</div>
                </div>
            </div>
            """
        ),
        unsafe_allow_html=True,
    )


def _render_hero_search_results(query: str, current_docs: List[dict], india_ecosystem: List[dict]) -> None:
    """Display matching results across persisted feeds, IndiaAI registry & indexed documents."""
    q_low = query.lower()
    feed_hits = search_discovery_items(query, limit=8)
    india_hits = [
        item for item in india_ecosystem
        if q_low in f"{item['title']} {item['summary']} {item['category']} {item['source']}".lower()
    ]
    all_docs = list_all_uploaded_documents()
    seen_doc_names: set[str] = set()
    doc_hits: List[dict] = []
    for d in list(current_docs) + all_docs:
        fname = str(d.get("filename") or "").strip()
        if fname and q_low in fname.lower() and fname not in seen_doc_names:
            seen_doc_names.add(fname)
            doc_hits.append(d)

    c_top1, c_top2, c_top3 = st.columns([0.54, 0.30, 0.16])
    with c_top1:
        st.caption(
            f"Search results for **{query}**: {len(feed_hits)} feed match(es), {len(india_hits)} India AI match(es), {len(doc_hits)} document match(es)."
        )
    with c_top2:
        if st.button(f"🤖 Ask AI Agents about '{query[:22]}'", key="hero_ask_agents_btn", use_container_width=True):
            _trigger_prompt(
                f"Research and give me a structured, verified overview on: {query}. Cover latest papers, real developments, and key takeaways."
            )
    with c_top3:
        if st.button("✕ Clear", key="hero_clear_search_btn", use_container_width=True):
            st.session_state["_hero_search_query"] = ""
            st.rerun()

    cards_html = []
    for item in feed_hits[:6]:
        ftype = item.get("feed_type", "feed").replace("_", " ").title()
        cards_html.append(
            f"""
            <div class="discovery-card">
                <div>
                    <div class="discovery-card-top">
                        <span class="cat-chip">{html.escape(ftype)}</span>
                        <span class="pub-chip">{html.escape(item.get("source", ""))} · {html.escape(item.get("published_date") or "Recent")}</span>
                    </div>
                    <h3 class="discovery-card-title" style="margin-top:6px;">{html.escape(item.get("title", ""))}</h3>
                    <p class="discovery-card-summary" style="margin-top:4px;">{html.escape((item.get("summary") or "")[:160])}</p>
                </div>
                <div class="discovery-card-footer">
                    <span class="discovery-card-meta">{html.escape(item.get("category") or "")}</span>
                    <a class="source-link-btn" href="{_safe_url(item.get("url", ""))}" target="_blank" rel="noopener noreferrer">Open Source ↗</a>
                </div>
            </div>
            """
        )
    for item in india_hits[:4]:
        cards_html.append(
            f"""
            <div class="discovery-card">
                <div>
                    <div class="discovery-card-top">
                        <span class="cat-chip">India AI · {html.escape(item["category"])}</span>
                        <span class="pub-chip">{html.escape(item["status"])}</span>
                    </div>
                    <h3 class="discovery-card-title" style="margin-top:6px;">{html.escape(item["title"])}</h3>
                    <p class="discovery-card-summary" style="margin-top:4px;">{html.escape(item["summary"][:160])}</p>
                </div>
                <div class="discovery-card-footer">
                    <span class="discovery-card-meta">🏛️ {html.escape(item["source"])}</span>
                    <a class="source-link-btn" href="{_safe_url(item["url"])}" target="_blank" rel="noopener noreferrer">Official Source ↗</a>
                </div>
            </div>
            """
        )
    for doc in doc_hits[:2]:
        cards_html.append(
            f"""
            <div class="discovery-card">
                <div>
                    <div class="discovery-card-top">
                        <span class="cat-chip">📎 Indexed Document</span>
                        <span class="pub-chip">{html.escape(str(doc.get("chunks", 0)))} chunks</span>
                    </div>
                    <h3 class="discovery-card-title" style="margin-top:6px;">{html.escape(str(doc.get("filename", "")))}</h3>
                    <p class="discovery-card-summary" style="margin-top:4px;">Indexed in local FAISS vector store and ready for RAG queries.</p>
                </div>
            </div>
            """
        )

    if cards_html:
        grid = f'<div class="discovery-grid">{"".join(_flatten_html(c) for c in cards_html)}</div>'
        st.markdown(grid, unsafe_allow_html=True)
