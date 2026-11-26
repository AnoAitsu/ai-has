"""
1_Dashboard.py – Admin dashboard with KPIs, charts, and recent tickets.

Access: admin only.
"""

import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

import pandas as pd
import streamlit as st

from frontend import api
from frontend.nav import render_staff_sidebar
from frontend.theme import inject_deadlock_theme

st.set_page_config(page_title="AI-HAS · Dashboard", page_icon="🛠️", layout="wide")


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
        transform: translateY(-1px);
    }
    .stButton > button[kind="primary"] {
        background: #34d3b0 !important;
        color: #04221c !important;
        border: none !important;
        font-weight: 600 !important;
        box-shadow: 0 0 14px rgba(52,211,176,0.35) !important;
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
    /* KPI card panels (st.metric dark emerald theme) */
    div[data-testid="stMetric"] {
        background: #111a22;
        border: 1px solid #1f2d3a;
        border-radius: 16px;
        padding: 18px 22px;
        transition: box-shadow 0.2s;
    }
    div[data-testid="stMetric"]:hover { box-shadow: 0 0 18px rgba(52,211,176,0.15); }
    div[data-testid="stMetricLabel"] p { font-size: 12px !important; color: #8aa0b2 !important; text-transform: uppercase; letter-spacing: 1px; }
    div[data-testid="stMetricValue"] { font-size: 30px !important; font-weight: 700 !important; color: #34d3b0 !important; }

    /* Section header */
    .section-header {
        font-size: 15px; font-weight: 600; color: #7cf0d0;
        border-bottom: 1px solid #1f2d3a;
        padding-bottom: 8px; margin-bottom: 16px;
        letter-spacing: 0.5px;
    }
    /* Dataframe override */
    .stDataFrame { border-radius: 12px !important; overflow: hidden; }
    iframe[title="st_aggrid.AgGrid"] { background: transparent !important; }

    /* Bar chart dark tweaks */
    .stVegaLiteChart, .stBarChart { background: transparent !important; }

    /* Status pill colours */
    .pill {
        display: inline-block; padding: 2px 10px;
        border-radius: 999px; font-size: 12px; font-weight: 600;
    }
    .pill-open     { background:#1f3a28; color:#34d3b0; border:1px solid #34d3b0; }
    .pill-resolved { background:#1a2e1c; color:#4ade80; border:1px solid #4ade80; }
    .pill-escalated{ background:#3a1f1f; color:#f87171; border:1px solid #f87171; }
    .pill-assigned { background:#1f2d3a; color:#60a5fa; border:1px solid #60a5fa; }
    </style>
    """, unsafe_allow_html=True)


def _require_admin():
    if "token" not in st.session_state:
        st.error("Please log in first.")
        st.stop()
    if st.session_state["user"]["role"] != "admin":
        st.error("You do not have access to this page.")
        st.stop()


def _status_pill(status: str) -> str:
    cls = {
        "open": "pill-open",
        "resolved": "pill-resolved",
        "escalated": "pill-escalated",
        "assigned": "pill-assigned",
    }.get(status, "pill-open")
    return f'<span class="pill {cls}">{status}</span>'


def main():
    inject_deadlock_theme()
    _require_admin()
    render_staff_sidebar(st.session_state["user"])

    # Page header
    st.markdown("""
    <div style="display:flex; align-items:center; gap:14px; margin:10px 0 24px 0;">
        <div style="width:42px;height:42px;border-radius:50%;background:linear-gradient(145deg,#15463e,#0e2a27);
                    display:flex;align-items:center;justify-content:center;
                    box-shadow:0 0 16px rgba(52,211,176,.4);border:2px solid #34d3b0;">
            <svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="#7cf0d0" stroke-width="1.8">
                <rect x="2" y="3" width="20" height="14" rx="2"/>
                <path d="M8 21h8M12 17v4"/>
            </svg>
        </div>
        <div>
            <h2 style="margin:0;font-size:22px;font-weight:700;color:#e8f0f5;">Admin Dashboard</h2>
            <span style="font-size:12px;color:#8aa0b2;">Live KPIs &amp; Analytics</span>
        </div>
    </div>
    """, unsafe_allow_html=True)

    col_refresh, _ = st.columns([1, 11])
    with col_refresh:
        if st.button("↺ Refresh", key="dash_refresh"):
            st.rerun()

    metrics = api.get_metrics()
    if metrics is None:
        st.stop()

    # ── KPI Cards ──────────────────────────────────────────────────────────────
    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Total Conversations", metrics["total_conversations"])
    k2.metric("Deflection Rate", f"{metrics['deflection_rate'] * 100:.1f}%")
    k3.metric("Avg Latency", f"{metrics['avg_latency_ms'] / 1000:.1f}s")
    k4.metric("MTTR", f"{metrics['mttr_minutes']:.1f} min")

    st.markdown("<div style='height:20px'></div>", unsafe_allow_html=True)

    # ── Charts row ─────────────────────────────────────────────────────────────
    left, right = st.columns([3, 2])

    with left:
        st.markdown('<div class="section-header">📈 Conversations per Day</div>', unsafe_allow_html=True)
        cpd = metrics.get("conversations_per_day", [])
        if cpd:
            df_cpd = pd.DataFrame(cpd)
            st.bar_chart(df_cpd, x="date", y="count", use_container_width=True, color="#34d3b0")
        else:
            st.info("No conversation data yet.")

    with right:
        st.markdown('<div class="section-header">🏷️ Top Categories</div>', unsafe_allow_html=True)
        cats = metrics.get("top_categories", [])
        if cats:
            df_cats = pd.DataFrame(cats)
            st.bar_chart(df_cats, x="category", y="count", use_container_width=True, color="#34d3b0")
        else:
            st.info("No category data yet.")

    st.markdown("<div style='height:20px'></div>", unsafe_allow_html=True)

    # ── Recent Tickets table ───────────────────────────────────────────────────
    st.markdown('<div class="section-header">🎫 Recent Tickets</div>', unsafe_allow_html=True)
    tickets = api.get_tickets()
    if tickets:
        df_t = pd.DataFrame(tickets[:10])
        for col in ["id", "category", "priority", "status", "summary", "created_at"]:
            if col not in df_t.columns:
                df_t[col] = "—"
        df_t = df_t[["id", "category", "priority", "status", "summary", "created_at"]]
        st.dataframe(
            df_t,
            use_container_width=True,
            hide_index=True,
            column_config={
                "id": st.column_config.TextColumn("ID", width="small"),
                "status": st.column_config.TextColumn("Status"),
                "priority": st.column_config.TextColumn("Priority"),
                "category": st.column_config.TextColumn("Category"),
                "summary": st.column_config.TextColumn("Summary", width="large"),
                "created_at": st.column_config.TextColumn("Created At"),
            },
        )
    else:
        st.info("No tickets yet.")


main()
