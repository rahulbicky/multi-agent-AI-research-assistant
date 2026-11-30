"""
frontend/theme.py
=================
Centralized theme design system for the Multi-Agent AI Research Assistant.

Defines Light and Dark palettes using CSS custom properties (:root variables)
and applies consistent, conflict-free styling across all Streamlit widgets,
containers, inputs, cards, chat bubbles, and the Contextual Doubt Window.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import streamlit as st


@lru_cache(maxsize=1)
def _chat_css() -> str:
    """Load the reference 'AI research workspace' CSS layer (chat.css)."""
    path = Path(__file__).resolve().parent / "styles" / "chat.css"
    try:
        return path.read_text(encoding="utf-8")
    except Exception:
        return ""

THEMES: dict[str, dict[str, str]] = {
    "light": {
        "color_scheme": "light",
        "background": "#F5F2FF",
        "background_gradient": "radial-gradient(ellipse at top right, rgba(168, 85, 247, 0.14), transparent 55%), radial-gradient(ellipse at top left, rgba(99, 102, 241, 0.12), transparent 50%)",
        "surface": "#FFFFFF",
        "surface_secondary": "#EFEAFF",
        "surface_hover": "#E5DDFD",
        "text_primary": "#1E1B4B",
        "text_secondary": "#5B5478",
        "border": "#E3DAFB",
        "accent": "#6D28D9",
        "accent_secondary": "#9333EA",
        "accent_hover": "#5B21B6",
        "accent_soft": "rgba(109, 40, 217, 0.09)",
        "accent_border": "rgba(109, 40, 217, 0.28)",
        "accent_ring": "rgba(109, 40, 217, 0.20)",
        "purple": "#4F46E5",
        "purple_secondary": "#A855F7",
        "purple_soft": "rgba(79, 70, 229, 0.10)",
        "purple_border": "rgba(109, 40, 217, 0.26)",
        "doubt_accent": "#F97316",
        "doubt_accent_2": "#FB7185",
        "doubt_border": "rgba(249, 115, 22, 0.36)",
        "input_background": "#FFFFFF",
        "input_border": "#D8CEF7",
        "sidebar_bg": "linear-gradient(180deg, #FFFFFF 0%, #F2ECFF 100%)",
        "user_bubble": "#EDE9FE",
        "user_border": "#C4B5FD",
        "code_bg": "#F7F4FF",
        "shadow_sm": "0 2px 10px rgba(79, 70, 229, 0.06)",
        "shadow_card": "0 8px 26px rgba(79, 70, 229, 0.09)",
        "shadow_accent": "0 8px 22px rgba(109, 40, 217, 0.24)",
        "scrollbar_thumb": "#D5C9F7",
        "danger": "#DC2626",
        "danger_soft": "rgba(220, 38, 38, 0.10)",
        "badge_general_bg": "rgba(5, 150, 105, 0.10)",
        "badge_general_fg": "#047857",
        "badge_general_border": "rgba(5, 150, 105, 0.28)",
        "badge_research_bg": "rgba(79, 70, 229, 0.10)",
        "badge_research_fg": "#4338CA",
        "badge_research_border": "rgba(79, 70, 229, 0.28)",
        "badge_rag_bg": "rgba(249, 115, 22, 0.10)",
        "badge_rag_fg": "#C2410C",
        "badge_rag_border": "rgba(249, 115, 22, 0.30)",
        "badge_coding_bg": "rgba(147, 51, 234, 0.10)",
        "badge_coding_fg": "#7E22CE",
        "badge_coding_border": "rgba(147, 51, 234, 0.28)",
    },
    "dark": {
        "color_scheme": "dark",
        "background": "#0E0D1B",
        "background_gradient": "radial-gradient(ellipse at top right, rgba(168, 85, 247, 0.14), transparent 55%), radial-gradient(ellipse at top left, rgba(99, 102, 241, 0.12), transparent 50%)",
        "surface": "#16142B",
        "surface_secondary": "#1E1B38",
        "surface_hover": "#27234B",
        "text_primary": "#F3F1FF",
        "text_secondary": "#A9A3CA",
        "border": "#2C274E",
        "accent": "#8B5CF6",
        "accent_secondary": "#A855F7",
        "accent_hover": "#7C3AED",
        "accent_soft": "rgba(139, 92, 246, 0.16)",
        "accent_border": "rgba(167, 139, 250, 0.34)",
        "accent_ring": "rgba(139, 92, 246, 0.26)",
        "purple": "#818CF8",
        "purple_secondary": "#C084FC",
        "purple_soft": "rgba(129, 140, 248, 0.15)",
        "purple_border": "rgba(167, 139, 250, 0.34)",
        "doubt_accent": "#FF6B35",
        "doubt_accent_2": "#FF8552",
        "doubt_border": "rgba(255, 107, 53, 0.36)",
        "input_background": "#16142B",
        "input_border": "#322D58",
        "sidebar_bg": "linear-gradient(180deg, #131126 0%, #0E0D1B 100%)",
        "user_bubble": "rgba(139, 92, 246, 0.18)",
        "user_border": "rgba(167, 139, 250, 0.36)",
        "code_bg": "#111022",
        "shadow_sm": "0 2px 10px rgba(0, 0, 0, 0.34)",
        "shadow_card": "0 8px 24px rgba(0, 0, 0, 0.42)",
        "shadow_accent": "0 8px 22px rgba(139, 92, 246, 0.32)",
        "scrollbar_thumb": "#35305E",
        "danger": "#EF4444",
        "danger_soft": "rgba(239, 68, 68, 0.12)",
        "badge_general_bg": "rgba(16, 185, 129, 0.14)",
        "badge_general_fg": "#34D399",
        "badge_general_border": "rgba(16, 185, 129, 0.30)",
        "badge_research_bg": "rgba(99, 102, 241, 0.16)",
        "badge_research_fg": "#A5B4FC",
        "badge_research_border": "rgba(99, 102, 241, 0.32)",
        "badge_rag_bg": "rgba(255, 107, 53, 0.14)",
        "badge_rag_fg": "#FF8552",
        "badge_rag_border": "rgba(255, 107, 53, 0.34)",
        "badge_coding_bg": "rgba(168, 85, 247, 0.15)",
        "badge_coding_fg": "#D8B4FE",
        "badge_coding_border": "rgba(168, 85, 247, 0.32)",
    },
}


def get_theme_css(
    theme: str,
    doubt_open: bool | None = None,
    wide_home: bool = False,
) -> str:
    """
    Build centralized CSS rules driven entirely by CSS custom properties.

    Parameters
    ----------
    theme : str
        "light" or "dark" (defaults to "dark" if unrecognized).
    doubt_open : bool | None
        Expands main container max-width when the Contextual Doubt Window is open.
    wide_home : bool
        Uses a wider discovery grid container when showing the homepage.
    """
    tokens = THEMES.get(theme if theme in THEMES else "dark", THEMES["dark"])
    if doubt_open is None:
        doubt_open = bool(st.session_state.get("_active_doubt"))
    if doubt_open:
        max_w = "1420px"
    elif wide_home:
        max_w = "1140px"
    else:
        max_w = "920px"

    return f"""
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700;800&display=swap');

    /* ── 1. Centralized Design Tokens ────────────────────────────────────── */
    :root,
    [data-testid="stApp"] {{
        color-scheme: {tokens["color_scheme"]};

        /* Core theme variables */
        --background: {tokens["background"]};
        --surface: {tokens["surface"]};
        --surface-secondary: {tokens["surface_secondary"]};
        --surface-hover: {tokens["surface_hover"]};
        --text-primary: {tokens["text_primary"]};
        --text-secondary: {tokens["text_secondary"]};
        --border: {tokens["border"]};
        --accent: {tokens["accent"]};
        --accent-secondary: {tokens["accent_secondary"]};
        --accent-hover: {tokens["accent_hover"]};
        --accent-soft: {tokens["accent_soft"]};
        --accent-border: {tokens["accent_border"]};
        --accent-ring: {tokens["accent_ring"]};
        --purple: {tokens["purple"]};
        --purple-secondary: {tokens["purple_secondary"]};
        --purple-soft: {tokens["purple_soft"]};
        --purple-border: {tokens["purple_border"]};
        --doubt-accent: {tokens["doubt_accent"]};
        --doubt-accent-2: {tokens["doubt_accent_2"]};
        --doubt-border: {tokens["doubt_border"]};
        --background-gradient: {tokens["background_gradient"]};
        --input-background: {tokens["input_background"]};
        --input-border: {tokens["input_border"]};

        /* Semantic surfaces & elevation */
        --sidebar-bg: {tokens["sidebar_bg"]};
        --user-bubble: {tokens["user_bubble"]};
        --user-border: {tokens["user_border"]};
        --code-bg: {tokens["code_bg"]};
        --shadow-sm: {tokens["shadow_sm"]};
        --shadow-card: {tokens["shadow_card"]};
        --shadow-accent: {tokens["shadow_accent"]};
        --scrollbar-thumb: {tokens["scrollbar_thumb"]};
        --danger: {tokens["danger"]};
        --danger-soft: {tokens["danger_soft"]};
        --main-max-width: {max_w};

        /* Agent badge palette */
        --badge-general-bg: {tokens["badge_general_bg"]};
        --badge-general-fg: {tokens["badge_general_fg"]};
        --badge-general-border: {tokens["badge_general_border"]};
        --badge-research-bg: {tokens["badge_research_bg"]};
        --badge-research-fg: {tokens["badge_research_fg"]};
        --badge-research-border: {tokens["badge_research_border"]};
        --badge-rag-bg: {tokens["badge_rag_bg"]};
        --badge-rag-fg: {tokens["badge_rag_fg"]};
        --badge-rag-border: {tokens["badge_rag_border"]};
        --badge-coding-bg: {tokens["badge_coding_bg"]};
        --badge-coding-fg: {tokens["badge_coding_fg"]};
        --badge-coding-border: {tokens["badge_coding_border"]};

        /* Sync Streamlit's built-in theme variables */
        --primary-color: var(--accent);
        --background-color: var(--background);
        --secondary-background-color: var(--surface-secondary);
        --text-color: var(--text-primary);
    }}

    /* ── 2. Base Reset & App Surfaces ────────────────────────────────────── */
    *, *::before, *::after {{
        box-sizing: border-box;
    }}

    html,
    body,
    [data-testid="stApp"] {{
        font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
        background-color: var(--background);
        color: var(--text-primary);
    }}

    [data-testid="stAppViewContainer"] {{
        font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
        background-color: var(--background);
        background-image: var(--background-gradient);
        background-attachment: fixed;
        color: var(--text-primary);
    }}

    [data-testid="stMain"],
    [data-testid="stAppScrollToBottomContainer"] {{
        background: transparent;
        overflow-anchor: none;
    }}

    [data-testid="stHeader"] {{
        background: transparent;
    }}

    #MainMenu,
    footer,
    [data-testid="stToolbar"],
    [data-testid="stDecoration"],
    [data-testid="stStatusWidget"] {{
        display: none;
    }}

    [data-testid="stMain"] [data-testid="stMainBlockContainer"],
    [data-testid="stApp"] .main .block-container {{
        background: transparent;
        padding-top: 14px;
        padding-left: 22px;
        padding-right: 22px;
        max-width: var(--main-max-width);
        margin: 0 auto;
        transition: max-width 0.25s ease;
    }}

    [data-testid="stApp"] [data-testid="stMarkdownContainer"],
    [data-testid="stApp"] [data-testid="stMarkdownContainer"] p,
    [data-testid="stApp"] [data-testid="stMarkdownContainer"] li,
    [data-testid="stApp"] [data-testid="stMarkdownContainer"] span {{
        color: var(--text-primary);
    }}

    [data-testid="stApp"] [data-testid="stCaptionContainer"],
    [data-testid="stApp"] [data-testid="stCaptionContainer"] p,
    [data-testid="stApp"] .stCaption {{
        color: var(--text-secondary);
        font-size: 11.5px;
    }}

    [data-testid="stApp"] hr {{
        border-color: var(--border);
    }}

    /* Sidebar expand/collapse icon buttons */
    [data-testid="stSidebarCollapseButton"],
    [data-testid="stExpandSidebarButton"] {{
        opacity: 0.9;
    }}
    [data-testid="stSidebarCollapseButton"] button,
    [data-testid="stExpandSidebarButton"] button {{
        color: var(--text-secondary);
        background: transparent;
        border: 1px solid transparent;
        border-radius: 8px;
    }}
    [data-testid="stSidebarCollapseButton"] button span,
    [data-testid="stSidebarCollapseButton"] button svg,
    [data-testid="stExpandSidebarButton"] button span,
    [data-testid="stExpandSidebarButton"] button svg {{
        color: var(--text-secondary);
        fill: var(--text-secondary);
    }}
    [data-testid="stSidebarCollapseButton"] button:hover,
    [data-testid="stExpandSidebarButton"] button:hover {{
        color: var(--accent);
        background: var(--surface-secondary);
        border-color: var(--border);
    }}

    /* ── 3. Sidebar ──────────────────────────────────────────────────────── */
    [data-testid="stApp"] [data-testid="stSidebar"],
    [data-testid="stApp"] [data-testid="stSidebar"] > div:first-child {{
        background: var(--sidebar-bg);
        border-right: 1px solid var(--border);
        color: var(--text-primary);
    }}

    .sidebar-section {{
        font-size: 10px;
        font-weight: 700;
        text-transform: uppercase;
        letter-spacing: 1.4px;
        color: var(--text-secondary);
        padding: 10px 4px 5px;
        margin-top: 4px;
    }}

    .sidebar-group-label {{
        font-size: 10px;
        font-weight: 700;
        color: var(--text-secondary);
        text-transform: uppercase;
        letter-spacing: 1px;
        padding: 6px 2px 2px;
        margin-top: 4px;
    }}

    /* Theme Toggle Group (.st-key-theme_toggle_group) */
    [data-testid="stApp"] .st-key-theme_toggle_group [data-testid="stButton"] button {{
        border-radius: 10px;
        font-size: 12.5px;
        font-weight: 600;
        padding: 6px 10px;
        min-height: 36px;
        transition: all 0.18s ease;
    }}
    [data-testid="stApp"] .st-key-theme_toggle_group [data-testid="stButton"] button[kind="primary"] {{
        background: linear-gradient(135deg, var(--accent) 0%, var(--accent-secondary) 100%);
        color: #FFFFFF;
        border: 1px solid transparent;
        box-shadow: var(--shadow-accent);
    }}
    [data-testid="stApp"] .st-key-theme_toggle_group [data-testid="stButton"] button[kind="primary"] p {{
        color: #FFFFFF;
    }}
    [data-testid="stApp"] .st-key-theme_toggle_group [data-testid="stButton"] button[kind="secondary"] {{
        background: var(--surface);
        color: var(--text-secondary);
        border: 1px solid var(--border);
    }}
    [data-testid="stApp"] .st-key-theme_toggle_group [data-testid="stButton"] button[kind="secondary"] p {{
        color: var(--text-secondary);
    }}
    [data-testid="stApp"] .st-key-theme_toggle_group [data-testid="stButton"] button[kind="secondary"]:hover {{
        border-color: var(--accent);
        background: var(--surface-secondary);
        color: var(--accent);
    }}
    [data-testid="stApp"] .st-key-theme_toggle_group [data-testid="stButton"] button[kind="secondary"]:hover p {{
        color: var(--accent);
    }}

    /* New Chat Primary Button (.st-key-new_chat_btn) */
    [data-testid="stApp"] .st-key-new_chat_btn button {{
        background: linear-gradient(135deg, var(--accent) 0%, var(--accent-secondary) 100%);
        color: #FFFFFF;
        border: none;
        border-radius: 12px;
        font-weight: 700;
        font-size: 14px;
        padding: 10px 16px;
        box-shadow: var(--shadow-accent);
        transition: all 0.2s ease;
        letter-spacing: 0.2px;
    }}
    [data-testid="stApp"] .st-key-new_chat_btn button p {{
        color: #FFFFFF;
    }}
    [data-testid="stApp"] .st-key-new_chat_btn button:hover {{
        transform: translateY(-1px);
        filter: brightness(1.06);
        box-shadow: var(--shadow-accent);
    }}
    [data-testid="stApp"] .st-key-new_chat_btn button:active {{
        transform: translateY(0);
        filter: brightness(0.97);
    }}

    /* Conversation History Thread Buttons */
    [data-testid="stApp"] [data-testid="stSidebar"] [class*="st-key-thread_btn_"] button {{
        width: 100%;
        justify-content: flex-start;
        text-align: left;
        border-radius: 10px;
        padding: 7px 10px;
        font-size: 13px;
        min-height: 36px;
        overflow: hidden;
        text-overflow: ellipsis;
        white-space: nowrap;
        transition: all 0.18s ease;
    }}
    [data-testid="stApp"] [data-testid="stSidebar"] [class*="st-key-thread_btn_"] button[kind="secondary"] {{
        background: transparent;
        border: 1px solid transparent;
        color: var(--text-primary);
        font-weight: 400;
    }}
    [data-testid="stApp"] [data-testid="stSidebar"] [class*="st-key-thread_btn_"] button[kind="secondary"] p {{
        color: var(--text-primary);
    }}
    [data-testid="stApp"] [data-testid="stSidebar"] [class*="st-key-thread_btn_"] button[kind="secondary"]:hover {{
        background: var(--surface-secondary);
        border-color: var(--accent-border);
        color: var(--accent);
    }}
    [data-testid="stApp"] [data-testid="stSidebar"] [class*="st-key-thread_btn_"] button[kind="secondary"]:hover p {{
        color: var(--accent);
    }}
    [data-testid="stApp"] [data-testid="stSidebar"] [class*="st-key-thread_btn_"] button[kind="primary"] {{
        background: var(--accent-soft);
        border: 1px solid var(--accent-border);
        color: var(--accent);
        font-weight: 600;
    }}
    [data-testid="stApp"] [data-testid="stSidebar"] [class*="st-key-thread_btn_"] button[kind="primary"] p {{
        color: var(--accent);
    }}

    /* Conversation Rename / Delete Icon Buttons */
    [data-testid="stApp"] [data-testid="stSidebar"] [class*="st-key-rename_btn_"] button,
    [data-testid="stApp"] [data-testid="stSidebar"] [class*="st-key-delete_btn_"] button {{
        background: transparent;
        border: 1px solid transparent;
        color: var(--text-secondary);
        padding: 4px 6px;
        font-size: 12px;
        min-height: 32px;
        line-height: 1;
        border-radius: 7px;
        transition: all 0.15s ease;
    }}
    [data-testid="stApp"] [data-testid="stSidebar"] [class*="st-key-rename_btn_"] button:hover {{
        color: var(--accent);
        background: var(--surface-secondary);
        border-color: var(--accent-border);
    }}
    [data-testid="stApp"] [data-testid="stSidebar"] [class*="st-key-delete_btn_"] button:hover {{
        color: var(--danger);
        background: var(--danger-soft);
        border-color: rgba(220, 38, 38, 0.28);
    }}

    /* ── 4. Text Inputs & Textareas (Search, Doubt, Dialogs) ─────────────── */
    [data-testid="stApp"] [data-testid="stTextInputRootElement"],
    [data-testid="stApp"] [data-testid="stTextInput"] [data-baseweb="base-input"],
    [data-testid="stApp"] [data-testid="stTextInput"] [data-baseweb="input"],
    [data-testid="stApp"] [data-testid="stTextArea"] [data-baseweb="textarea"],
    [data-testid="stApp"] [data-testid="stTextArea"] [data-baseweb="base-input"] {{
        background-color: var(--input-background);
        border-color: var(--input-border);
        color: var(--text-primary);
        border-radius: 10px;
    }}

    [data-testid="stApp"] [data-testid="stTextInputRootElement"] {{
        border: 1px solid var(--input-border);
        transition: border-color 0.18s ease, box-shadow 0.18s ease;
    }}
    [data-testid="stApp"] [data-testid="stTextInputRootElement"]:focus-within,
    [data-testid="stApp"] [data-testid="stTextArea"] [data-baseweb="textarea"]:focus-within {{
        border-color: var(--accent);
        box-shadow: 0 0 0 3px var(--accent-ring);
    }}

    [data-testid="stApp"] [data-testid="stTextInput"] input,
    [data-testid="stApp"] [data-testid="stTextArea"] textarea {{
        background-color: transparent;
        color: var(--text-primary);
        caret-color: var(--accent);
        font-size: 13.5px;
    }}

    [data-testid="stApp"] [data-testid="stTextInput"] input::placeholder,
    [data-testid="stApp"] [data-testid="stTextArea"] textarea::placeholder {{
        color: var(--text-secondary);
        opacity: 1;
    }}

    [data-testid="stApp"] [data-testid="stWidgetLabel"],
    [data-testid="stApp"] [data-testid="stWidgetLabel"] p {{
        color: var(--text-primary);
    }}

    /* ── 5. Document Uploader & Buttons ──────────────────────────────────── */
    [data-testid="stApp"] [data-testid="stFileUploader"] {{
        background: transparent;
    }}

    [data-testid="stApp"] [data-testid="stFileUploaderDropzone"] {{
        background-color: var(--surface);
        border: 1.5px dashed var(--user-border);
        border-radius: 12px;
        color: var(--text-primary);
        transition: border-color 0.18s ease, background-color 0.18s ease;
    }}
    [data-testid="stApp"] [data-testid="stFileUploaderDropzone"]:hover {{
        border-color: var(--accent);
        background-color: var(--surface-secondary);
    }}

    [data-testid="stApp"] [data-testid="stFileUploaderDropzoneInstructions"],
    [data-testid="stApp"] [data-testid="stFileUploaderDropzoneInstructions"] span,
    [data-testid="stApp"] [data-testid="stFileUploaderDropzoneInstructions"] small,
    [data-testid="stApp"] [data-testid="stFileUploaderDropzone"] small {{
        color: var(--text-secondary);
    }}

    [data-testid="stApp"] [data-testid="stFileUploaderDropzoneInstructions"] span:first-child {{
        color: var(--text-primary);
        font-weight: 500;
    }}

    [data-testid="stApp"] [data-testid="stFileUploaderDropzone"] svg {{
        color: var(--accent);
        fill: var(--accent);
    }}

    [data-testid="stApp"] [data-testid="stFileUploaderDropzone"] button {{
        background-color: var(--surface-secondary);
        color: var(--text-primary);
        border: 1px solid var(--border);
        border-radius: 8px;
        font-size: 12.5px;
        font-weight: 600;
        transition: all 0.18s ease;
    }}
    [data-testid="stApp"] [data-testid="stFileUploaderDropzone"] button:hover {{
        border-color: var(--accent);
        color: var(--accent);
        background-color: var(--surface-hover);
    }}

    [data-testid="stApp"] [data-testid="stFileUploaderFile"],
    [data-testid="stApp"] [data-testid="stFileUploaderFileName"],
    [data-testid="stApp"] .stFileUploaderFileData {{
        color: var(--text-primary);
    }}
    [data-testid="stApp"] [data-testid="stFileUploaderFile"] small,
    [data-testid="stApp"] .stFileUploaderFileData small {{
        color: var(--text-secondary);
    }}
    [data-testid="stApp"] [data-testid="stFileUploaderFile"] svg {{
        color: var(--accent);
        fill: var(--accent);
    }}
    [data-testid="stApp"] [data-testid="stFileUploaderDeleteBtn"] button {{
        color: var(--text-secondary);
    }}
    [data-testid="stApp"] [data-testid="stFileUploaderDeleteBtn"] button:hover {{
        color: var(--danger);
    }}

    /* ── 6. Export Download Buttons ──────────────────────────────────────── */
    [data-testid="stApp"] [data-testid="stDownloadButton"] > button {{
        background-color: var(--surface);
        border: 1px solid var(--border);
        color: var(--text-primary);
        border-radius: 8px;
        font-size: 12px;
        font-weight: 500;
        transition: all 0.15s ease;
    }}
    [data-testid="stApp"] [data-testid="stDownloadButton"] > button p {{
        color: var(--text-primary);
    }}
    [data-testid="stApp"] [data-testid="stDownloadButton"] > button:hover {{
        border-color: var(--accent);
        color: var(--accent);
        background-color: var(--surface-secondary);
    }}
    [data-testid="stApp"] [data-testid="stDownloadButton"] > button:hover p {{
        color: var(--accent);
    }}

    /* Sidebar Navigation Items ([class*="st-key-nav_btn_"]) & Quick Actions ([class*="st-key-qa_"]) */
    [data-testid="stApp"] [data-testid="stSidebar"] [class*="st-key-nav_btn_"] button {{
        width: 100%;
        justify-content: flex-start;
        text-align: left;
        border-radius: 11px;
        padding: 8px 12px;
        font-size: 13px;
        min-height: 38px;
        transition: all 0.16s ease;
    }}
    [data-testid="stApp"] [data-testid="stSidebar"] [class*="st-key-nav_btn_"] button[kind="secondary"] {{
        background: transparent;
        border: 1px solid transparent;
        color: var(--text-primary);
        font-weight: 500;
    }}
    [data-testid="stApp"] [data-testid="stSidebar"] [class*="st-key-nav_btn_"] button[kind="secondary"] p {{
        color: var(--text-primary);
    }}
    [data-testid="stApp"] [data-testid="stSidebar"] [class*="st-key-nav_btn_"] button[kind="secondary"]:hover {{
        background: var(--surface-secondary);
        border-color: var(--accent-border);
        color: var(--accent);
    }}
    [data-testid="stApp"] [data-testid="stSidebar"] [class*="st-key-nav_btn_"] button[kind="secondary"]:hover p {{
        color: var(--accent);
    }}
    [data-testid="stApp"] [data-testid="stSidebar"] [class*="st-key-nav_btn_"] button[kind="primary"] {{
        background: linear-gradient(135deg, var(--accent) 0%, var(--accent-secondary) 100%);
        border: 1px solid transparent;
        color: #FFFFFF;
        font-weight: 700;
        box-shadow: var(--shadow-sm);
    }}
    [data-testid="stApp"] [data-testid="stSidebar"] [class*="st-key-nav_btn_"] button[kind="primary"] p {{
        color: #FFFFFF;
    }}

    [data-testid="stApp"] [data-testid="stSidebar"] [class*="st-key-qa_"] button {{
        background-color: var(--surface);
        border: 1px solid var(--border);
        color: var(--text-primary);
        border-radius: 10px;
        font-size: 12px;
        font-weight: 600;
        min-height: 34px;
        padding: 5px 8px;
        transition: all 0.16s ease;
    }}
    [data-testid="stApp"] [data-testid="stSidebar"] [class*="st-key-qa_"] button p {{
        color: var(--text-primary);
        font-size: 12px;
    }}
    [data-testid="stApp"] [data-testid="stSidebar"] [class*="st-key-qa_"] button:hover {{
        background-color: var(--surface-secondary);
        border-color: var(--accent);
        color: var(--accent);
    }}
    [data-testid="stApp"] [data-testid="stSidebar"] [class*="st-key-qa_"] button:hover p {{
        color: var(--accent);
    }}

    /* ── 7. Hero / Welcome Screen & Discovery Sections ───────────────────── */
    [data-testid="stApp"] .st-key-hero-platform-card,
    .hero-platform-card {{
        background: linear-gradient(135deg, var(--surface) 0%, var(--surface-secondary) 100%);
        border: 1px solid var(--accent-border);
        border-radius: 22px;
        padding: 28px 30px 22px;
        box-shadow: var(--shadow-card);
        margin-bottom: 16px;
        position: relative;
        overflow: hidden;
    }}
    .hero-pill-badge {{
        display: inline-flex;
        align-items: center;
        gap: 6px;
        padding: 4px 12px;
        border-radius: 999px;
        background-color: var(--purple-soft);
        border: 1px solid var(--purple-border);
        color: var(--accent);
        font-size: 11.5px;
        font-weight: 700;
        letter-spacing: 0.3px;
        margin-bottom: 10px;
    }}
    .hero-header {{
        text-align: center;
        padding: 26px 18px 18px;
    }}
    .hero-logo-ring {{
        display: inline-flex;
        align-items: center;
        justify-content: center;
        width: 68px;
        height: 68px;
        border-radius: 20px;
        background: linear-gradient(135deg, var(--purple) 0%, var(--purple-secondary) 48%, var(--accent) 100%);
        box-shadow: var(--shadow-accent);
        font-size: 1.9rem;
        margin-bottom: 14px;
    }}
    .hero-title {{
        font-size: 2.55rem;
        font-weight: 800;
        background: linear-gradient(135deg, var(--purple) 0%, var(--accent) 50%, var(--accent-secondary) 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        background-clip: text;
        line-height: 1.15;
        margin: 0 0 6px;
        letter-spacing: -0.6px;
    }}
    .hero-tagline {{
        font-size: 1.05rem;
        font-weight: 700;
        color: var(--accent);
        margin-bottom: 8px;
        letter-spacing: 0.2px;
    }}
    .hero-subtitle {{
        font-size: 0.96rem;
        color: var(--text-secondary);
        font-weight: 400;
        line-height: 1.58;
        max-width: 660px;
        margin: 0;
    }}
    .hero-illustration-box {{
        display: flex;
        align-items: center;
        justify-content: center;
        padding: 8px;
    }}

    /* Central Hero Search & Suggested Topic Chips */
    [data-testid="stApp"] .st-key-hero_search_btn button {{
        background: linear-gradient(135deg, var(--accent) 0%, var(--accent-secondary) 100%);
        color: #FFFFFF;
        border: none;
        border-radius: 10px;
        font-weight: 700;
        min-height: 40px;
        box-shadow: var(--shadow-accent);
        transition: all 0.18s ease;
    }}
    [data-testid="stApp"] .st-key-hero_search_btn button p {{
        color: #FFFFFF;
    }}
    [data-testid="stApp"] .st-key-hero_search_btn button:hover {{
        transform: translateY(-1px);
        filter: brightness(1.06);
    }}
    [data-testid="stApp"] [class*="st-key-topic_chip_"] button {{
        background-color: var(--surface);
        border: 1px solid var(--border);
        color: var(--accent);
        border-radius: 999px;
        font-size: 12px;
        font-weight: 600;
        min-height: 30px;
        padding: 3px 12px;
        transition: all 0.16s ease;
    }}
    [data-testid="stApp"] [class*="st-key-topic_chip_"] button p {{
        color: var(--accent);
        font-size: 12px;
    }}
    [data-testid="stApp"] [class*="st-key-topic_chip_"] button:hover {{
        background-color: var(--surface-secondary);
        border-color: var(--accent);
        transform: translateY(-1px);
    }}

    /* Five Main Feature Cards & Dedicated Hub Launchers */
    .feature-hub-card {{
        background-color: var(--surface);
        border: 1px solid var(--border);
        border-radius: 18px;
        padding: 18px 20px;
        box-shadow: var(--shadow-card);
        min-height: 196px;
        display: flex;
        flex-direction: column;
        justify-content: space-between;
        gap: 10px;
        margin-bottom: 8px;
        transition: border-color 0.18s ease, box-shadow 0.18s ease, transform 0.18s ease;
    }}
    .feature-hub-card:hover {{
        border-color: var(--accent);
        transform: translateY(-2px);
    }}
    .feature-hub-icon {{
        width: 42px;
        height: 42px;
        border-radius: 12px;
        background: linear-gradient(135deg, var(--purple-soft) 0%, var(--accent-soft) 100%);
        border: 1px solid var(--purple-border);
        display: inline-flex;
        align-items: center;
        justify-content: center;
        font-size: 1.25rem;
        margin-bottom: 6px;
    }}
    .feature-hub-title {{
        font-size: 1.05rem;
        font-weight: 700;
        color: var(--text-primary);
        margin: 0 0 4px;
    }}
    .feature-hub-desc {{
        font-size: 12.5px;
        color: var(--text-secondary);
        line-height: 1.48;
        margin: 0;
    }}
    .feature-tag-row {{
        display: flex;
        flex-wrap: wrap;
        gap: 5px;
        margin-top: 6px;
    }}
    .feature-tag-pill {{
        padding: 2px 8px;
        border-radius: 999px;
        background-color: var(--surface-secondary);
        border: 1px solid var(--border);
        color: var(--text-secondary);
        font-size: 10.5px;
        font-weight: 600;
    }}
    [data-testid="stApp"] [class*="st-key-open_hub_"] button,
    [data-testid="stApp"] [class*="st-key-view_all_"] button {{
        background-color: var(--surface);
        border: 1px solid var(--accent-border);
        color: var(--accent);
        border-radius: 11px;
        font-size: 12.5px;
        font-weight: 700;
        min-height: 36px;
        transition: all 0.18s ease;
    }}
    [data-testid="stApp"] [class*="st-key-open_hub_"] button p,
    [data-testid="stApp"] [class*="st-key-view_all_"] button p {{
        color: var(--accent);
        font-weight: 700;
        font-size: 12.5px;
    }}
    [data-testid="stApp"] [class*="st-key-open_hub_"] button:hover,
    [data-testid="stApp"] [class*="st-key-view_all_"] button:hover {{
        background: linear-gradient(135deg, var(--accent) 0%, var(--accent-secondary) 100%);
        border-color: transparent;
        color: #FFFFFF;
        box-shadow: var(--shadow-accent);
    }}
    [data-testid="stApp"] [class*="st-key-open_hub_"] button:hover p,
    [data-testid="stApp"] [class*="st-key-view_all_"] button:hover p {{
        color: #FFFFFF;
    }}

    /* Today's AI Highlights & Quick Stats Grid */
    .highlight-mini-card {{
        background-color: var(--surface);
        border: 1px solid var(--border);
        border-radius: 15px;
        padding: 15px 17px;
        box-shadow: var(--shadow-sm);
        min-height: 154px;
        display: flex;
        flex-direction: column;
        justify-content: space-between;
        gap: 6px;
        margin-bottom: 8px;
    }}
    .quick-stats-grid {{
        display: grid;
        grid-template-columns: repeat(5, minmax(0, 1fr));
        gap: 12px;
        margin: 10px 0 18px;
    }}
    .quick-stat-card {{
        background-color: var(--surface);
        border: 1px solid var(--border);
        border-radius: 15px;
        padding: 14px 16px;
        box-shadow: var(--shadow-sm);
        text-align: center;
    }}
    .quick-stat-val {{
        font-size: 1.65rem;
        font-weight: 800;
        background: linear-gradient(135deg, var(--purple) 0%, var(--accent) 55%, var(--accent-secondary) 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        background-clip: text;
        line-height: 1.2;
    }}
    .quick-stat-lbl {{
        font-size: 11.5px;
        font-weight: 600;
        color: var(--text-secondary);
        margin-top: 4px;
    }}
    .page-header-banner {{
        background: linear-gradient(135deg, var(--surface) 0%, var(--surface-secondary) 100%);
        border: 1px solid var(--accent-border);
        border-radius: 18px;
        padding: 18px 22px;
        margin-bottom: 14px;
        box-shadow: var(--shadow-sm);
    }}
    .page-header-title {{
        font-size: 1.6rem;
        font-weight: 800;
        background: linear-gradient(135deg, var(--purple) 0%, var(--accent) 55%, var(--accent-secondary) 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        background-clip: text;
        margin: 0 0 4px;
    }}
    .page-header-sub {{
        font-size: 13px;
        color: var(--text-secondary);
        margin: 0;
    }}
    .workspace-metrics-bar {{
        display: flex;
        flex-wrap: wrap;
        justify-content: center;
        gap: 8px;
        margin: 14px auto 4px;
    }}
    .metric-pill {{
        display: inline-flex;
        align-items: center;
        gap: 6px;
        padding: 5px 12px;
        border-radius: 999px;
        background-color: var(--surface);
        border: 1px solid var(--border);
        color: var(--text-secondary);
        font-size: 12px;
        font-weight: 500;
        box-shadow: var(--shadow-sm);
    }}
    .metric-pill strong {{
        color: var(--text-primary);
        font-weight: 700;
    }}

    /* Discovery section headers */
    .discovery-section-head {{
        display: flex;
        align-items: center;
        gap: 10px;
        margin: 22px 0 8px;
        padding-bottom: 6px;
        border-bottom: 1px solid var(--border);
    }}
    .discovery-accent-bar {{
        width: 4px;
        height: 22px;
        border-radius: 4px;
        background: linear-gradient(180deg, var(--purple) 0%, var(--accent) 100%);
        flex-shrink: 0;
    }}
    .discovery-section-title {{
        font-size: 1.12rem;
        font-weight: 700;
        color: var(--text-primary);
        letter-spacing: -0.2px;
        margin: 0;
    }}
    .discovery-section-sub {{
        font-size: 12px;
        color: var(--text-secondary);
        margin-left: auto;
    }}

    /* Reusable Discovery Grid & Cards (India AI, Papers, Global News, Workspace) */
    .discovery-grid {{
        display: grid;
        grid-template-columns: repeat(2, minmax(0, 1fr));
        gap: 12px;
        margin: 10px 0 12px;
        align-items: stretch;
    }}
    .discovery-card {{
        background-color: var(--surface);
        border: 1px solid var(--border);
        border-radius: 14px;
        padding: 15px 17px;
        box-shadow: var(--shadow-sm);
        transition: border-color 0.18s ease, box-shadow 0.18s ease, transform 0.18s ease;
        display: flex;
        flex-direction: column;
        justify-content: space-between;
        gap: 8px;
        height: 100%;
    }}
    .discovery-card:hover {{
        border-color: var(--accent-border);
        box-shadow: var(--shadow-card);
    }}
    .discovery-card-top {{
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        justify-content: space-between;
        gap: 6px;
    }}
    .discovery-card-title {{
        font-size: 14.5px;
        font-weight: 700;
        color: var(--text-primary);
        line-height: 1.38;
        margin: 0;
    }}
    .discovery-card-meta {{
        font-size: 12px;
        color: var(--text-secondary);
        line-height: 1.4;
    }}
    .discovery-card-summary {{
        font-size: 13px;
        color: var(--text-secondary);
        line-height: 1.52;
        margin: 0;
    }}
    .discovery-card-footer {{
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 8px;
        padding-top: 4px;
    }}
    .source-link-btn {{
        display: inline-flex;
        align-items: center;
        gap: 4px;
        padding: 4px 10px;
        border-radius: 8px;
        background-color: var(--accent-soft);
        border: 1px solid var(--accent-border);
        color: var(--accent);
        font-size: 11.5px;
        font-weight: 600;
        text-decoration: none;
        transition: all 0.15s ease;
    }}
    .source-link-btn:hover {{
        background-color: var(--accent);
        color: #FFFFFF;
        border-color: transparent;
    }}

    /* Category & Lifecycle Status Pills */
    .cat-chip {{
        display: inline-flex;
        align-items: center;
        padding: 2px 9px;
        border-radius: 999px;
        background-color: var(--purple-soft);
        border: 1px solid var(--purple-border);
        color: var(--purple);
        font-size: 11px;
        font-weight: 600;
    }}
    .pub-chip {{
        display: inline-flex;
        align-items: center;
        padding: 2px 9px;
        border-radius: 999px;
        background-color: var(--surface-secondary);
        border: 1px solid var(--border);
        color: var(--text-primary);
        font-size: 11px;
        font-weight: 600;
    }}
    .status-pill {{
        display: inline-flex;
        align-items: center;
        padding: 2px 9px;
        border-radius: 999px;
        font-size: 10.5px;
        font-weight: 700;
        letter-spacing: 0.3px;
        text-transform: uppercase;
    }}
    .status-operational {{ background: var(--badge-general-bg); color: var(--badge-general-fg); border: 1px solid var(--badge-general-border); }}
    .status-launched    {{ background: var(--badge-research-bg); color: var(--badge-research-fg); border: 1px solid var(--badge-research-border); }}
    .status-approved    {{ background: var(--badge-coding-bg); color: var(--badge-coding-fg); border: 1px solid var(--badge-coding-border); }}
    .status-announced   {{ background: var(--badge-rag-bg); color: var(--badge-rag-fg); border: 1px solid var(--badge-rag-border); }}
    .status-proposed    {{ background: var(--purple-soft); color: var(--purple); border: 1px solid var(--purple-border); }}
    .status-update      {{ background: var(--surface-secondary); color: var(--text-secondary); border: 1px solid var(--border); }}

    /* Streamlit native st.pills & stTabs theme sync */
    [data-testid="stApp"] button[data-testid="stBaseButton-pills"] {{
        background-color: var(--surface);
        border: 1px solid var(--border);
        color: var(--text-secondary);
        border-radius: 999px;
        font-size: 12px;
        font-weight: 500;
        transition: all 0.15s ease;
    }}
    [data-testid="stApp"] button[data-testid="stBaseButton-pills"] p {{
        color: var(--text-secondary);
    }}
    [data-testid="stApp"] button[data-testid="stBaseButton-pills"]:hover {{
        border-color: var(--accent);
        background-color: var(--surface-secondary);
        color: var(--accent);
    }}
    [data-testid="stApp"] button[data-testid="stBaseButton-pills"]:hover p {{
        color: var(--accent);
    }}
    [data-testid="stApp"] button[data-testid="stBaseButton-pillsActive"] {{
        background: linear-gradient(135deg, var(--accent) 0%, var(--accent-secondary) 100%);
        border: 1px solid transparent;
        color: #FFFFFF;
        border-radius: 999px;
        font-size: 12px;
        font-weight: 600;
        box-shadow: var(--shadow-sm);
    }}
    [data-testid="stApp"] button[data-testid="stBaseButton-pillsActive"] p {{
        color: #FFFFFF;
    }}

    /* Refresh, Discuss & Workspace Jump buttons */
    [data-testid="stApp"] [class*="st-key-refresh_"] button,
    [data-testid="stApp"] [class*="st-key-discuss_"] button,
    [data-testid="stApp"] [class*="st-key-ask_india_"] button,
    [data-testid="stApp"] [class*="st-key-ws_open_"] button {{
        background-color: var(--surface);
        border: 1px solid var(--border);
        color: var(--text-primary);
        border-radius: 9px;
        font-size: 12px;
        font-weight: 600;
        min-height: 32px;
        padding: 4px 12px;
        transition: all 0.16s ease;
    }}
    [data-testid="stApp"] [class*="st-key-refresh_"] button p,
    [data-testid="stApp"] [class*="st-key-discuss_"] button p,
    [data-testid="stApp"] [class*="st-key-ask_india_"] button p,
    [data-testid="stApp"] [class*="st-key-ws_open_"] button p {{
        color: var(--text-primary);
        font-size: 12px;
    }}
    [data-testid="stApp"] [class*="st-key-refresh_"] button:hover,
    [data-testid="stApp"] [class*="st-key-discuss_"] button:hover,
    [data-testid="stApp"] [class*="st-key-ask_india_"] button:hover,
    [data-testid="stApp"] [class*="st-key-ws_open_"] button:hover {{
        border-color: var(--accent);
        background-color: var(--surface-secondary);
        color: var(--accent);
    }}
    [data-testid="stApp"] [class*="st-key-refresh_"] button:hover p,
    [data-testid="stApp"] [class*="st-key-discuss_"] button:hover p,
    [data-testid="stApp"] [class*="st-key-ask_india_"] button:hover p,
    [data-testid="stApp"] [class*="st-key-ws_open_"] button:hover p {{
        color: var(--accent);
    }}

    /* Starter Prompt Cards ([class*="st-key-card_btn_"]) */
    [data-testid="stApp"] [class*="st-key-card_btn_"] button {{
        background-color: var(--surface);
        border: 1px solid var(--border);
        border-radius: 16px;
        padding: 18px 20px;
        text-align: left;
        justify-content: flex-start;
        align-items: flex-start;
        color: var(--text-primary);
        width: 100%;
        min-height: 104px;
        box-shadow: var(--shadow-card);
        white-space: pre-wrap;
        line-height: 1.48;
        transition: all 0.2s ease;
    }}
    [data-testid="stApp"] [class*="st-key-card_btn_"] button [data-testid="stMarkdownContainer"] {{
        width: 100%;
        text-align: left;
    }}
    [data-testid="stApp"] [class*="st-key-card_btn_"] button [data-testid="stMarkdownContainer"] p {{
        color: var(--text-secondary);
        font-size: 13.5px;
        margin: 0;
    }}
    [data-testid="stApp"] [class*="st-key-card_btn_"] button [data-testid="stMarkdownContainer"] p:first-child {{
        color: var(--text-primary);
        font-size: 15px;
        font-weight: 700;
        margin-bottom: 6px;
    }}
    [data-testid="stApp"] [class*="st-key-card_btn_"] button [data-testid="stMarkdownContainer"] strong {{
        color: var(--text-primary);
        font-weight: 700;
    }}
    [data-testid="stApp"] [class*="st-key-card_btn_"] button:hover {{
        background-color: var(--surface-secondary);
        border-color: var(--accent);
        transform: translateY(-2px);
        box-shadow: var(--shadow-accent);
    }}
    [data-testid="stApp"] [class*="st-key-card_btn_"] button:focus-visible {{
        outline: 2px solid var(--accent);
        outline-offset: 2px;
    }}
    [data-testid="stApp"] [class*="st-key-card_btn_"] button:active {{
        transform: translateY(0);
    }}

    /* ── 8. Chat Messages (Main Chat & Doubt Panel) ──────────────────────── */
    [data-testid="stApp"] [data-testid="stChatMessage"] {{
        background: transparent;
        border: none;
        padding: 4px 0;
        margin-bottom: 4px;
    }}

    /* Assistant message card */
    [data-testid="stApp"] [data-testid="stChatMessage"]:not(:has([data-testid="stChatMessageAvatarUser"])) {{
        width: 100%;
        max-width: 100%;
        margin-right: auto;
    }}
    [data-testid="stApp"] [data-testid="stChatMessage"]:not(:has([data-testid="stChatMessageAvatarUser"])) [data-testid="stChatMessageContent"] {{
        width: 100%;
        max-width: 860px;
        background-color: var(--surface);
        border: 1px solid var(--border);
        border-radius: 4px 18px 18px 18px;
        padding: 14px 18px;
        box-shadow: var(--shadow-sm);
        color: var(--text-primary);
        font-size: 14.5px;
        line-height: 1.65;
    }}

    /* User message compact right-aligned speech bubble */
    [data-testid="stApp"] [data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]) {{
        flex-direction: row-reverse;
        justify-content: flex-start;
        width: 100%;
        max-width: 100%;
        margin: 2px 0 2px auto;
    }}
    [data-testid="stApp"] [data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]) [data-testid="stChatMessageContent"] {{
        flex: 1 1 auto;
        width: 100%;
        max-width: 100%;
        display: flex;
        flex-direction: column;
        align-items: flex-end;
        background: transparent;
        border: none;
        padding: 0;
        box-shadow: none;
    }}
    [data-testid="stApp"] [data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]) [data-testid="stMarkdown"] {{
        width: fit-content;
        max-width: min(75%, 660px);
        align-self: flex-end;
    }}
    [data-testid="stApp"] [data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]) [data-testid="stMarkdownContainer"] {{
        width: fit-content;
        max-width: 100%;
        background-color: var(--user-bubble);
        border: 1px solid var(--user-border);
        border-radius: 18px 4px 18px 18px;
        padding: 9px 15px;
        color: var(--text-primary);
        box-shadow: var(--shadow-sm);
        font-size: 14px;
        line-height: 1.5;
    }}
    [data-testid="stApp"] [data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]) [data-testid="stMarkdownContainer"] p {{
        margin-bottom: 0;
        color: var(--text-primary);
    }}

    /* Chat Avatars */
    [data-testid="stApp"] [data-testid="stChatMessageAvatarUser"] {{
        background-color: var(--accent);
        color: #FFFFFF;
    }}
    [data-testid="stApp"] [data-testid="stChatMessageAvatarAssistant"] {{
        background-color: var(--surface-secondary);
        color: var(--accent);
        border: 1px solid var(--accent-border);
    }}

    /* Tighten action row gaps inside chat messages */
    [data-testid="stApp"] [data-testid="stChatMessage"] [data-testid="stHorizontalBlock"] {{
        margin-top: 6px;
        margin-bottom: 0;
        gap: 6px;
    }}
    [data-testid="stApp"] [data-testid="stChatMessage"] [data-testid="stColumn"] {{
        padding: 0;
        min-height: 0;
    }}

    /* Typography, Tables, Code inside Assistant responses */
    [data-testid="stApp"] [data-testid="stChatMessageContent"] h1,
    [data-testid="stApp"] [data-testid="stChatMessageContent"] h2,
    [data-testid="stApp"] [data-testid="stChatMessageContent"] h3,
    [data-testid="stApp"] [data-testid="stChatMessageContent"] h4 {{
        color: var(--text-primary);
        font-weight: 700;
        margin-top: 14px;
        margin-bottom: 8px;
        line-height: 1.3;
    }}
    [data-testid="stApp"] [data-testid="stChatMessageContent"] p {{
        color: var(--text-primary);
        margin-bottom: 9px;
        line-height: 1.65;
    }}
    [data-testid="stApp"] [data-testid="stChatMessageContent"] ul,
    [data-testid="stApp"] [data-testid="stChatMessageContent"] ol {{
        margin-bottom: 10px;
        padding-left: 22px;
    }}
    [data-testid="stApp"] [data-testid="stChatMessageContent"] li {{
        color: var(--text-primary);
        margin-bottom: 4px;
        line-height: 1.6;
    }}
    [data-testid="stApp"] [data-testid="stChatMessageContent"] a {{
        color: var(--accent);
        text-decoration: underline;
    }}
    [data-testid="stApp"] [data-testid="stChatMessageContent"] table {{
        width: 100%;
        border-collapse: collapse;
        margin: 12px 0;
        font-size: 13.5px;
    }}
    [data-testid="stApp"] [data-testid="stChatMessageContent"] th {{
        background-color: var(--surface-secondary);
        border: 1px solid var(--border);
        padding: 8px 12px;
        font-weight: 600;
        text-align: left;
        color: var(--accent);
    }}
    [data-testid="stApp"] [data-testid="stChatMessageContent"] td {{
        border: 1px solid var(--border);
        padding: 8px 12px;
        color: var(--text-primary);
    }}
    [data-testid="stApp"] [data-testid="stChatMessageContent"] blockquote {{
        border-left: 3px solid var(--accent);
        background-color: var(--surface-secondary);
        padding: 8px 14px;
        border-radius: 0 8px 8px 0;
        margin: 10px 0;
        color: var(--text-secondary);
        font-style: italic;
    }}

    /* Code blocks */
    [data-testid="stApp"] code {{
        font-family: 'JetBrains Mono', 'Fira Code', Consolas, monospace;
        background-color: var(--code-bg);
        color: var(--accent);
        padding: 2px 6px;
        border-radius: 6px;
        font-size: 0.88em;
        border: 1px solid var(--border);
    }}
    [data-testid="stApp"] pre {{
        background-color: var(--code-bg);
        border: 1px solid var(--border);
        border-radius: 12px;
        padding: 14px 18px;
        overflow-x: auto;
    }}
    [data-testid="stApp"] pre code {{
        background-color: transparent;
        color: var(--text-primary);
        padding: 0;
        border: none;
    }}

    /* ── 9. Agent Badges ─────────────────────────────────────────────────── */
    .agent-badge {{
        display: inline-flex;
        align-items: center;
        gap: 4px;
        padding: 3px 10px;
        border-radius: 20px;
        font-size: 10.5px;
        font-weight: 700;
        letter-spacing: 0.6px;
        margin-bottom: 8px;
        text-transform: uppercase;
    }}
    .badge-general  {{ background: var(--badge-general-bg);  color: var(--badge-general-fg);  border: 1px solid var(--badge-general-border); }}
    .badge-research {{ background: var(--badge-research-bg); color: var(--badge-research-fg); border: 1px solid var(--badge-research-border); }}
    .badge-rag      {{ background: var(--badge-rag-bg);      color: var(--badge-rag-fg);      border: 1px solid var(--badge-rag-border); }}
    .badge-coding   {{ background: var(--badge-coding-bg);   color: var(--badge-coding-fg);   border: 1px solid var(--badge-coding-border); }}

    /* ── 10. Message Action Buttons (Edit, Feedback, Ask Doubt, Stop) ───── */
    [data-testid="stApp"] [class*="st-key-edit_btn_"] {{
        display: flex;
        justify-content: flex-end;
    }}
    [data-testid="stApp"] [class*="st-key-edit_btn_"] button[kind="secondary"] {{
        background: transparent;
        border: 1px solid transparent;
        color: var(--text-secondary);
        font-size: 11px;
        padding: 2px 8px;
        border-radius: 6px;
        min-height: 26px;
        line-height: 1.2;
        white-space: nowrap;
        width: auto;
        transition: all 0.15s ease;
    }}
    [data-testid="stApp"] [class*="st-key-edit_btn_"] button[kind="secondary"] p {{
        color: var(--text-secondary);
        font-size: 11px;
        white-space: nowrap;
    }}
    [data-testid="stApp"] [class*="st-key-edit_btn_"] button[kind="secondary"]:hover {{
        color: var(--accent);
        background: var(--surface-secondary);
        border-color: var(--accent-border);
    }}
    [data-testid="stApp"] [class*="st-key-edit_btn_"] button[kind="secondary"]:hover p {{
        color: var(--accent);
    }}

    /* Feedback Buttons (Thumbs Up / Thumbs Down) */
    [data-testid="stApp"] [class*="st-key-fb_like_"] button,
    [data-testid="stApp"] [class*="st-key-fb_dislike_"] button,
    [data-testid="stApp"] [class*="st-key-clear_doubt_hist_"] button,
    [data-testid="stApp"] .st-key-stop_gen_active_btn button {{
        background-color: var(--surface-secondary);
        border: 1px solid var(--border);
        color: var(--text-secondary);
        padding: 3px 10px;
        font-size: 11.5px;
        border-radius: 7px;
        min-height: 28px;
        line-height: 1.3;
        font-weight: 500;
        transition: all 0.15s ease;
    }}
    [data-testid="stApp"] [class*="st-key-fb_like_"] button p,
    [data-testid="stApp"] [class*="st-key-fb_dislike_"] button p,
    [data-testid="stApp"] [class*="st-key-clear_doubt_hist_"] button p,
    [data-testid="stApp"] .st-key-stop_gen_active_btn button p {{
        color: var(--text-secondary);
        font-size: 11.5px;
    }}
    [data-testid="stApp"] [class*="st-key-fb_like_"] button:hover,
    [data-testid="stApp"] [class*="st-key-fb_dislike_"] button:hover,
    [data-testid="stApp"] [class*="st-key-clear_doubt_hist_"] button:hover,
    [data-testid="stApp"] .st-key-stop_gen_active_btn button:hover {{
        color: var(--accent);
        border-color: var(--accent);
        background-color: var(--accent-soft);
    }}
    [data-testid="stApp"] [class*="st-key-fb_like_"] button[kind="primary"],
    [data-testid="stApp"] [class*="st-key-fb_dislike_"] button[kind="primary"] {{
        background-color: var(--accent-soft);
        border-color: var(--accent);
        color: var(--accent);
        font-weight: 600;
    }}
    [data-testid="stApp"] [class*="st-key-fb_like_"] button[kind="primary"] p,
    [data-testid="stApp"] [class*="st-key-fb_dislike_"] button[kind="primary"] p {{
        color: var(--accent);
    }}

    /* Ask Doubt Button */
    [data-testid="stApp"] [class*="st-key-doubt_btn_"] {{
        display: flex;
        justify-content: flex-end;
    }}
    [data-testid="stApp"] [class*="st-key-doubt_btn_"] button[kind="secondary"] {{
        background-color: var(--accent-soft);
        border: 1px solid var(--accent-border);
        color: var(--accent);
        padding: 3px 12px;
        font-size: 11.5px;
        border-radius: 7px;
        min-height: 28px;
        line-height: 1.3;
        font-weight: 600;
        white-space: nowrap;
        transition: all 0.18s ease;
    }}
    [data-testid="stApp"] [class*="st-key-doubt_btn_"] button[kind="secondary"] p {{
        color: var(--accent);
        font-size: 11.5px;
        white-space: nowrap;
    }}
    [data-testid="stApp"] [class*="st-key-doubt_btn_"] button[kind="secondary"]:hover {{
        background: linear-gradient(135deg, var(--accent) 0%, var(--accent-secondary) 100%);
        color: #FFFFFF;
        border-color: transparent;
        box-shadow: var(--shadow-accent);
        transform: translateY(-1px);
    }}
    [data-testid="stApp"] [class*="st-key-doubt_btn_"] button[kind="secondary"]:hover p {{
        color: #FFFFFF;
    }}
    [data-testid="stApp"] [class*="st-key-doubt_btn_"] button[kind="primary"] {{
        background: linear-gradient(135deg, var(--accent) 0%, var(--accent-secondary) 100%);
        border: 1px solid transparent;
        color: #FFFFFF;
        padding: 3px 12px;
        font-size: 11.5px;
        border-radius: 7px;
        min-height: 28px;
        line-height: 1.3;
        font-weight: 700;
        white-space: nowrap;
        box-shadow: var(--shadow-accent);
    }}
    [data-testid="stApp"] [class*="st-key-doubt_btn_"] button[kind="primary"] p {{
        color: #FFFFFF;
        font-size: 11.5px;
        white-space: nowrap;
    }}

    /* Upper-left Back to Home Button & New Chat Empty State */
    [data-testid="stApp"] .st-key-back_to_home_btn {{
        display: flex;
        justify-content: flex-start;
        margin-bottom: 6px;
    }}
    [data-testid="stApp"] .st-key-back_to_home_btn button[kind="secondary"] {{
        background-color: var(--surface);
        border: 1px solid var(--border);
        color: var(--text-primary);
        width: 36px;
        min-width: 36px;
        height: 34px;
        min-height: 34px;
        padding: 0;
        border-radius: 9px;
        display: inline-flex;
        align-items: center;
        justify-content: center;
        box-shadow: var(--shadow-card);
        transition: all 0.16s ease;
    }}
    [data-testid="stApp"] .st-key-back_to_home_btn button[kind="secondary"] p {{
        color: var(--text-primary);
        font-size: 16px;
        font-weight: 600;
        line-height: 1;
        margin: 0;
    }}
    [data-testid="stApp"] .st-key-back_to_home_btn button[kind="secondary"]:hover {{
        background-color: var(--surface-secondary);
        border-color: var(--accent-border);
        color: var(--accent);
        box-shadow: var(--shadow-accent);
        transform: translateY(-1px);
    }}
    [data-testid="stApp"] .st-key-back_to_home_btn button[kind="secondary"]:hover p {{
        color: var(--accent);
    }}
    [data-testid="stApp"] .st-key-back_to_home_btn button[kind="secondary"]:focus-visible {{
        outline: 2px solid var(--accent);
        outline-offset: 2px;
    }}
    .new-chat-empty-state {{
        margin: 24px auto 12px;
        max-width: 560px;
        padding: 20px 24px;
        border-radius: 14px;
        background-color: var(--surface);
        border: 1px solid var(--border);
        text-align: center;
        box-shadow: var(--shadow-card);
    }}
    .new-chat-empty-state h3 {{
        margin: 0 0 6px;
        font-size: 1.05rem;
        font-weight: 700;
        color: var(--text-primary);
    }}
    .new-chat-empty-state p {{
        margin: 0;
        font-size: 13px;
        line-height: 1.5;
        color: var(--text-secondary);
    }}

    /* ── 11. Bottom Chat Input Area & Send Button ────────────────────────── */
    [data-testid="stApp"] [data-testid="stBottom"],
    [data-testid="stApp"] [data-testid="stBottom"] > div,
    [data-testid="stApp"] [data-testid="stBottomBlockContainer"] {{
        background-color: var(--background);
        border-top-color: transparent;
    }}
    [data-testid="stApp"] [data-testid="stBottom"] {{
        padding-bottom: 0.85rem;
        padding-top: 0.45rem;
        z-index: 50;
    }}
    [data-testid="stApp"] [data-testid="stBottom"] > div {{
        max-width: var(--main-max-width);
        margin: 0 auto;
        transition: max-width 0.25s ease;
    }}

    /* Outer chat input card */
    [data-testid="stApp"] [data-testid="stChatInput"] {{
        background-color: var(--input-background);
        border: 1.5px solid var(--input-border);
        border-radius: 16px;
        box-shadow: var(--shadow-card);
        color: var(--text-primary);
        transition: border-color 0.2s ease, box-shadow 0.2s ease;
    }}
    [data-testid="stApp"] [data-testid="stChatInput"]:hover {{
        border-color: var(--accent-secondary);
    }}
    [data-testid="stApp"] [data-testid="stChatInput"]:focus-within {{
        border-color: var(--accent);
        box-shadow: 0 0 0 3px var(--accent-ring), var(--shadow-card);
    }}

    /* Strip dark nested wrapper backgrounds painted by Streamlit Emotion defaults */
    [data-testid="stApp"] [data-testid="stChatInput"] > div,
    [data-testid="stApp"] [data-testid="stChatInput"] [data-baseweb="textarea"],
    [data-testid="stApp"] [data-testid="stChatInput"] [data-baseweb="textarea"] > div,
    [data-testid="stApp"] [data-testid="stChatInput"] [data-baseweb="base-input"] {{
        background-color: transparent;
        border: none;
        box-shadow: none;
        color: var(--text-primary);
    }}

    [data-testid="stApp"] [data-testid="stChatInput"] textarea {{
        background-color: transparent;
        color: var(--text-primary);
        caret-color: var(--accent);
        font-size: 14px;
    }}
    [data-testid="stApp"] [data-testid="stChatInput"] textarea::placeholder {{
        color: var(--text-secondary);
        opacity: 1;
    }}
    [data-testid="stApp"] [data-testid="stChatInput"] [data-testid="InputInstructions"] {{
        color: var(--text-secondary);
    }}

    /* Send button inside chat input */
    [data-testid="stApp"] [data-testid="stChatInputSubmitButton"] {{
        background: linear-gradient(135deg, var(--accent) 0%, var(--accent-secondary) 100%);
        color: #FFFFFF;
        border: none;
        border-radius: 10px;
        transition: all 0.18s ease;
    }}
    [data-testid="stApp"] [data-testid="stChatInputSubmitButton"] svg {{
        fill: #FFFFFF;
        color: #FFFFFF;
    }}
    [data-testid="stApp"] [data-testid="stChatInputSubmitButton"]:hover:not(:disabled) {{
        transform: scale(1.05);
        filter: brightness(1.06);
    }}
    [data-testid="stApp"] [data-testid="stChatInputSubmitButton"]:disabled {{
        background: var(--surface-secondary);
        border: 1px solid var(--border);
        color: var(--text-secondary);
        opacity: 0.75;
        cursor: not-allowed;
    }}
    [data-testid="stApp"] [data-testid="stChatInputSubmitButton"]:disabled svg {{
        fill: var(--text-secondary);
        color: var(--text-secondary);
    }}

    /* ── 12. Contextual Doubt Window (Right Column) ──────────────────────── */
    [data-testid="stApp"] [data-testid="stHorizontalBlock"]:has(.doubt-panel-anchor) {{
        align-items: flex-start;
        gap: 1.25rem;
    }}
    [data-testid="stApp"] [data-testid="stColumn"]:has(.chat-scroll-marker) {{
        min-width: 0;
    }}
    [data-testid="stApp"] [data-testid="stColumn"]:has(.doubt-panel-anchor) {{
        background-color: var(--surface);
        border: 1px solid var(--doubt-border);
        border-radius: 16px;
        padding: 14px 16px;
        box-shadow: var(--shadow-card);
        position: sticky;
        top: 1rem;
        height: fit-content;
        min-width: 270px;
        transition: all 0.22s ease;
    }}
    [data-testid="stApp"] .st-key-doubt-panel-header {{
        padding-bottom: 8px;
        border-bottom: 1px solid var(--doubt-border);
        margin-bottom: 8px;
    }}
    [data-testid="stApp"] .st-key-doubt-chat-history {{
        background-color: var(--background);
        border: 1px solid var(--border);
        border-radius: 12px;
        padding: 8px 10px;
        overscroll-behavior: contain;
        scrollbar-gutter: stable;
    }}
    [data-testid="stApp"] .st-key-doubt-panel-form {{
        margin-top: 8px;
        padding-top: 8px;
        border-top: 1px solid var(--doubt-border);
    }}

    [data-testid="stApp"] .st-key-close_doubt_panel_btn button {{
        background: transparent;
        border: 1px solid var(--border);
        color: var(--text-secondary);
        padding: 2px 8px;
        font-size: 13px;
        border-radius: 7px;
        min-height: 30px;
        line-height: 1.2;
        transition: all 0.15s ease;
    }}
    [data-testid="stApp"] .st-key-close_doubt_panel_btn button:hover {{
        border-color: var(--doubt-accent);
        color: var(--doubt-accent);
        background-color: var(--surface-secondary);
    }}

    [data-testid="stApp"] [data-testid="stFormSubmitButton"] button {{
        background: linear-gradient(135deg, var(--accent) 0%, var(--accent-secondary) 100%);
        color: #FFFFFF;
        border: none;
        border-radius: 10px;
        font-weight: 600;
        padding: 8px 14px;
        box-shadow: var(--shadow-accent);
        transition: all 0.18s ease;
    }}
    [data-testid="stApp"] [data-testid="stColumn"]:has(.doubt-panel-anchor) [data-testid="stFormSubmitButton"] button {{
        background: linear-gradient(135deg, var(--doubt-accent) 0%, var(--doubt-accent-2) 100%);
    }}
    [data-testid="stApp"] [data-testid="stFormSubmitButton"] button p {{
        color: #FFFFFF;
    }}
    [data-testid="stApp"] [data-testid="stFormSubmitButton"] button:hover {{
        transform: translateY(-1px);
        filter: brightness(1.06);
    }}

    /* ── 13. Status, Expander, Dialogs, Alerts & Toast ───────────────────── */
    [data-testid="stApp"] [data-testid="stStatus"],
    [data-testid="stApp"] [data-testid="stExpander"] {{
        background-color: var(--surface);
        border: 1px solid var(--border);
        border-radius: 12px;
        color: var(--text-primary);
    }}
    [data-testid="stApp"] [data-testid="stStatus"] [data-testid="stStatusLabel"],
    [data-testid="stApp"] [data-testid="stExpander"] summary,
    [data-testid="stApp"] [data-testid="stExpander"] summary p {{
        color: var(--text-primary);
    }}
    [data-testid="stApp"] [data-testid="stExpander"] summary svg {{
        fill: var(--text-secondary);
    }}

    /* Dialogs / Modals (Rename, Delete, Edit Message) */
    [role="dialog"],
    [data-testid="stDialog"] [role="dialog"] {{
        background-color: var(--surface);
        border: 1px solid var(--border);
        color: var(--text-primary);
        border-radius: 16px;
        box-shadow: var(--shadow-card);
    }}
    [role="dialog"] h1,
    [role="dialog"] h2,
    [role="dialog"] h3,
    [role="dialog"] p,
    [role="dialog"] label {{
        color: var(--text-primary);
    }}
    [role="dialog"] [data-testid="stTextInputRootElement"],
    [role="dialog"] [data-baseweb="base-input"],
    [role="dialog"] [data-baseweb="textarea"] {{
        background-color: var(--input-background);
        border-color: var(--input-border);
        color: var(--text-primary);
    }}
    [role="dialog"] input,
    [role="dialog"] textarea {{
        color: var(--text-primary);
    }}
    [role="dialog"] [data-testid="InputInstructions"],
    [data-testid="stApp"] [data-testid="InputInstructions"] {{
        color: var(--text-secondary);
    }}
    [role="dialog"] button[kind="primary"] {{
        background: linear-gradient(135deg, var(--accent) 0%, var(--accent-secondary) 100%);
        color: #FFFFFF;
        border: none;
    }}
    [role="dialog"] button[kind="primary"] p {{
        color: #FFFFFF;
    }}
    [role="dialog"] button[kind="secondary"] {{
        background-color: var(--surface-secondary);
        color: var(--text-primary);
        border: 1px solid var(--border);
    }}
    [role="dialog"] button[kind="secondary"] p {{
        color: var(--text-primary);
    }}
    [role="dialog"] button[kind="secondary"]:hover {{
        border-color: var(--accent);
        color: var(--accent);
    }}
    [role="dialog"] button[aria-label="Close"] {{
        color: var(--text-secondary);
    }}

    [data-testid="stToast"] {{
        background-color: var(--surface);
        border: 1px solid var(--border);
        border-radius: 12px;
        color: var(--text-primary);
        box-shadow: var(--shadow-card);
    }}

    /* Global disabled state & focus-visible accessibility */
    [data-testid="stApp"] button:disabled {{
        opacity: 0.55;
        cursor: not-allowed;
        transform: none;
    }}
    [data-testid="stApp"] button:focus-visible {{
        outline: 2px solid var(--accent);
        outline-offset: 2px;
    }}

    /* Thinking Indicator */
    @keyframes pulse-dot {{
        0%, 100% {{ transform: scale(0.85); opacity: 0.5; }}
        50% {{ transform: scale(1.2); opacity: 1; }}
    }}
    .thinking-dot {{
        width: 8px;
        height: 8px;
        background: linear-gradient(135deg, var(--accent), var(--accent-secondary));
        border-radius: 50%;
        display: inline-block;
        animation: pulse-dot 1.2s infinite ease-in-out;
    }}
    .thinking-dot:nth-child(2) {{ animation-delay: 0.2s; }}
    .thinking-dot:nth-child(3) {{ animation-delay: 0.4s; }}

    /* Scrollbars */
    ::-webkit-scrollbar {{ width: 5px; height: 5px; }}
    ::-webkit-scrollbar-track {{ background: transparent; }}
    ::-webkit-scrollbar-thumb {{
        background: var(--scrollbar-thumb);
        border-radius: 4px;
    }}
    ::-webkit-scrollbar-thumb:hover {{ background: var(--accent); }}

    /* Selectbox & Popover dropdowns */
    [data-testid="stApp"] [data-testid="stSelectbox"] [data-baseweb="select"] > div {{
        background-color: var(--input-background);
        border-color: var(--input-border);
        color: var(--text-primary);
        border-radius: 10px;
    }}
    [data-testid="stApp"] [data-testid="stSelectbox"] svg {{
        fill: var(--text-secondary);
        color: var(--text-secondary);
    }}
    [data-baseweb="popover"],
    [data-baseweb="popover"] ul,
    [role="listbox"] {{
        background-color: var(--surface);
        border: 1px solid var(--border);
        color: var(--text-primary);
    }}
    [role="option"] {{
        background-color: var(--surface);
        color: var(--text-primary);
    }}
    [role="option"]:hover,
    [role="option"][aria-selected="true"] {{
        background-color: var(--surface-secondary);
        color: var(--accent);
    }}

    /* Streamlit Tabs, MultiSelect, Radio & Alerts */
    [data-testid="stApp"] [data-testid="stTabs"] [role="tablist"] {{
        border-bottom: 1px solid var(--border);
        gap: 6px;
    }}
    [data-testid="stApp"] [data-testid="stTabs"] button[role="tab"] {{
        background: transparent;
        color: var(--text-secondary);
        border-radius: 10px 10px 0 0;
        padding: 8px 14px;
        font-weight: 600;
        font-size: 13px;
    }}
    [data-testid="stApp"] [data-testid="stTabs"] button[role="tab"] p {{
        color: var(--text-secondary);
    }}
    [data-testid="stApp"] [data-testid="stTabs"] button[role="tab"][aria-selected="true"] {{
        color: var(--accent);
        background-color: var(--accent-soft);
    }}
    [data-testid="stApp"] [data-testid="stTabs"] button[role="tab"][aria-selected="true"] p {{
        color: var(--accent);
    }}
    [data-testid="stApp"] [data-testid="stMultiSelect"] [data-baseweb="select"] > div {{
        background-color: var(--input-background);
        border-color: var(--input-border);
        border-radius: 10px;
    }}
    [data-testid="stApp"] [data-baseweb="tag"] {{
        background-color: var(--accent-soft);
        border: 1px solid var(--accent-border);
        color: var(--accent);
    }}
    [data-testid="stApp"] [data-baseweb="tag"] span {{
        color: var(--accent);
    }}
    [data-testid="stApp"] [data-testid="stAlert"] {{
        background-color: var(--surface);
        border: 1px solid var(--accent-border);
        border-radius: 12px;
        color: var(--text-primary);
    }}

    /* ── 14. Responsive Breakpoints ──────────────────────────────────────── */
    @media (max-width: 980px) {{
        .quick-stats-grid {{ grid-template-columns: repeat(3, minmax(0, 1fr)); }}
    }}
    @media (max-width: 768px) {{
        .discovery-grid {{ grid-template-columns: 1fr; gap: 10px; }}
        .quick-stats-grid {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }}
        .hero-title {{ font-size: 2.0rem; }}
        .hero-platform-card {{ padding: 20px 16px; }}
        [data-testid="stMain"] [data-testid="stMainBlockContainer"],
        [data-testid="stApp"] .main .block-container {{
            padding-left: 10px;
            padding-right: 10px;
        }}
        [data-testid="stApp"] [data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]) [data-testid="stMarkdown"] {{
            max-width: 88%;
        }}
        [data-testid="stApp"] [data-testid="stHorizontalBlock"]:has(.doubt-panel-anchor) {{
            display: block;
        }}
        [data-testid="stApp"] [data-testid="stColumn"]:has(.doubt-panel-anchor) {{
            width: 100%;
            margin-top: 1rem;
            position: relative;
            top: 0;
            border-radius: 14px;
        }}
    }}
    @media (max-width: 480px) {{
        .quick-stats-grid {{ grid-template-columns: 1fr; }}
        .hero-title {{ font-size: 1.65rem; }}
        .hero-logo-ring {{ width: 56px; height: 56px; font-size: 1.5rem; }}
    }}
    {_chat_css()}
    </style>
    """
