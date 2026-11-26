"""
2_Tickets.py – Tickets management page.

Access: agent and admin.
"""

import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

import pandas as pd
import streamlit as st

from frontend import api
from frontend.nav import render_staff_sidebar
from frontend.theme import inject_deadlock_theme

st.set_page_config(page_title="AI-HAS · Tickets", page_icon="🛠️", layout="wide")

STATUSES   = ["", "open", "assigned", "resolved", "escalated"]
PRIORITIES = ["", "low", "medium", "high"]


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
    .section-header {
        font-size: 15px; font-weight: 600; color: #7cf0d0;
        border-bottom: 1px solid #1f2d3a;
        padding-bottom: 8px; margin-bottom: 16px;
        letter-spacing: 0.5px;
    }
    /* Ticket detail card */
    .ticket-detail-card {
        background: #111a22;
        border: 1px solid #1f2d3a;
        border-radius: 16px;
        padding: 20px 24px;
        margin: 8px 0 16px 0;
    }
    .ticket-detail-card .td-row { margin-bottom: 8px; }
    .ticket-detail-card .td-label { color: #8aa0b2; font-size: 12px; text-transform: uppercase; letter-spacing:0.8px; }
    .ticket-detail-card .td-val   { color: #e8f0f5; font-size: 14px; font-weight: 500; }

    /* Status pills */
    .pill { display:inline-block; padding:2px 10px; border-radius:999px; font-size:12px; font-weight:600; }
    .pill-open      { background:#1f3a28; color:#34d3b0; border:1px solid #34d3b0; }
    .pill-resolved  { background:#1a2e1c; color:#4ade80; border:1px solid #4ade80; }
    .pill-escalated { background:#3a1f1f; color:#f87171; border:1px solid #f87171; }
    .pill-assigned  { background:#1f2d3a; color:#60a5fa; border:1px solid #60a5fa; }
    .pill-low       { background:#1f2a1a; color:#a3e635; border:1px solid #a3e635; }
    .pill-medium    { background:#2a2010; color:#fb923c; border:1px solid #fb923c; }
    .pill-high      { background:#2a1010; color:#f87171; border:1px solid #f87171; }
    </style>
    """, unsafe_allow_html=True)


def _require_agent_or_admin():
    if "token" not in st.session_state:
        st.error("Please log in first.")
        st.stop()
    if st.session_state["user"]["role"] not in ("agent", "admin"):
        st.error("You do not have access to this page.")
        st.stop()


def _status_pill(status: str) -> str:
    cls = {"open": "pill-open", "resolved": "pill-resolved",
           "escalated": "pill-escalated", "assigned": "pill-assigned"}.get(status, "pill-open")
    return f'<span class="pill {cls}">{status}</span>'


def _priority_pill(priority: str) -> str:
    cls = {"low": "pill-low", "medium": "pill-medium", "high": "pill-high"}.get(priority, "pill-low")
    return f'<span class="pill {cls}">{priority}</span>'


def main():
    inject_deadlock_theme()
    _require_agent_or_admin()
    render_staff_sidebar(st.session_state["user"])

    # Flash message
    if st.session_state.get("_ticket_flash"):
        st.success(st.session_state.pop("_ticket_flash"))

    # Page header
    st.markdown("""
    <div style="display:flex; align-items:center; gap:14px; margin:10px 0 24px 0;">
        <div style="width:42px;height:42px;border-radius:50%;background:linear-gradient(145deg,#15463e,#0e2a27);
                    display:flex;align-items:center;justify-content:center;
                    box-shadow:0 0 16px rgba(52,211,176,.4);border:2px solid #34d3b0;">
            <svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="#7cf0d0" stroke-width="1.8">
                <path d="M9 5H7a2 2 0 0 0-2 2v12a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V7a2 2 0 0 0-2-2h-2"/>
                <rect x="9" y="3" width="6" height="4" rx="1"/>
                <path d="M9 12h6M9 16h4"/>
            </svg>
        </div>
        <div>
            <h2 style="margin:0;font-size:22px;font-weight:700;color:#e8f0f5;">Ticket Manager</h2>
            <span style="font-size:12px;color:#8aa0b2;">View, filter &amp; update support tickets</span>
        </div>
    </div>
    """, unsafe_allow_html=True)

    # ── Filters ────────────────────────────────────────────────────────────────
    st.markdown('<div class="section-header">🔍 Filters</div>', unsafe_allow_html=True)
    fc1, fc2, fc3 = st.columns([2, 2, 1])
    with fc1:
        status_filter = st.selectbox(
            "Status", STATUSES, format_func=lambda x: x if x else "All Statuses"
        )
    with fc2:
        priority_filter = st.selectbox(
            "Priority", PRIORITIES, format_func=lambda x: x if x else "All Priorities"
        )
    with fc3:
        st.markdown("<div style='height:28px'></div>", unsafe_allow_html=True)
        if st.button("↺ Refresh"):
            st.rerun()

    tickets = api.get_tickets(
        status=status_filter or None,
        priority=priority_filter or None,
    )

    if not tickets:
        st.info("No tickets found matching the selected filters.")
    else:
        # ── Ticket Table ───────────────────────────────────────────────────────────
        st.markdown(f'<div class="section-header">🎫 Tickets ({len(tickets)} found)</div>', unsafe_allow_html=True)
        df = pd.DataFrame(tickets)
        display_cols = ["id", "category", "priority", "status", "summary", "assigned_to", "created_at"]
        available = [c for c in display_cols if c in df.columns]
        st.dataframe(
            df[available],
            use_container_width=True,
            hide_index=True,
            column_config={
                "id": st.column_config.TextColumn("ID", width="small"),
                "category": st.column_config.TextColumn("Category"),
                "priority": st.column_config.TextColumn("Priority"),
                "status": st.column_config.TextColumn("Status"),
                "summary": st.column_config.TextColumn("Summary", width="large"),
                "assigned_to": st.column_config.TextColumn("Assigned To"),
                "created_at": st.column_config.TextColumn("Created At"),
            },
        )

        # ── Update Panel ───────────────────────────────────────────────────────────
        st.markdown("<div style='height:10px'></div>", unsafe_allow_html=True)
        st.markdown('<div class="section-header">✏️ Update a Ticket</div>', unsafe_allow_html=True)

        ticket_ids = [t["id"] for t in tickets]
        selected_id = st.selectbox("Select ticket ID", ticket_ids)
        selected = next((t for t in tickets if t["id"] == selected_id), None)

        if selected:
            # Detail card
            st.markdown(
                f"""<div class="ticket-detail-card">
                    <div class="td-row"><span class="td-label">Summary</span><br>
                        <span class="td-val">{selected.get('summary','—')}</span></div>
                    <div style="display:flex;gap:24px;margin-top:12px;">
                        <div><span class="td-label">Status</span><br>{_status_pill(selected.get('status',''))}</div>
                        <div><span class="td-label">Priority</span><br>{_priority_pill(selected.get('priority',''))}</div>
                        <div><span class="td-label">Assigned To</span><br>
                            <span class="td-val">{selected.get('assigned_to') or '—'}</span></div>
                        <div><span class="td-label">Category</span><br>
                            <span class="td-val">{selected.get('category','—')}</span></div>
                    </div>
                </div>""",
                unsafe_allow_html=True,
            )

            status_options = ["open", "assigned", "resolved", "escalated"]
            current_status = selected.get("status", "open")
            status_idx = status_options.index(current_status) if current_status in status_options else 0
            new_status = st.selectbox("Change status to", status_options, index=status_idx)

            if st.button("💾 Save Changes", type="primary"):
                updated = api.update_ticket(selected_id, {"status": new_status})
                if updated:
                    st.session_state["_ticket_flash"] = (
                        f"✅ Ticket #{selected_id} status updated to '{new_status}'."
                    )
                    st.rerun()


main()
