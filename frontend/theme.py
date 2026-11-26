"""Deadlock (Steam) Occult Noir theme, SVG emblem, and queue loader for AI-HAS."""

import streamlit as st


def deadlock_wheel_svg(size: int = 44, spinning: bool = False) -> str:
    """Return the Deadlock 8-spoked occult wheel SVG emblem."""
    outer_cls = "dl-wheel-spin" if spinning else ""
    core_cls = "dl-core-pulse" if spinning else ""
    # 8-spoked notched occult compass wheel inspired by Valve's Deadlock
    return f"""
    <svg class="{outer_cls}" viewBox="0 0 100 100" width="{size}" height="{size}"
         fill="none" xmlns="http://www.w3.org/2000/svg"
         style="filter: drop-shadow(0 0 10px rgba(126, 247, 212, 0.55)); flex-shrink:0;">
      <!-- Outer notched segmented ring (8 arcs) -->
      <circle cx="50" cy="50" r="42" stroke="#8ff7db" stroke-width="7.5"
              stroke-dasharray="25.5 7.48" stroke-dashoffset="3.7" stroke-linecap="butt"/>
      <!-- Inner ring -->
      <circle cx="50" cy="50" r="24" stroke="#8ff7db" stroke-width="3.2"/>
      <!-- 8 radial spokes -->
      <g stroke="#8ff7db" stroke-width="3.8" stroke-linecap="round">
        <line x1="50" y1="8"  x2="50" y2="24"/>
        <line x1="50" y1="76" x2="50" y2="92"/>
        <line x1="8"  y1="50" x2="24" y2="50"/>
        <line x1="76" y1="50" x2="92" y2="50"/>
        <line x1="20.3" y1="20.3" x2="31.6" y2="31.6"/>
        <line x1="68.4" y1="68.4" x2="79.7" y2="79.7"/>
        <line x1="79.7" y1="20.3" x2="68.4" y2="31.6"/>
        <line x1="31.6" y1="68.4" x2="20.3" y2="79.7"/>
      </g>
      <!-- Center astral core -->
      <circle class="{core_cls}" cx="50" cy="50" r="10.5" fill="#8ff7db"/>
      <circle cx="50" cy="50" r="4.5" fill="#0d131a"/>
    </svg>
    """.strip()


def render_queue_loader(label: str = "IN QUEUE · FINDING ANSWER") -> str:
    """Return HTML for the Deadlock matchmaking queue thinking animation."""
    wheel = deadlock_wheel_svg(size=38, spinning=True)
    return f"""
    <div class="dl-queue-box">
      {wheel}
      <div class="dl-queue-text">
        <span class="dl-queue-title">{label}<span class="dl-dots"></span></span>
        <span class="dl-queue-sub">Searching the IT Knowledge Base</span>
      </div>
    </div>
    """


def inject_deadlock_theme() -> None:
    """Inject the Deadlock 1920s Occult Noir CSS across all AI-HAS pages."""
    st.markdown("""
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Cinzel:wght@600;700;800&family=Inter:wght@400;500;600;700&display=swap');

    /* ── Deadlock Twilight Horizon & Occult Noir Background ── */
    .stApp {
        background:
            radial-gradient(950px 480px at 50% -8%, rgba(212, 137, 74, 0.16) 0%, transparent 62%),
            radial-gradient(700px 420px at 50% 105%, rgba(126, 247, 212, 0.08) 0%, transparent 65%),
            linear-gradient(180deg, #0d1219 0%, #0a0e14 100%) !important;
        color: #e6edf3 !important;
        font-family: 'Inter', -apple-system, system-ui, sans-serif !important;
    }

    /* ── Sidebar: Art-Deco Dark Slate with Brass Trim ── */
    section[data-testid="stSidebar"] {
        background: linear-gradient(180deg, #111720 0%, #0d1218 100%) !important;
        border-right: 1px solid #2b3442 !important;
    }
    section[data-testid="stSidebar"] hr {
        border-color: #252f3d !important;
    }

    /* ── Headings: Deadlock Occult Serif ── */
    h1, h2, h3, .dl-serif {
        font-family: 'Cinzel', Georgia, serif !important;
        color: #e9f5f0 !important;
        letter-spacing: 0.8px !important;
    }
    h4, b, strong {
        color: #e9f5f0 !important;
    }

    /* ── Art-Deco Buttons ── */
    .stButton > button {
        border-radius: 6px !important;
        border: 1px solid #384354 !important;
        background: linear-gradient(180deg, #171f2b 0%, #111720 100%) !important;
        color: #dce6ee !important;
        font-size: 13px !important;
        font-weight: 500 !important;
        transition: all 0.2s ease !important;
        padding: 7px 18px !important;
    }
    .stButton > button:hover {
        border-color: #7ef7d4 !important;
        color: #8ff7db !important;
        box-shadow: 0 0 14px rgba(126, 247, 212, 0.25) !important;
        transform: translateY(-1px);
    }
    .stButton > button[kind="primary"] {
        background: linear-gradient(180deg, #8ff7db 0%, #5adbb5 100%) !important;
        color: #071b16 !important;
        border: 1px solid #a8fce5 !important;
        font-weight: 700 !important;
        letter-spacing: 0.4px !important;
        box-shadow: 0 0 18px rgba(126, 247, 212, 0.35) !important;
    }
    .stButton > button[kind="primary"]:hover {
        background: linear-gradient(180deg, #aefce7 0%, #7ef7d4 100%) !important;
        color: #051612 !important;
        box-shadow: 0 0 22px rgba(126, 247, 212, 0.55) !important;
    }

    /* ── Inputs & Selectboxes (excluding chat input textarea) ── */
    div[data-baseweb="select"] > div,
    input,
    textarea:not([data-testid="stChatInputTextArea"]) {
        background-color: #0e141d !important;
        border: 1px solid #2b3545 !important;
        border-radius: 8px !important;
        color: #e6edf3 !important;
    }
    div[data-baseweb="select"] > div:focus-within,
    input:focus,
    textarea:not([data-testid="stChatInputTextArea"]):focus {
        border-color: #7ef7d4 !important;
        box-shadow: 0 0 0 2px rgba(126, 247, 212, 0.2) !important;
    }

    /* ── Chat Input Box ── */
    div[data-testid="stChatInput"] {
        border-radius: 12px !important;
        background: #131a24 !important;
        border: 1px solid #344152 !important;
        padding: 4px 10px !important;
        box-shadow: 0 4px 20px rgba(0, 0, 0, 0.35) !important;
    }
    div[data-testid="stChatInput"]:focus-within {
        border-color: #7ef7d4 !important;
        box-shadow: 0 0 16px rgba(126, 247, 212, 0.28) !important;
    }
    div[data-testid="stChatInput"] > div,
    div[data-testid="stChatInput"] div[data-baseweb="textarea"],
    div[data-testid="stChatInput"] div[data-baseweb="base-input"],
    div[data-testid="stChatInput"] textarea {
        background: transparent !important;
        border: none !important;
        box-shadow: none !important;
        color: #e6edf3 !important;
    }
    div[data-testid="stChatInput"] button[data-testid="stChatInputSubmitButton"] {
        background: #7ef7d4 !important;
        color: #071b16 !important;
        border-radius: 8px !important;
    }
    div[data-testid="stChatInput"] button[data-testid="stChatInputSubmitButton"]:disabled {
        background: #1c2533 !important;
        color: #5b6d82 !important;
    }

    /* ── Chat Bubbles ── */
    div[data-testid="stChatMessage"] {
        background: transparent !important;
        border: none !important;
        padding: 6px 0 !important;
        align-items: flex-start !important;
    }
    div[data-testid="stChatMessageContent"] [data-testid="stVerticalBlock"] {
        gap: 0.35rem !important;
    }

    /* User Bubble: strictly RIGHT-aligned next to user avatar */
    div[data-testid="stChatMessage"]:has(div[data-testid="stChatMessageAvatarUser"]) {
        flex-direction: row-reverse !important;
        justify-content: flex-start !important;
    }
    div[data-testid="stChatMessage"]:has(div[data-testid="stChatMessageAvatarUser"]) > div[data-testid="stChatMessageContent"],
    div[data-testid="stChatMessage"]:has(div[data-testid="stChatMessageAvatarUser"]) div[data-testid="stChatMessageContent"] {
        background: linear-gradient(135deg, #8ff7db 0%, #56d4b0 100%) !important;
        color: #061c17 !important;
        border: 1px solid #a8fce5 !important;
        border-radius: 14px 14px 4px 14px !important;
        padding: 10px 16px !important;
        font-weight: 500 !important;
        flex: 0 1 auto !important;
        width: fit-content !important;
        max-width: 72% !important;
        margin-left: auto !important;
        margin-right: 0 !important;
        box-shadow: 0 2px 14px rgba(126, 247, 212, 0.22) !important;
        overflow: visible !important;
    }
    div[data-testid="stChatMessage"]:has(div[data-testid="stChatMessageAvatarUser"]) [data-testid="stMarkdownContainer"],
    div[data-testid="stChatMessage"]:has(div[data-testid="stChatMessageAvatarUser"]) p {
        color: #061c17 !important;
        margin: 0 !important;
        padding: 0 !important;
        line-height: 1.45 !important;
    }

    /* Assistant Bubble: LEFT-aligned Art-Deco card with subtle brass/mint edge */
    div[data-testid="stChatMessage"]:has(div[data-testid="stChatMessageAvatarAssistant"]) div[data-testid="stChatMessageContent"] {
        background: linear-gradient(180deg, #161e29 0%, #121822 100%) !important;
        color: #e6edf3 !important;
        border: 1px solid #2b3748 !important;
        border-left: 3px solid #d4894a !important;
        border-radius: 14px 14px 14px 4px !important;
        padding: 14px 18px !important;
        flex: 0 1 auto !important;
        width: fit-content !important;
        max-width: 82% !important;
        margin-left: 0 !important;
        margin-right: auto !important;
        box-shadow: 0 4px 18px rgba(0, 0, 0, 0.3) !important;
    }

    /* ── Alerts / Badges ── */
    div[data-testid="stAlert"] {
        background: #131b26 !important;
        border: 1px solid #354356 !important;
        border-left: 3px solid #7ef7d4 !important;
        border-radius: 8px !important;
        color: #e6edf3 !important;
    }

    /* ── Deadlock Queue Animation ── */
    @keyframes deadlock-spin {
        from { transform: rotate(0deg); }
        to   { transform: rotate(360deg); }
    }
    @keyframes deadlock-pulse {
        0%, 100% { opacity: 1; transform: scale(1); }
        50%      { opacity: 0.65; transform: scale(0.92); }
    }
    @keyframes deadlock-dots {
        0%   { content: ""; }
        25%  { content: "."; }
        50%  { content: ".."; }
        75%  { content: "..."; }
        100% { content: ""; }
    }
    .dl-wheel-spin {
        animation: deadlock-spin 3.6s linear infinite;
    }
    .dl-core-pulse {
        transform-origin: center;
        animation: deadlock-pulse 1.5s ease-in-out infinite;
    }
    .dl-queue-box {
        display: inline-flex;
        align-items: center;
        gap: 14px;
        padding: 10px 18px;
        background: linear-gradient(90deg, rgba(22, 30, 41, 0.95) 0%, rgba(16, 24, 34, 0.95) 100%);
        border: 1px solid rgba(126, 247, 212, 0.35);
        border-left: 3px solid #7ef7d4;
        border-radius: 10px;
        box-shadow: 0 0 20px rgba(126, 247, 212, 0.14);
        margin: 4px 0;
    }
    .dl-queue-text {
        display: flex;
        flex-direction: column;
        gap: 2px;
    }
    .dl-queue-title {
        font-family: 'Cinzel', Georgia, serif;
        font-size: 13px;
        font-weight: 700;
        letter-spacing: 1.4px;
        color: #8ff7db;
    }
    .dl-queue-sub {
        font-size: 12px;
        color: #d49b63;
        letter-spacing: 0.3px;
    }
    .dl-dots::after {
        content: "";
        animation: deadlock-dots 1.4s steps(4, end) infinite;
    }
    </style>
    """, unsafe_allow_html=True)
