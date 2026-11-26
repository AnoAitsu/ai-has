"""
3_Action_Log.py – Action audit log page.

Access: agent and admin.
"""

import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

import pandas as pd
import streamlit as st

from frontend import api
from frontend.nav import render_staff_sidebar
from frontend.theme import inject_deadlock_theme

st.set_page_config(page_title="AI-HAS · Action Log", page_icon="🛠️", layout="wide")


# ── Dark Emerald Theme ──────────────────────────────────────────────────────
def _inject_theme():
    st.markdown("""
    <style>
    .stApp {
        background: radial-gradient(900px 500px at 50% -10%, #12332f 0, transparent 60%), #0b1015 !important;
        color: #e8f0f5 !important;
        font-family: 'Inter', -apple-system, system-ui, sans-serif !important;
    }
    section[data-testid="stSidebar"] {
        background-color: #111a22 !important;
        border-right: 1px solid #1f2d3a !important;
    }
    section[data-testid="stSidebar"] hr { border-color: #1f2d3a !important; }
    h1, h2, h3, h4, b, strong { color: #e8f0f5 !important; }
    .stButton > button {
        border-radius: 999px !important;
        border: 1px solid #1f2d3a !important;
        background: #111a22 !important;
        color: #e8f0f5 !important;
        font-size: 13px !important;
        transition: all 0.2s ease !important;
        padding: 6px 18px !important;
    }
    .stButton > button:hover {
        border-color: #34d3b0 !important;
        color: #7cf0d0 !important;
        box-shadow: 0 0 12px rgba(52,211,176,0.25) !important;
    }
    .stButton > button[kind="primary"] {
        background: #34d3b0 !important;
        color: #04221c !important;
        border: none !important;
        font-weight: 600 !important;
    }
    div[data-baseweb="select"] > div, input, textarea {
        background-color: #0d141b !important;
        border: 1px solid #1f2d3a !important;
        border-radius: 14px !important;
        color: #e8f0f5 !important;
    }
    div[data-testid="stAlert"] {
        background: #111a22 !important;
        border: 1px solid #1f2d3a !important;
        border-radius: 14px !important;
        color: #e8f0f5 !important;
    }
    .section-header {
        font-size: 15px; font-weight: 600; color: #7cf0d0;
        border-bottom: 1px solid #1f2d3a;
        padding-bottom: 8px; margin-bottom: 16px;
        letter-spacing: 0.5px;
    }

    /* Action type badges */
    .badge {
        display: inline-block; padding: 2px 10px;
        border-radius: 999px; font-size: 12px; font-weight: 600;
        white-space: nowrap;
    }
    .badge-reset    { background:#1f2d3a; color:#60a5fa; border:1px solid #60a5fa; }
    .badge-escalate { background:#3a1f1f; color:#f87171; border:1px solid #f87171; }
    .badge-ticket   { background:#1f3a28; color:#34d3b0; border:1px solid #34d3b0; }
    .badge-other    { background:#1a1f2e; color:#a78bfa; border:1px solid #a78bfa; }

    /* Summary stats bar */
    .stats-bar {
        display: flex; gap: 16px; margin-bottom: 16px; flex-wrap: wrap;
    }
    .stat-chip {
        background: #111a22; border: 1px solid #1f2d3a; border-radius: 12px;
        padding: 10px 16px; min-width: 120px; text-align: center;
    }
    .stat-chip-num  { font-size: 24px; font-weight: 700; color: #34d3b0; }
    .stat-chip-lbl  { font-size: 11px; color: #8aa0b2; text-transform: uppercase; letter-spacing: 0.8px; }
    </style>
    """, unsafe_allow_html=True)


def _require_agent_or_admin():
    if "token" not in st.session_state:
        st.error("Please log in first.")
        st.stop()
    if st.session_state["user"]["role"] not in ("agent", "admin"):
        st.error("You do not have access to this page.")
        st.stop()


ACTION_ICONS = {
    "reset_password": "🔑",
    "escalate_to_human": "🆘",
    "create_ticket": "🎫",
    "unlock_account": "🔓",
}


def main():
    inject_deadlock_theme()
    _require_agent_or_admin()
    render_staff_sidebar(st.session_state["user"])

    # Page header
    st.markdown("""
    <div style="display:flex; align-items:center; gap:14px; margin:10px 0 24px 0;">
        <div style="width:42px;height:42px;border-radius:50%;background:linear-gradient(145deg,#15463e,#0e2a27);
                    display:flex;align-items:center;justify-content:center;
                    box-shadow:0 0 16px rgba(52,211,176,.4);border:2px solid #34d3b0;">
            <svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="#7cf0d0" stroke-width="1.8">
                <path d="M12 2l3.09 6.26L22 9.27l-5 4.87 1.18 6.88L12 17.77l-6.18 3.25L7 14.14 2 9.27l6.91-1.01L12 2z"/>
            </svg>
        </div>
        <div>
            <h2 style="margin:0;font-size:22px;font-weight:700;color:#e8f0f5;">Action Audit Log</h2>
            <span style="font-size:12px;color:#8aa0b2;">Complete record of all AI-triggered actions</span>
        </div>
    </div>
    """, unsafe_allow_html=True)

    col_refresh, _ = st.columns([1, 11])
    with col_refresh:
        if st.button("↺ Refresh"):
            st.rerun()

    actions = api.get_actions()

    if not actions:
        st.info("No actions recorded yet.")
        st.stop()

    # ── Summary stats ──────────────────────────────────────────────────────────
    total = len(actions)
    action_types = [a.get("action_type", "") for a in actions]
    resets = sum(1 for t in action_types if "reset" in t)
    escalates = sum(1 for t in action_types if "escalate" in t)
    tickets = sum(1 for t in action_types if "ticket" in t)

    st.markdown(
        f"""<div class="stats-bar">
            <div class="stat-chip"><div class="stat-chip-num">{total}</div><div class="stat-chip-lbl">Total Actions</div></div>
            <div class="stat-chip"><div class="stat-chip-num">{resets}</div><div class="stat-chip-lbl">Password Resets</div></div>
            <div class="stat-chip"><div class="stat-chip-num">{escalates}</div><div class="stat-chip-lbl">Escalations</div></div>
            <div class="stat-chip"><div class="stat-chip-num">{tickets}</div><div class="stat-chip-lbl">Tickets Created</div></div>
        </div>""",
        unsafe_allow_html=True,
    )

    # ── Logs table ─────────────────────────────────────────────────────────────
    st.markdown('<div class="section-header">📋 All Actions</div>', unsafe_allow_html=True)

    df = pd.DataFrame(actions)

    # Ensure expected columns exist
    for col in ["created_at", "user", "action_type", "result"]:
        if col not in df.columns:
            df[col] = "—"

    # Add icon prefix to action_type for display and format dict results cleanly
    df["action_type_display"] = df["action_type"].apply(
        lambda t: f"{ACTION_ICONS.get(t, '⚡')} {t}"
    )
    df["result"] = df["result"].apply(
        lambda r: ", ".join(f"{k}: {v}" for k, v in r.items()) if isinstance(r, dict) else (str(r) if r is not None else "—")
    )

    display_df = df[["created_at", "user", "action_type_display", "result"]].rename(
        columns={
            "created_at": "Time",
            "user": "User",
            "action_type_display": "Action Type",
            "result": "Result",
        }
    )

    st.dataframe(
        display_df,
        use_container_width=True,
        hide_index=True,
        column_config={
            "Time": st.column_config.TextColumn("🕐 Time", width="medium"),
            "User": st.column_config.TextColumn("👤 User", width="medium"),
            "Action Type": st.column_config.TextColumn("⚡ Action Type", width="medium"),
            "Result": st.column_config.TextColumn("✅ Result", width="large"),
        },
    )


main()
