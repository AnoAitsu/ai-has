"""
4_Knowledge_Base.py – SOP document management page.

Access: admin only.
"""

import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

import pandas as pd
import streamlit as st

from frontend import api
from frontend.nav import render_staff_sidebar
from frontend.theme import inject_deadlock_theme

st.set_page_config(page_title="AI-HAS · Knowledge Base", page_icon="🛠️", layout="wide")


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

    /* Upload zone card */
    .upload-card {
        background: #111a22;
        border: 2px dashed #1f2d3a;
        border-radius: 16px;
        padding: 24px;
        text-align: center;
        transition: border-color 0.2s;
        margin-bottom: 8px;
    }
    .upload-card:hover { border-color: #34d3b0; }
    .upload-icon { font-size: 32px; margin-bottom: 8px; }
    .upload-hint { font-size: 13px; color: #8aa0b2; }

    /* Info panel */
    .info-panel {
        background: #111a22;
        border: 1px solid #1f2d3a;
        border-left: 3px solid #34d3b0;
        border-radius: 12px;
        padding: 14px 18px;
        margin-bottom: 16px;
        font-size: 13px;
        color: #8aa0b2;
        line-height: 1.6;
    }

    /* Warning panel */
    .warn-panel {
        background: #1f1a10;
        border: 1px solid #3d2e10;
        border-left: 3px solid #fb923c;
        border-radius: 12px;
        padding: 14px 18px;
        margin-bottom: 16px;
        font-size: 13px;
        color: #fb923c;
        line-height: 1.6;
    }

    /* File type badge */
    .ftype-badge {
        display: inline-block; padding: 1px 8px; border-radius: 6px;
        font-size: 11px; font-weight: 700; text-transform: uppercase;
        background: #1f2d3a; color: #34d3b0; border: 1px solid #34d3b0;
    }
    </style>
    """, unsafe_allow_html=True)


def _require_admin():
    if "token" not in st.session_state:
        st.error("Please log in first.")
        st.stop()
    if st.session_state["user"]["role"] != "admin":
        st.error("You do not have access to this page.")
        st.stop()


def main():
    inject_deadlock_theme()
    _require_admin()
    render_staff_sidebar(st.session_state["user"])

    # Flash message
    if st.session_state.get("_kb_flash"):
        st.success(st.session_state.pop("_kb_flash"))

    # Page header
    st.markdown("""
    <div style="display:flex; align-items:center; gap:14px; margin:10px 0 24px 0;">
        <div style="width:42px;height:42px;border-radius:50%;background:linear-gradient(145deg,#15463e,#0e2a27);
                    display:flex;align-items:center;justify-content:center;
                    box-shadow:0 0 16px rgba(52,211,176,.4);border:2px solid #34d3b0;">
            <svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="#7cf0d0" stroke-width="1.8">
                <path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20"/>
                <path d="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z"/>
            </svg>
        </div>
        <div>
            <h2 style="margin:0;font-size:22px;font-weight:700;color:#e8f0f5;">Knowledge Base</h2>
            <span style="font-size:12px;color:#8aa0b2;">Manage SOP documents &amp; vector index</span>
        </div>
    </div>
    """, unsafe_allow_html=True)

    # ── Info panel ─────────────────────────────────────────────────────────────
    st.markdown("""
    <div class="info-panel">
        📌 <strong style="color:#e8f0f5;">How it works:</strong> Upload <code>.txt</code> or <code>.md</code> SOP documents
        and they will be indexed into the AI's knowledge base. The AI will use these documents
        to answer employee questions about VPN, wifi, software access, and hardware.
    </div>
    """, unsafe_allow_html=True)

    # ── Document list ──────────────────────────────────────────────────────────
    st.markdown('<div class="section-header">📄 Indexed SOP Documents</div>', unsafe_allow_html=True)
    docs = api.get_kb_documents()

    if docs:
        df = pd.DataFrame(docs)
        available = [c for c in ["id", "title", "category", "source_file", "updated_at"] if c in df.columns]
        st.dataframe(
            df[available],
            use_container_width=True,
            hide_index=True,
            column_config={
                "id": st.column_config.NumberColumn("ID", width="small"),
                "title": st.column_config.TextColumn("Title", width="medium"),
                "category": st.column_config.TextColumn("Category"),
                "source_file": st.column_config.TextColumn("Source File"),
                "updated_at": st.column_config.TextColumn("Last Updated"),
            },
        )
        st.caption(f"🗂️ {len(docs)} document(s) in the index")
    else:
        st.markdown("""
        <div class="warn-panel">
            ⚠️ <strong>No documents indexed yet.</strong> Upload your first SOP document below
            to give the AI knowledge about your IT policies and procedures.
        </div>
        """, unsafe_allow_html=True)

    st.markdown("<div style='height:8px'></div>", unsafe_allow_html=True)

    # ── Upload ─────────────────────────────────────────────────────────────────
    st.markdown('<div class="section-header">📤 Upload New SOP Document</div>', unsafe_allow_html=True)

    uploaded = st.file_uploader(
        "Drop a .txt or .md SOP file here",
        type=["txt", "md"],
        help="Supported formats: plain text (.txt) or Markdown (.md). Max 1 MB.",
    )

    if uploaded is not None:
        # Preview file info
        ext = uploaded.name.rsplit(".", 1)[-1].upper() if "." in uploaded.name else "FILE"
        size_kb = round(uploaded.size / 1024, 1) if hasattr(uploaded, "size") else "?"
        st.markdown(
            f"""<div style="background:#111a22;border:1px solid #1f2d3a;border-radius:12px;
                            padding:12px 18px;margin:8px 0;display:flex;align-items:center;gap:14px;">
                <span class="ftype-badge">{ext}</span>
                <span style="color:#e8f0f5;font-size:14px;font-weight:500;">{uploaded.name}</span>
                <span style="color:#8aa0b2;font-size:12px;">{size_kb} KB</span>
            </div>""",
            unsafe_allow_html=True,
        )
        if st.button("📤 Upload & Index", type="primary"):
            with st.spinner("Uploading and indexing document..."):
                result = api.upload_kb_document(uploaded)
            if result:
                st.session_state["_kb_flash"] = (
                    f"✅ Document '{uploaded.name}' indexed successfully (ID: {result['document_id']})."
                )
                st.rerun()

    # ── Re-index ───────────────────────────────────────────────────────────────
    st.markdown("<div style='height:8px'></div>", unsafe_allow_html=True)
    st.markdown('<div class="section-header">🔄 Re-index Knowledge Base</div>', unsafe_allow_html=True)

    st.markdown("""
    <div class="info-panel">
        🔄 <strong style="color:#e8f0f5;">Re-indexing</strong> rebuilds the entire vector search index
        from all uploaded documents. Use this if the AI seems unaware of recently uploaded SOPs.
    </div>
    """, unsafe_allow_html=True)

    col1, col2 = st.columns([2, 8])
    with col1:
        if st.button("🔄 Re-index Now", key="reindex_btn"):
            with st.spinner("Rebuilding vector index — please wait..."):
                result = api.reindex_kb()
            if result:
                st.success(
                    f"✅ Re-index complete. {result.get('documents', '?')} documents indexed."
                )


main()
