"""Shared role-aware sidebar navigation for staff subpages."""

import streamlit as st


def _safe_page_link(page: str, label: str) -> None:
    """Render st.page_link, ignoring page-lookup errors in isolated AppTest runs."""
    try:
        st.page_link(page, label=label, use_container_width=True)
    except Exception:
        pass


def render_staff_sidebar(user: dict) -> None:
    """Render sidebar navigation links for agent/admin subpages."""
    role = user.get("role", "employee")
    with st.sidebar:
        st.markdown(f"**{user['name']}** · `{role}`")
        st.divider()
        _safe_page_link("app.py", "💬 Chat Portal")
        if role in ("agent", "admin"):
            st.divider()
            st.markdown(
                '<span style="font-size:11px;color:#8aa0b2;text-transform:uppercase;'
                'letter-spacing:1px;font-weight:600;">Staff Pages</span>',
                unsafe_allow_html=True,
            )
            if role == "admin":
                nav_pages = [
                    ("📊 Dashboard", "1_Dashboard"),
                    ("🎫 Tickets", "2_Tickets"),
                    ("📋 Action Log", "3_Action_Log"),
                    ("📚 Knowledge Base", "4_Knowledge_Base"),
                ]
            else:
                nav_pages = [
                    ("🎫 Tickets", "2_Tickets"),
                    ("📋 Action Log", "3_Action_Log"),
                ]
            for label, page in nav_pages:
                _safe_page_link(f"pages/{page}.py", label)