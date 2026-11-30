"""
frontend/pages.py
=================
Dedicated feature hub pages for the Multi-Agent AI Research Assistant:
1. Research Workspace (8 specialized research workflows + agent mode launchers)
2. AI Intelligence Hub (Research Papers across 8 fields, Global AI News,
   New AI Models, Trending GitHub AI, Industry & Breakthroughs, Daily AI Digest)
3. India AI Discovery (Government AI policies, schemes, IndiaAI Mission,
   research, achievements, skills, roadmap, startups & live PIB/IndiaAI updates)
4. Research Library (Saved Papers, Uploaded Documents, Research Reports,
   Research Notes, Bookmarks)
5. Research History (Previous Research Sessions, Paper Analysis History,
   Research Comparisons, Generated Reports, Recent Activities)
"""

from __future__ import annotations

import html
import re
from typing import Callable, List, Optional

import streamlit as st
from langchain_core.messages import AIMessage, HumanMessage

from core.config import settings
from core.discovery import (
    INDIA_DISCOVERY_FILTERS,
    RESEARCH_CATEGORIES,
    format_last_updated,
    generate_daily_ai_digest,
    get_global_ai_news,
    get_india_ai_ecosystem,
    get_india_ai_updates,
    get_new_ai_models,
    get_research_papers,
    get_trending_github_ai,
    summarize_paper_with_groq,
)
from core.export import export_to_markdown, export_to_txt
from core.graph import chatbot
from core.memory import load_all_threads_detailed, make_config, save_thread_title, touch_thread
from core.research_store import (
    delete_research_note,
    delete_research_report,
    get_followed_topics,
    is_in_library,
    list_all_uploaded_documents,
    list_library_items,
    list_notifications,
    list_recent_activities,
    list_research_notes,
    list_research_reports,
    log_activity,
    mark_notifications_read,
    remove_from_library,
    save_research_note,
    save_research_report,
    save_to_library,
    set_followed_topics,
    update_library_note,
)
from frontend.navigation import PAGE_CHAT, PAGE_HOME
from tools.tools import ingest_document


# ---------------------------------------------------------------------------
# Shared UI & Formatting Helpers
# ---------------------------------------------------------------------------

def _safe_url(raw_url: str) -> str:
    url = (raw_url or "").strip()
    if url.startswith("https://") or url.startswith("http://"):
        return html.escape(url, quote=True)
    return "#"


def _flatten_html(fragment: str) -> str:
    return "\n".join(line.strip() for line in fragment.splitlines() if line.strip())


def _status_css_class(status: str) -> str:
    mapping = {
        "Operational": "status-operational",
        "Launched": "status-launched",
        "Approved": "status-approved",
        "Announced": "status-announced",
        "Proposed": "status-proposed",
    }
    return mapping.get(status, "status-update")


def _render_page_header(title: str, subtitle: str) -> None:
    if st.button("←", key="back_to_home_btn", help="Back to Home", type="secondary"):
        st.session_state["_active_page"] = PAGE_HOME
        st.session_state["_show_home"] = True
        st.session_state["_active_doubt"] = None
        st.session_state["_scroll_home_top"] = True
        st.rerun()

    st.markdown(
        _flatten_html(
            f"""
            <div class="page-header-banner">
                <h1 class="page-header-title">{html.escape(title)}</h1>
                <p class="page-header-sub">{html.escape(subtitle)}</p>
            </div>
            """
        ),
        unsafe_allow_html=True,
    )


def _launch_chat_prompt(prompt_text: str) -> None:
    st.session_state["_active_page"] = PAGE_CHAT
    st.session_state["_show_home"] = False
    st.session_state["_active_doubt"] = None
    st.session_state["_trigger_card_prompt"] = prompt_text
    st.rerun()


def _run_workspace_agent_prompt(prompt: str, user_id: str, thread_id: str) -> str:
    """Execute a structured workflow through the existing compiled LangGraph chatbot."""
    cfg = make_config(user_id, thread_id)
    result = chatbot.invoke(
        {
            "messages": [HumanMessage(content=prompt)],
            "user_id": user_id,
            "thread_id": thread_id,
            "next_agent": None,
            "agent_name": None,
            "documents": None,
        },
        config=cfg,
    )
    msgs = result.get("messages", [])
    for msg in reversed(msgs):
        if isinstance(msg, AIMessage) and msg.content:
            return str(msg.content).strip()
    return "No response returned by agent."


# ---------------------------------------------------------------------------
# 1. Research Workspace Page (8 Tools + Core Agents + Docs)
# ---------------------------------------------------------------------------

WORKSPACE_TOOLS = [
    {
        "id": "Deep Research",
        "icon": "🔭",
        "desc": "Conduct multi-angle live web & literature research synthesized into cited key takeaways.",
        "placeholder": "e.g., Current architectures for Agentic RAG with hierarchical verification in 2025-2026",
        "prompt_tpl": "Perform deep research on: {topic}. Include core mechanisms, latest advances, trade-offs, and key citations.",
    },
    {
        "id": "Paper Analysis",
        "icon": "🔬",
        "desc": "Deconstruct problem statement, core method, datasets, strengths, and limitations of a paper.",
        "placeholder": "Paste paper title, arXiv URL, or abstract summary to analyze...",
        "prompt_tpl": "Provide a rigorous structured Paper Analysis covering Problem, Methodology, Experiments/Datasets, Strengths, Limitations, and Takeaways for: {topic}",
    },
    {
        "id": "Paper Comparison",
        "icon": "⚖️",
        "desc": "Compare two papers, models, or frameworks side-by-side with a decision matrix table.",
        "placeholder": "Enter primary paper / model / method...",
        "prompt_tpl": "Create a detailed side-by-side Research Comparison table and architectural critique between ({topic}) and ({secondary}). Cover architecture, latency/cost, retrieval accuracy, scalability, and best-fit use cases.",
    },
    {
        "id": "Research Gap Finder",
        "icon": "🧩",
        "desc": "Identify open bottlenecks, under-explored failure modes, and high-impact thesis opportunities.",
        "placeholder": "e.g., Evaluation reliability of multi-agent tool-calling workflows",
        "prompt_tpl": "Identify 5 concrete, concrete Research Gaps and unsolved limitations in: {topic}. Explain why each gap matters and how to empirically test closing it.",
    },
    {
        "id": "Literature Review",
        "icon": "📖",
        "desc": "Synthesize thematic evolution, taxonomy, and milestone works on a domain (plus uploaded PDFs if loaded).",
        "placeholder": "e.g., Retrieval-Augmented Generation from Naive RAG to GraphRAG",
        "prompt_tpl": "Write an organized academic Literature Review on: {topic}. Group approaches into a clear taxonomy, trace evolution over time, and contrast evaluation benchmarks.",
    },
    {
        "id": "Research Idea Generator",
        "icon": "💡",
        "desc": "Generate testable research hypotheses, novel architectures, ablations, and baselines.",
        "placeholder": "e.g., Low-latency multimodal verification agents on edge GPUs",
        "prompt_tpl": "Propose 3 testable, novel Research Ideas in: {topic}. For each idea define: Research Question, Proposed Mechanism, Baselines, Datasets, and Expected Ablation Outcomes.",
    },
    {
        "id": "Methodology Analyzer",
        "icon": "🧪",
        "desc": "Audit experimental methodology, confounding variables, benchmark validity, and reproducibility.",
        "placeholder": "Paste proposed methodology, uploaded paper title, or experimental setup...",
        "prompt_tpl": "Critically analyze the Research Methodology for: {topic}. Evaluate experimental controls, metric validity, statistical rigor, potential biases, and reproducibility checklist.",
    },
    {
        "id": "Research Report Generator",
        "icon": "📑",
        "desc": "Compile an executive technical research report ready to save to Library and export as .MD / .TXT.",
        "placeholder": "e.g., Sovereign AI Compute & Small Language Model Economics in India",
        "prompt_tpl": "Produce a publication-grade technical Research Report on: {topic}. Structure with Executive Summary, Background, Technical Findings, Comparative Insights, Recommendations, and Open Questions.",
    },
]


def render_research_workspace_page(
    user_id: str,
    thread_id: str,
    current_docs: List[dict],
) -> None:
    _render_page_header(
        "🔬 Research Workspace",
        "All 8 specialized AI research tools powered by LangGraph agents, Groq LLM, Web Search & local FAISS RAG.",
    )

    tab_tools, tab_agents, tab_docs = st.tabs([
        "🧰 8 Research Tools",
        "🤖 Direct Agent Modes",
        "📎 Session Document Context",
    ])

    with tab_tools:
        tool_names = [f"{t['icon']} {t['id']}" for t in WORKSPACE_TOOLS]
        selected_label = st.radio(
            "Choose a Research Workflow",
            options=tool_names,
            horizontal=True,
            key="ws_selected_tool",
        )
        tool_spec = next(t for t in WORKSPACE_TOOLS if f"{t['icon']} {t['id']}" == selected_label)

        st.markdown(
            _flatten_html(
                f"""
                <div class="discovery-card" style="height:auto; margin:8px 0 12px;">
                    <div class="discovery-card-top">
                        <span class="cat-chip">{tool_spec["icon"]} {html.escape(tool_spec["id"])}</span>
                        <span class="pub-chip">LangGraph + Groq + Auto-Saved to Library</span>
                    </div>
                    <p class="discovery-card-summary">{html.escape(tool_spec["desc"])}</p>
                </div>
                """
            ),
            unsafe_allow_html=True,
        )

        # Offer quick pick from cached or saved papers for Paper Analysis / Comparison
        papers_pool = get_research_papers(force_refresh=False, blocking=False).get("items", [])
        saved_pool = list_library_items(item_type="paper")
        all_paper_titles = list(dict.fromkeys(
            [p.get("title", "") for p in papers_pool + saved_pool if p.get("title")]
        ))

        prefill_topic = ""
        if tool_spec["id"] in {"Paper Analysis", "Methodology Analyzer", "Paper Comparison"} and all_paper_titles:
            chosen_pick = st.selectbox(
                "Optional: Pre-fill from discovered or saved papers",
                options=["(Custom topic / manual input)"] + all_paper_titles,
                key=f"ws_pick_{tool_spec['id']}",
            )
            if chosen_pick != "(Custom topic / manual input)":
                prefill_topic = chosen_pick

        topic_input = st.text_area(
            "Research Topic / Paper / Context",
            value=prefill_topic,
            placeholder=tool_spec["placeholder"],
            height=90,
            key=f"ws_input_{tool_spec['id']}",
        )

        secondary_input = ""
        if tool_spec["id"] == "Paper Comparison":
            secondary_input = st.text_input(
                "Second Paper / Method / Baseline to Compare Against",
                placeholder="e.g., GraphRAG vs Naive Vector RAG",
                key="ws_compare_secondary",
            )

        use_doc_ctx = False
        if current_docs:
            doc_names = ", ".join(d.get("filename", "doc") for d in current_docs)
            use_doc_ctx = st.checkbox(
                f"Include uploaded session documents context ({doc_names})",
                value=True,
                key="ws_use_docs",
            )

        c_run1, c_run2 = st.columns([0.5, 0.5])
        with c_run1:
            run_inline = st.button(
                f"🚀 Run {tool_spec['id']} & Save Report",
                type="primary",
                use_container_width=True,
                key="ws_run_inline_btn",
            )
        with c_run2:
            run_chat = st.button(
                "💬 Run in Streaming Chat View",
                use_container_width=True,
                key="ws_run_chat_btn",
            )

        if run_inline or run_chat:
            cleaned = topic_input.strip()
            if not cleaned:
                st.warning("Please enter a research topic, paper title, or context above.")
            else:
                if tool_spec["id"] == "Paper Comparison":
                    comp_b = secondary_input.strip() or "standard baseline approaches"
                    final_prompt = tool_spec["prompt_tpl"].format(topic=cleaned, secondary=comp_b)
                else:
                    final_prompt = tool_spec["prompt_tpl"].format(topic=cleaned)
                if use_doc_ctx and current_docs:
                    doc_list = ", ".join(d.get("filename", "") for d in current_docs)
                    final_prompt += f"\n\nNote: Use the uploaded document(s) via rag_tool when relevant ({doc_list})."

                if run_chat:
                    log_activity(
                        activity_type=tool_spec["id"].lower().replace(" ", "_"),
                        title=cleaned[:120],
                        detail=f"Launched {tool_spec['id']} in Multi-Agent Chat",
                        target_page="Chat",
                    )
                    _launch_chat_prompt(final_prompt)
                else:
                    with st.spinner(f"Running {tool_spec['id']} via Multi-Agent LangGraph pipeline..."):
                        output = _run_workspace_agent_prompt(final_prompt, user_id, f"ws_{thread_id}")
                        title = f"{tool_spec['id']}: {cleaned[:75]}"
                        rep_id = save_research_report(
                            title=title,
                            report_type=tool_spec["id"],
                            content=output,
                            prompt=final_prompt,
                        )
                        st.session_state["_ws_last_output"] = {
                            "report_id": rep_id,
                            "title": title,
                            "report_type": tool_spec["id"],
                            "content": output,
                        }

        last_out = st.session_state.get("_ws_last_output")
        if last_out:
            st.success(f"Saved as **{last_out['title']}** in Research Library & History.")
            st.markdown("---")
            st.markdown(last_out["content"])
            dl_col1, dl_col2, _ = st.columns([0.22, 0.22, 0.56])
            with dl_col1:
                st.download_button(
                    "📥 Export .MD",
                    data=f"# {last_out['title']}\n\n{last_out['content']}",
                    file_name=f"{re.sub(r'[^a-zA-Z0-9_-]', '_', last_out['title'])[:50]}.md",
                    mime="text/markdown",
                    key="ws_dl_md",
                )
            with dl_col2:
                st.download_button(
                    "📝 Export .TXT",
                    data=f"{last_out['title']}\n{'=' * 60}\n\n{last_out['content']}",
                    file_name=f"{re.sub(r'[^a-zA-Z0-9_-]', '_', last_out['title'])[:50]}.txt",
                    mime="text/plain",
                    key="ws_dl_txt",
                )

    with tab_agents:
        st.caption("Jump straight into interactive streaming chat routed to the specialized LangGraph agents:")
        ac1, ac2 = st.columns(2, gap="medium")
        with ac1:
            if st.button("🔍  **Web Research Agent**\n\nReal-time DuckDuckGo web search, news & citations", key="ws_agent_research", use_container_width=True):
                _launch_chat_prompt("Search the web for the latest breakthroughs in Agentic AI and summarize key benchmarks.")
            if st.button("💻  **Coding Agent**\n\nPython architecture, debugging, tests & algorithmic optimization", key="ws_agent_coding", use_container_width=True):
                _launch_chat_prompt("Write a clean Python implementation of an async worker pool with retry backoff and unit tests.")
        with ac2:
            if st.button("📄  **Document RAG Agent**\n\nQuestion-answering over uploaded PDF, DOCX, TXT & MD files", key="ws_agent_rag", use_container_width=True):
                if current_docs:
                    _launch_chat_prompt("Summarize key findings, methods, and limitations from my uploaded documents.")
                else:
                    _launch_chat_prompt("Explain how FAISS chunk retrieval works for uploaded PDF and DOCX documents.")
            if st.button("💬  **General Reasoning Agent**\n\nConceptual intuition, explanations & structured brainstorming", key="ws_agent_general", use_container_width=True):
                _launch_chat_prompt("Explain how multi-agent supervisor routing improves reliability over single-prompt workflows.")

    with tab_docs:
        st.markdown("Upload **PDF, DOCX, TXT, or MD** files to attach them directly to your active RAG vector store.")
        if current_docs:
            for d in current_docs:
                st.markdown(f"- 📎 **{d.get('filename')}** — `{d.get('chunks', 0)}` chunks ready")
        else:
            st.info("No documents attached to the active thread yet. Use the Sidebar **Upload Document** section or Research Library -> Uploaded Documents.")


# ---------------------------------------------------------------------------
# 2. AI Intelligence Hub Page
# ---------------------------------------------------------------------------

def _render_paper_card(paper: dict, idx: int, section_prefix: str) -> None:
    title = paper.get("title", "Untitled Paper")
    url = paper.get("url", "")
    item_key = paper.get("item_key") or ""
    p_date = paper.get("published_date") or "Recent"
    authors = paper.get("authors") or "Unknown"
    category = paper.get("category") or "Large Language Models"
    source = paper.get("source") or "arXiv"
    summary = paper.get("summary") or ""
    saved = is_in_library(title=title, url=url, item_type="paper", item_key=item_key)

    st.markdown(
        _flatten_html(
            f"""
            <div class="discovery-card" style="height:auto; margin-bottom:6px;">
                <div>
                    <div class="discovery-card-top">
                        <span class="cat-chip">{html.escape(category)}</span>
                        <span class="pub-chip">{html.escape(source)} · {html.escape(p_date)}</span>
                    </div>
                    <h3 class="discovery-card-title" style="margin-top:8px;">{html.escape(title)}</h3>
                    <div class="discovery-card-meta" style="margin-top:3px;">✍️ {html.escape(authors)}</div>
                    <p class="discovery-card-summary" style="margin-top:6px;">{html.escape(summary)}</p>
                </div>
                <div class="discovery-card-footer">
                    <span class="discovery-card-meta">📅 {html.escape(p_date)}</span>
                    <a class="source-link-btn" href="{_safe_url(url)}" target="_blank" rel="noopener noreferrer">Read Original Paper ↗</a>
                </div>
            </div>
            """
        ),
        unsafe_allow_html=True,
    )

    b1, b2, b3 = st.columns([0.34, 0.34, 0.32])
    with b1:
        save_label = "✅ Saved in Library" if saved else "🔖 Save Paper"
        if st.button(save_label, key=f"{section_prefix}_save_{idx}", use_container_width=True, disabled=saved):
            save_to_library(paper, item_type="paper")
            st.toast(f"Saved '{title[:40]}' to Research Library.")
            st.rerun()
    with b2:
        if st.button("✨ AI Summary", key=f"{section_prefix}_sum_{idx}", use_container_width=True):
            with st.spinner("Generating concise Groq summary..."):
                groq_sum = summarize_paper_with_groq(paper)
                st.session_state[f"_open_summary_{section_prefix}_{idx}"] = groq_sum
    with b3:
        if st.button("💬 Discuss in Chat", key=f"{section_prefix}_chat_{idx}", use_container_width=True):
            _launch_chat_prompt(
                f"Explain the paper '{title}' ({url}). Abstract summary: {summary}"
            )

    cached_sum = paper.get("groq_summary") or st.session_state.get(f"_open_summary_{section_prefix}_{idx}")
    if cached_sum and st.session_state.get(f"_open_summary_{section_prefix}_{idx}"):
        with st.expander(f"🤖 Simple AI Summary — {title[:60]}", expanded=True):
            st.markdown(cached_sum)


def render_ai_intelligence_hub_page() -> None:
    _render_page_header(
        "🌐 AI Intelligence Hub",
        "Auto-updated AI Research Papers, Global AI News, New AI Models, Trending GitHub AI & Daily AI Digest.",
    )

    hub_views = [
        ("papers", "📄 Latest AI Research Papers"),
        ("news", "📰 Global AI News"),
        ("models_repos", "🧠 New AI Models & GitHub AI"),
        ("industry", "🚀 Industry & Breakthroughs"),
        ("digest", "🗞️ Daily AI Digest"),
    ]
    subtab_id = st.session_state.pop("_hub_subtab", None)
    if subtab_id:
        for sid, sname in hub_views:
            if sid == subtab_id:
                st.session_state["intel_hub_nav"] = sname
                break

    active_tab_label = st.radio(
        "AI Intelligence Section",
        options=[x[1] for x in hub_views],
        horizontal=True,
        label_visibility="collapsed",
        key="intel_hub_nav",
    )

    force_papers = st.session_state.pop("_force_refresh_papers", False)
    force_news = st.session_state.pop("_force_refresh_news", False)
    force_models = st.session_state.pop("_force_refresh_models", False)
    force_github = st.session_state.pop("_force_refresh_github", False)

    papers_feed = get_research_papers(force_refresh=force_papers, blocking=force_papers)
    news_feed = get_global_ai_news(force_refresh=force_news, blocking=force_news)
    models_feed = get_new_ai_models(force_refresh=force_models, blocking=force_models)
    github_feed = get_trending_github_ai(force_refresh=force_github, blocking=force_github)

    papers_list = papers_feed.get("items", [])
    news_list = news_feed.get("items", [])

    # ── TAB 1: Latest AI Research Papers ──────────────────────────────────
    if active_tab_label == "📄 Latest AI Research Papers":
        m1, m2 = st.columns([0.76, 0.24])
        with m1:
            p_updated = format_last_updated(papers_feed.get("last_updated_iso", ""))
            p_srcs = ", ".join(papers_feed.get("sources_used") or []) or "arXiv / OpenAlex / Semantic Scholar"
            st.caption(
                f"🕒 Updated: **{p_updated}** · Sources: **{p_srcs}** · Schedule: Every {settings.research_feed_refresh_hours:g}h"
                + (" · ⏳ Background sync running..." if papers_feed.get("refreshing") else "")
            )
        with m2:
            if st.button("🔄 Refresh Papers", key="refresh_papers_hub_btn", use_container_width=True):
                st.session_state["_force_refresh_papers"] = True
                st.rerun()

        # Personalized Research Feed / Follow Topics
        followed = get_followed_topics()
        all_topics = [c for c in RESEARCH_CATEGORIES if c != "All"]
        with st.expander("⭐ Personalize Feed — Follow Research Topics", expanded=False):
            picked_topics = st.multiselect(
                "Select AI research areas to follow",
                options=all_topics,
                default=[t for t in followed if t in all_topics],
                key="hub_followed_topics_sel",
            )
            if st.button("Save Followed Topics", key="save_followed_topics_btn"):
                set_followed_topics(picked_topics)
                st.success("Preferences saved!")
                st.rerun()

        f_col1, f_col2 = st.columns([0.76, 0.24])
        with f_col1:
            selected_cat = st.pills(
                "Filter categories",
                options=RESEARCH_CATEGORIES,
                default="All",
                label_visibility="collapsed",
                key="hub_papers_cat",
            ) or "All"
        with f_col2:
            only_followed = st.checkbox(
                f"Followed only ({len(followed)})",
                value=False,
                disabled=not bool(followed),
                key="hub_only_followed",
            )

        visible_papers = [
            p for p in papers_list
            if (selected_cat == "All" or p.get("category") == selected_cat)
            and (not only_followed or p.get("category") in followed)
        ]

        if not visible_papers:
            st.info("No cached papers match this filter yet. Select **All** or click **Refresh Papers**.")
        else:
            p_cols = st.columns(2, gap="medium")
            for idx, paper in enumerate(visible_papers):
                with p_cols[idx % 2]:
                    _render_paper_card(paper, idx, "hub_paper")

    # ── TAB 2: Global AI News ─────────────────────────────────────────────
    elif active_tab_label == "📰 Global AI News":
        m1, m2 = st.columns([0.76, 0.24])
        with m1:
            n_updated = format_last_updated(news_feed.get("last_updated_iso", ""))
            st.caption(
                f"🕒 Updated: **{n_updated}** · Top {len(news_list)} stories · Schedule: Every {settings.global_news_refresh_hours:g}h"
                + (" · ⏳ Background sync running..." if news_feed.get("refreshing") else "")
            )
        with m2:
            if st.button("🔄 Refresh News", key="refresh_news_hub_btn", use_container_width=True):
                st.session_state["_force_refresh_news"] = True
                st.rerun()

        if not news_list:
            st.info("No cached Global AI news available yet. Click **Refresh News** to fetch live coverage.")
        else:
            n_cols = st.columns(2, gap="medium")
            for idx, story in enumerate(news_list):
                with n_cols[idx % 2]:
                    headline = story.get("headline") or story.get("title") or ""
                    s_url = story.get("url", "")
                    s_date = story.get("published_date") or "Recent"
                    pub = story.get("publisher") or "News"
                    topic = story.get("category") or "AI Industry"
                    bookmarked = is_in_library(title=headline, url=s_url, item_type="news", item_key=story.get("item_key", ""))
                    st.markdown(
                        _flatten_html(
                            f"""
                            <div class="discovery-card" style="height:auto; margin-bottom:6px;">
                                <div>
                                    <div class="discovery-card-top">
                                        <span class="cat-chip">{html.escape(topic)}</span>
                                        <span class="pub-chip">📰 {html.escape(pub)} · {html.escape(s_date)}</span>
                                    </div>
                                    <h3 class="discovery-card-title" style="margin-top:8px;">{html.escape(headline)}</h3>
                                    <p class="discovery-card-summary" style="margin-top:6px;">{html.escape(story.get("summary", ""))}</p>
                                </div>
                                <div class="discovery-card-footer">
                                    <span class="discovery-card-meta">📅 {html.escape(s_date)}</span>
                                    <a class="source-link-btn" href="{_safe_url(s_url)}" target="_blank" rel="noopener noreferrer">Original Source ↗</a>
                                </div>
                            </div>
                            """
                        ),
                        unsafe_allow_html=True,
                    )
                    b1, b2 = st.columns(2)
                    with b1:
                        lbl = "✅ Bookmarked" if bookmarked else "🔖 Bookmark"
                        if st.button(lbl, key=f"hub_news_bm_{idx}", use_container_width=True, disabled=bookmarked):
                            save_to_library(story, item_type="news")
                            st.toast("Bookmarked to Research Library.")
                            st.rerun()
                    with b2:
                        if st.button("💬 Analyze Story", key=f"hub_news_chat_{idx}", use_container_width=True):
                            _launch_chat_prompt(f"Summarize the implications of this AI news story: '{headline}' ({s_url}). Details: {story.get('summary', '')}")

    # ── TAB 3: New AI Models & Trending GitHub AI ─────────────────────────
    elif active_tab_label == "🧠 New AI Models & GitHub AI":
        c_m1, c_m2 = st.columns(2, gap="medium")
        with c_m1:
            st.subheader("🧠 Trending AI Models (Hugging Face)")
            if st.button("🔄 Refresh Models", key="refresh_models_hub_btn"):
                st.session_state["_force_refresh_models"] = True
                st.rerun()
            models = models_feed.get("items", [])
            if not models:
                st.info("Hugging Face models feed syncing or unavailable. Click **Refresh Models**.")
            for idx, m in enumerate(models[:8]):
                saved = is_in_library(title=m["title"], url=m["url"], item_type="model", item_key=m.get("item_key", ""))
                st.markdown(
                    _flatten_html(
                        f"""
                        <div class="discovery-card" style="height:auto; margin-bottom:6px;">
                            <div>
                                <div class="discovery-card-top">
                                    <span class="cat-chip">{html.escape(m.get("category") or "model")}</span>
                                    <span class="pub-chip">🤗 {html.escape(m.get("publisher", ""))}</span>
                                </div>
                                <h3 class="discovery-card-title" style="margin-top:6px;">{html.escape(m["title"])}</h3>
                                <p class="discovery-card-summary" style="margin-top:4px;">{html.escape(m.get("summary", ""))}</p>
                            </div>
                            <div class="discovery-card-footer">
                                <span class="discovery-card-meta">Updated: {html.escape(m.get("published_date") or "")}</span>
                                <a class="source-link-btn" href="{_safe_url(m["url"])}" target="_blank" rel="noopener noreferrer">Model Card ↗</a>
                            </div>
                        </div>
                        """
                    ),
                    unsafe_allow_html=True,
                )
                if st.button("✅ Bookmarked" if saved else "🔖 Bookmark Model", key=f"bm_model_{idx}", disabled=saved):
                    save_to_library(m, item_type="model")
                    st.rerun()

        with c_m2:
            st.subheader("🛠️ Trending GitHub AI Projects")
            if st.button("🔄 Refresh GitHub AI", key="refresh_github_hub_btn"):
                st.session_state["_force_refresh_github"] = True
                st.rerun()
            repos = github_feed.get("items", [])
            if not repos:
                st.info("GitHub AI repositories feed syncing or rate-limited. Click **Refresh GitHub AI**.")
            for idx, repo in enumerate(repos[:8]):
                saved = is_in_library(title=repo["title"], url=repo["url"], item_type="repo", item_key=repo.get("item_key", ""))
                st.markdown(
                    _flatten_html(
                        f"""
                        <div class="discovery-card" style="height:auto; margin-bottom:6px;">
                            <div>
                                <div class="discovery-card-top">
                                    <span class="cat-chip">{html.escape(repo.get("category") or "Open Source")}</span>
                                    <span class="pub-chip">{html.escape(repo.get("publisher") or "GitHub")}</span>
                                </div>
                                <h3 class="discovery-card-title" style="margin-top:6px;">{html.escape(repo["title"])}</h3>
                                <p class="discovery-card-summary" style="margin-top:4px;">{html.escape(repo.get("summary", ""))}</p>
                            </div>
                            <div class="discovery-card-footer">
                                <span class="discovery-card-meta">Active: {html.escape(repo.get("published_date") or "")}</span>
                                <a class="source-link-btn" href="{_safe_url(repo["url"])}" target="_blank" rel="noopener noreferrer">GitHub Repo ↗</a>
                            </div>
                        </div>
                        """
                    ),
                    unsafe_allow_html=True,
                )
                if st.button("✅ Bookmarked" if saved else "🔖 Bookmark Repo", key=f"bm_repo_{idx}", disabled=saved):
                    save_to_library(repo, item_type="repo")
                    st.rerun()

    # ── TAB 4: Industry Developments & Breakthroughs ──────────────────────
    elif active_tab_label == "🚀 Industry & Breakthroughs":
        topic_pick = st.pills(
            "Filter intelligence track",
            options=["All", "New AI Models", "Research Breakthroughs", "AI Tools & Tech", "Open-Source AI", "AI Industry"],
            default="All",
            label_visibility="collapsed",
            key="hub_industry_filter",
        ) or "All"
        combined = []
        for n in news_list:
            if topic_pick == "All" or n.get("category") == topic_pick:
                combined.append({**n, "stream": "Global News"})
        for p in papers_list:
            if topic_pick in {"All", "Research Breakthroughs"}:
                combined.append({**p, "headline": p["title"], "publisher": p.get("source", "arXiv"), "category": "Research Breakthroughs", "stream": "Paper"})

        if not combined:
            st.info("No cached items match this stream filter right now.")
        else:
            cards_html = []
            for item in combined[:12]:
                cards_html.append(
                    f"""
                    <div class="discovery-card">
                        <div>
                            <div class="discovery-card-top">
                                <span class="cat-chip">{html.escape(item.get("category", "AI"))}</span>
                                <span class="pub-chip">{html.escape(item.get("publisher", ""))} · {html.escape(item.get("published_date") or "Recent")}</span>
                            </div>
                            <h3 class="discovery-card-title" style="margin-top:8px;">{html.escape(item.get("headline", ""))}</h3>
                            <p class="discovery-card-summary" style="margin-top:6px;">{html.escape(item.get("summary", ""))}</p>
                        </div>
                        <div class="discovery-card-footer">
                            <span class="discovery-card-meta">{html.escape(item.get("stream", ""))}</span>
                            <a class="source-link-btn" href="{_safe_url(item.get("url", ""))}" target="_blank" rel="noopener noreferrer">View Source ↗</a>
                        </div>
                    </div>
                    """
                )
            st.markdown(f'<div class="discovery-grid">{"".join(_flatten_html(c) for c in cards_html)}</div>', unsafe_allow_html=True)

    # ── TAB 5: Daily AI Digest ────────────────────────────────────────────
    elif active_tab_label == "🗞️ Daily AI Digest":
        india_items = get_india_ai_updates(force_refresh=False, blocking=False).get("items", [])
        st.markdown("Synthesize a verified **Daily AI Digest** strictly grounded in your cached research papers, global news, and official India AI updates.")
        if st.button("✨ Generate Today's AI Digest", type="primary", key="gen_daily_digest_btn"):
            with st.spinner("Synthesizing Daily AI Digest with Groq..."):
                digest = generate_daily_ai_digest(papers_list, news_list, india_items)
                st.session_state["_daily_digest_cache"] = digest
                save_research_report(
                    title=f"Daily AI Digest ({format_last_updated(news_feed.get('last_updated_iso', ''))[:11]})",
                    report_type="Daily AI Digest",
                    content=digest,
                )
        digest_md = st.session_state.get("_daily_digest_cache")
        if digest_md:
            st.markdown(digest_md)


# ---------------------------------------------------------------------------
# 3. India AI Discovery Page
# ---------------------------------------------------------------------------

def render_india_ai_discovery_page() -> None:
    _render_page_header(
        "🇮🇳 India AI Discovery",
        "IndiaAI Mission, Government AI Policies, Schemes, Research Initiatives, Education, Startups & Official PIB/MeitY Releases.",
    )

    ecosystem = get_india_ai_ecosystem()
    f_col1, f_col2 = st.columns([0.74, 0.26])
    with f_col1:
        selected_cat = st.pills(
            "Filter India AI domains",
            options=INDIA_DISCOVERY_FILTERS,
            default="All",
            label_visibility="collapsed",
            key="india_page_cat",
        ) or "All"
    with f_col2:
        selected_status = st.selectbox(
            "Lifecycle Status",
            options=["All Statuses", "Operational", "Launched", "Approved", "Announced", "Proposed"],
            key="india_page_status",
        )

    filtered = [
        item for item in ecosystem
        if (selected_cat == "All" or item["category"] == selected_cat)
        and (selected_status == "All Statuses" or item["status"] == selected_status)
    ]

    if not filtered:
        st.info("No initiatives match this combination of domain and status.")
    else:
        cols = st.columns(2, gap="medium")
        for idx, item in enumerate(filtered):
            with cols[idx % 2]:
                status_cls = _status_css_class(item["status"])
                saved = is_in_library(title=item["title"], url=item["url"], item_type="india")
                st.markdown(
                    _flatten_html(
                        f"""
                        <div class="discovery-card" style="height:auto; margin-bottom:6px;">
                            <div>
                                <div class="discovery-card-top">
                                    <span class="cat-chip">{html.escape(item["category"])}</span>
                                    <span class="status-pill {status_cls}">{html.escape(item["status"])}</span>
                                </div>
                                <h3 class="discovery-card-title" style="margin-top:8px;">{html.escape(item["title"])}</h3>
                                <p class="discovery-card-summary" style="margin-top:6px;">{html.escape(item["summary"])}</p>
                            </div>
                            <div class="discovery-card-footer">
                                <span class="discovery-card-meta">🏛️ {html.escape(item["source"])}</span>
                                <a class="source-link-btn" href="{_safe_url(item["url"])}" target="_blank" rel="noopener noreferrer">Official Source ↗</a>
                            </div>
                        </div>
                        """
                    ),
                    unsafe_allow_html=True,
                )
                b1, b2 = st.columns(2)
                with b1:
                    if st.button("✅ Saved" if saved else "🔖 Bookmark", key=f"india_bm_{idx}", use_container_width=True, disabled=saved):
                        save_to_library(item, item_type="india")
                        st.rerun()
                with b2:
                    if st.button("💬 Ask AI Agent", key=f"india_ask_{idx}", use_container_width=True):
                        _launch_chat_prompt(
                            f"Give me an accurate briefing on {item['title']} ({item['source']}), its current status ({item['status']}), and recent developments."
                        )

    st.markdown("---")
    u1, u2 = st.columns([0.76, 0.24])
    with u1:
        force_india = st.session_state.pop("_force_refresh_india", False)
        india_feed = get_india_ai_updates(force_refresh=force_india, blocking=force_india)
        st.subheader("📢 Live Official India AI Announcements (PIB / IndiaAI / MeitY)")
        st.caption(
            f"🕒 Last updated: **{format_last_updated(india_feed.get('last_updated_iso', ''))}** · Schedule: Every {settings.india_ai_refresh_hours:g}h"
        )
    with u2:
        if st.button("🔄 Refresh India AI", key="refresh_india_page_btn", use_container_width=True):
            st.session_state["_force_refresh_india"] = True
            st.rerun()

    live_updates = india_feed.get("items", [])
    if not live_updates:
        st.info("No cached live announcements available yet. Click **Refresh India AI**.")
    else:
        upd_cols = st.columns(2, gap="medium")
        for idx, upd in enumerate(live_updates):
            with upd_cols[idx % 2]:
                u_status = upd.get("status", "Official Update")
                u_cls = _status_css_class(u_status)
                st.markdown(
                    _flatten_html(
                        f"""
                        <div class="discovery-card" style="height:auto; margin-bottom:6px;">
                            <div>
                                <div class="discovery-card-top">
                                    <span class="pub-chip">🇮🇳 {html.escape(upd.get("publisher", "IndiaAI / PIB"))}</span>
                                    <span class="status-pill {u_cls}">{html.escape(u_status)}</span>
                                </div>
                                <h3 class="discovery-card-title" style="margin-top:8px;">{html.escape(upd.get("headline", ""))}</h3>
                                <p class="discovery-card-summary" style="margin-top:6px;">{html.escape(upd.get("summary", ""))}</p>
                            </div>
                            <div class="discovery-card-footer">
                                <span class="discovery-card-meta">📅 {html.escape(upd.get("published_date") or "Recent")}</span>
                                <a class="source-link-btn" href="{_safe_url(upd.get("url", ""))}" target="_blank" rel="noopener noreferrer">Official Link ↗</a>
                            </div>
                        </div>
                        """
                    ),
                    unsafe_allow_html=True,
                )


# ---------------------------------------------------------------------------
# 4. Research Library Page
# ---------------------------------------------------------------------------

def render_research_library_page(
    user_id: str,
    thread_id: str,
    current_docs: List[dict],
) -> None:
    _render_page_header(
        "📚 Research Library",
        "Your persistent vault of Saved Papers, Uploaded RAG Documents, Generated Reports, Research Notes, and Bookmarks.",
    )

    tab_papers, tab_docs, tab_reports, tab_notes, tab_bm = st.tabs([
        "📄 Saved Research Papers",
        "📎 Uploaded Documents",
        "📑 Research Reports",
        "📝 Research Notes",
        "🔖 Bookmarks",
    ])

    with tab_papers:
        q = st.text_input("Filter saved papers", placeholder="Search saved papers...", key="lib_papers_q")
        papers = list_library_items(item_type="paper", search_query=q)
        if not papers:
            st.info("No saved papers yet. Visit **AI Intelligence Hub** and click **🔖 Save Paper** on any paper.")
        for idx, p in enumerate(papers):
            st.markdown(
                _flatten_html(
                    f"""
                    <div class="discovery-card" style="height:auto; margin-bottom:6px;">
                        <div>
                            <div class="discovery-card-top">
                                <span class="cat-chip">{html.escape(p.get("category") or "AI Research")}</span>
                                <span class="pub-chip">{html.escape(p.get("source") or "")} · {html.escape(p.get("published_date") or "")}</span>
                            </div>
                            <h3 class="discovery-card-title" style="margin-top:8px;">{html.escape(p["title"])}</h3>
                            <div class="discovery-card-meta">✍️ {html.escape(p.get("authors") or "")}</div>
                            <p class="discovery-card-summary" style="margin-top:6px;">{html.escape(p.get("summary") or "")}</p>
                        </div>
                        <div class="discovery-card-footer">
                            <span class="discovery-card-meta">Saved: {html.escape(str(p.get("saved_at", ""))[:16])}</span>
                            <a class="source-link-btn" href="{_safe_url(p.get("url", ""))}" target="_blank" rel="noopener noreferrer">Open Paper ↗</a>
                        </div>
                    </div>
                    """
                ),
                unsafe_allow_html=True,
            )
            if p.get("groq_summary"):
                with st.expander("✨ Cached AI Summary"):
                    st.markdown(p["groq_summary"])
            n_col, b1, b2 = st.columns([0.64, 0.18, 0.18])
            with n_col:
                note_val = st.text_input(
                    "Note",
                    value=p.get("notes") or "",
                    placeholder="Add personal annotation...",
                    label_visibility="collapsed",
                    key=f"lib_note_in_{p['lib_id']}",
                )
            with b1:
                if st.button("💾 Save Note", key=f"lib_note_save_{p['lib_id']}", use_container_width=True):
                    update_library_note(p["lib_id"], note_val)
                    st.toast("Paper note saved.")
            with b2:
                if st.button("🗑️ Remove", key=f"lib_rem_{p['lib_id']}", use_container_width=True):
                    remove_from_library(p["lib_id"])
                    st.rerun()

    with tab_docs:
        st.markdown("Upload **PDF, DOCX, TXT, or MD** files for local FAISS retrieval & multi-document Q&A:")
        up_files = st.file_uploader(
            "Upload document into current session",
            type=["pdf", "docx", "txt", "md"],
            accept_multiple_files=True,
            key="lib_doc_uploader",
        )
        if up_files:
            composite_key = f"{user_id}:{thread_id}"
            session_docs = st.session_state.setdefault("session_docs", {})
            for uf in up_files:
                if any(d.get("filename") == uf.name for d in session_docs.get(composite_key, [])):
                    continue
                with st.spinner(f"Indexing `{uf.name}`..."):
                    meta = ingest_document(uf.getvalue(), user_id=user_id, thread_id=thread_id, filename=uf.name)
                    session_docs.setdefault(composite_key, []).append(meta)
                    log_activity("document_upload", uf.name, f"Indexed {meta.get('chunks', 0)} chunks", "Research Library")
                    st.success(f"Indexed `{uf.name}` ({meta.get('chunks', 0)} chunks).")

        if current_docs:
            st.markdown("#### Active Conversation Documents")
            for idx, d in enumerate(current_docs):
                c1, c2 = st.columns([0.75, 0.25])
                with c1:
                    st.markdown(f"📎 **{d.get('filename')}** — `{d.get('chunks', 0)}` chunks indexed")
                with c2:
                    if st.button("💬 Ask RAG Agent", key=f"lib_ask_cur_doc_{idx}", use_container_width=True):
                        _launch_chat_prompt(f"Summarize the key sections and findings in {d.get('filename')} using rag_tool.")

        persisted_docs = list_all_uploaded_documents()
        st.markdown("#### All Indexed Documents in Vector Stores")
        if not persisted_docs:
            st.info("No indexed documents persisted on disk yet.")
        else:
            for d in persisted_docs[:25]:
                st.caption(f"📄 **{d.get('filename')}** · `{d.get('chunks', 0)}` chunks · Store `{d.get('store_user', '')}/{str(d.get('store_thread', ''))[:8]}`")

    with tab_reports:
        reports = list_research_reports()
        if not reports:
            st.info("No saved research reports yet. Run any workflow in **Research Workspace** to generate and save reports.")
        for rep in reports:
            with st.expander(f"📑 {rep['title']}  ·  [{rep['report_type']}]  ·  {str(rep.get('created_at', ''))[:16]}"):
                st.markdown(rep["content"])
                dc1, dc2, dc3 = st.columns([0.22, 0.22, 0.56])
                with dc1:
                    st.download_button(
                        "📥 .MD",
                        data=f"# {rep['title']}\n\n{rep['content']}",
                        file_name=f"{re.sub(r'[^a-zA-Z0-9_-]', '_', rep['title'])[:45]}.md",
                        mime="text/markdown",
                        key=f"rep_md_{rep['report_id']}",
                    )
                with dc2:
                    if st.button("🗑️ Delete", key=f"rep_del_{rep['report_id']}"):
                        delete_research_report(rep["report_id"])
                        st.rerun()

    with tab_notes:
        with st.form("create_research_note_form", clear_on_submit=True):
            n_title = st.text_input("Note Title", placeholder="e.g., Critique of GraphRAG indexing latency")
            n_tags = st.text_input("Tags (comma-separated)", placeholder="rag, latency, evaluation")
            n_url = st.text_input("Reference URL (optional)", placeholder="https://arxiv.org/...")
            n_body = st.text_area("Notes", placeholder="Write structured observations, formulas, or ideas...", height=110)
            submitted = st.form_submit_button("💾 Save Research Note")
        if submitted:
            if not n_body.strip():
                st.warning("Note body cannot be empty.")
            else:
                save_research_note(title=n_title or "Untitled Note", content=n_body, tags=n_tags, linked_url=n_url)
                st.success("Research note saved to SQLite!")
                st.rerun()

        notes = list_research_notes()
        if not notes:
            st.info("No saved research notes yet.")
        for note in notes:
            with st.expander(f"📝 {note['title']}  {('· ' + note['tags']) if note.get('tags') else ''}"):
                st.markdown(note["content"])
                if note.get("linked_url"):
                    st.markdown(f"🔗 Reference: [{note['linked_url']}]({note['linked_url']})")
                if st.button("🗑️ Delete Note", key=f"del_note_{note['note_id']}"):
                    delete_research_note(note["note_id"])
                    st.rerun()

    with tab_bm:
        bookmarks = list_library_items(item_type="bookmarks")
        if not bookmarks:
            st.info("No bookmarked news, India AI updates, models, or repos yet.")
        for bm in bookmarks:
            st.markdown(
                _flatten_html(
                    f"""
                    <div class="discovery-card" style="height:auto; margin-bottom:6px;">
                        <div class="discovery-card-top">
                            <span class="cat-chip">{html.escape(bm.get("item_type", "bookmark").upper())}</span>
                            <span class="pub-chip">{html.escape(bm.get("source") or "")}</span>
                        </div>
                        <h3 class="discovery-card-title" style="margin-top:6px;">{html.escape(bm["title"])}</h3>
                        <p class="discovery-card-summary">{html.escape(bm.get("summary") or "")}</p>
                        <div class="discovery-card-footer">
                            <span class="discovery-card-meta">Saved {html.escape(str(bm.get("saved_at", ""))[:16])}</span>
                            <a class="source-link-btn" href="{_safe_url(bm.get("url", ""))}" target="_blank" rel="noopener noreferrer">Open ↗</a>
                        </div>
                    </div>
                    """
                ),
                unsafe_allow_html=True,
            )
            if st.button("🗑️ Remove Bookmark", key=f"rem_bm_{bm['lib_id']}"):
                remove_from_library(bm["lib_id"])
                st.rerun()


# ---------------------------------------------------------------------------
# 5. Research History Page
# ---------------------------------------------------------------------------

def render_research_history_page(
    user_id: str,
    on_switch_thread: Callable[[str], None],
) -> None:
    _render_page_header(
        "🕘 Research History",
        "Revisit previous multi-agent sessions, paper analysis runs, comparisons, generated reports, and timeline logs.",
    )

    tab_sessions, tab_analyses, tab_comp, tab_reports, tab_act = st.tabs([
        "💬 Previous Research Sessions",
        "🔬 Paper Analysis History",
        "⚖️ Research Comparisons",
        "📑 Generated Reports",
        "⚡ Recent Activities",
    ])

    with tab_sessions:
        threads = load_all_threads_detailed(user_id)
        if not threads:
            st.info("No conversation sessions recorded in this browser session yet. Start a New Research session!")
        for idx, t in enumerate(threads):
            tid = t["thread_id"]
            c1, c2 = st.columns([0.76, 0.24])
            with c1:
                st.markdown(f"**{t.get('title', 'Conversation')}** · Last active: `{str(t.get('updated_at', ''))[:16]}`")
            with c2:
                if st.button("▶ Open Chat", key=f"hist_open_thread_{idx}_{tid}", use_container_width=True):
                    on_switch_thread(tid)
                    st.rerun()

    with tab_analyses:
        analyses = list_research_reports(report_type="Paper Analysis")
        if not analyses:
            st.info("No Paper Analysis runs yet. Launch one inside **Research Workspace -> Paper Analysis**.")
        for rep in analyses:
            with st.expander(f"🔬 {rep['title']} · {str(rep.get('created_at', ''))[:16]}"):
                st.markdown(rep["content"])

    with tab_comp:
        comps = list_research_reports(report_type="Paper Comparison")
        if not comps:
            st.info("No Research Comparisons yet. Launch one inside **Research Workspace -> Paper Comparison**.")
        for rep in comps:
            with st.expander(f"⚖️ {rep['title']} · {str(rep.get('created_at', ''))[:16]}"):
                st.markdown(rep["content"])

    with tab_reports:
        reports = list_research_reports()
        if not reports:
            st.info("No generated reports yet.")
        for rep in reports:
            with st.expander(f"📑 {rep['title']} [{rep['report_type']}] · {str(rep.get('created_at', ''))[:16]}"):
                st.markdown(rep["content"])

    with tab_act:
        activities = list_recent_activities()
        if not activities:
            st.info("No activity logged yet. Actions like saving papers, running workspace analyses, and creating notes appear here.")
        for act in activities:
            st.markdown(
                f"- **{act['activity_type'].replace('_', ' ').title()}** · {act['title']} "
                f"— *{act.get('detail', '')}* (`{str(act.get('created_at', ''))[:16]}`)"
            )
