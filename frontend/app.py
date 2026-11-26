"""
app.py – AI-HAS Employee Chat Portal (main Streamlit page).

Includes the demo login screen, sidebar with conversations, and the
chat interface with typing effect, citations, and action confirmations.
Styled with the Dark Emerald / Teal aesthetic from Ai-Has-Ollama-Integration.
"""

import re
import time
import streamlit as st

st.set_page_config(page_title="AI-HAS Helpdesk", page_icon="🛠️", layout="wide")

import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from frontend import api  # noqa: E402
from frontend.theme import (  # noqa: E402
    deadlock_wheel_svg,
    inject_deadlock_theme,
    render_queue_loader,
)


def _inject_theme():
    """Apply the Deadlock Occult Noir theme."""
    inject_deadlock_theme()


# ── Helpers ────────────────────────────────────────────────────────────────

def _strip_inline_sources(text: str) -> str:
    """Remove '[Source: ...]' tags from the reply text (citations shown separately)."""
    return re.sub(r"\s*\[Source:\s*[^\]]*\]", "", text).strip()


def _word_stream(text: str):
    """Generator that yields words one-by-one for st.write_stream."""
    for word in text.split(" "):
        yield word + " "
        time.sleep(0.03)


def _require_login():
    """If not logged in, show the login screen and stop."""
    if "token" not in st.session_state:
        _login_screen()
        st.stop()


def _login_screen():
    """Render a centered, compact demo login card with the Deadlock theme."""
    _inject_theme()
    st.markdown("""
    <style>
    section[data-testid="stSidebar"],
    button[data-testid="stSidebarCollapseButton"],
    div[data-testid="collapsedControl"] {
        display: none !important;
    }
    .block-container {
        max-width: 580px !important;
        padding: 7vh 2rem 4vh 2rem !important;
        margin: 0 auto !important;
    }
    .dl-login-card {
        background: linear-gradient(180deg, rgba(22, 30, 41, 0.94) 0%, rgba(14, 19, 27, 0.98) 100%);
        border: 1px solid #2b3748;
        border-top: 2px solid #7ef7d4;
        border-radius: 14px;
        padding: 28px 24px 20px 24px;
        box-shadow: 0 18px 48px rgba(0, 0, 0, 0.55), 0 0 28px rgba(126, 247, 212, 0.08);
        text-align: center;
        margin-bottom: 18px;
    }
    </style>
    """, unsafe_allow_html=True)

    st.markdown(f"""
    <div class="dl-login-card">
        <div style="display:inline-flex; justify-content:center; margin-bottom:14px;">
            {deadlock_wheel_svg(size=60, spinning=False)}
        </div>
        <h1 class="dl-serif" style="margin:0 0 6px 0; font-size:24px; font-weight:700; color:#8ff7db; letter-spacing:1.4px;">
            AI-HAS HELPDESK
        </h1>
        <span style="font-size:12px; color:#d49b63; letter-spacing:0.4px;">
            <i style="display:inline-block;width:7px;height:7px;border-radius:50%;background:#7ef7d4;margin-right:6px;box-shadow:0 0 8px #7ef7d4;"></i>
            Online · IT Helpdesk Portal
        </span>
    </div>
    """, unsafe_allow_html=True)

    st.subheader("Sign in to continue")

    demo_users = {
        "Employee Demo (employee@demo.com)": "employee@demo.com",
        "Agent Demo (agent@demo.com)": "agent@demo.com",
        "Admin Demo (admin@demo.com)": "admin@demo.com",
    }

    choice = st.selectbox("Select a demo user", list(demo_users.keys()))
    if st.button("Log in", type="primary", use_container_width=True):
        email = demo_users[choice]
        result = api.login(email)
        if result:
            st.session_state["token"] = result["token"]
            st.session_state["user"] = result["user"]
            st.session_state["messages"] = []
            st.session_state["conversation_id"] = None
            st.session_state["_conversations_cache"] = None
            st.rerun()

    st.markdown(
        '<p style="text-align:center; color:#7d8fa3; font-size:12px; margin-top:16px;">'
        'Demo environment · Choose a role to explore the portal</p>',
        unsafe_allow_html=True,
    )


def _refresh_conversations():
    """Fetch conversations from the API and cache in session state."""
    st.session_state["_conversations_cache"] = api.get_conversations()


def _get_cached_conversations():
    """Return cached conversations, loading once if needed."""
    if st.session_state.get("_conversations_cache") is None:
        _refresh_conversations()
    return st.session_state["_conversations_cache"]


# ── Sidebar ────────────────────────────────────────────────────────────────

def _render_sidebar():
    """Sidebar: new chat, recent chats, safety note, logout."""
    with st.sidebar:
        user = st.session_state["user"]
        st.markdown(f"**{user['name']}** · `{user['role']}`")
        st.divider()

        # New chat
        if st.button("➕ New chat", use_container_width=True):
            st.session_state["messages"] = []
            st.session_state["conversation_id"] = None
            _refresh_conversations()
            st.rerun()

        # Role-based navigation hint
        role = user.get("role", "employee")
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
            else:  # agent
                nav_pages = [
                    ("🎫 Tickets", "2_Tickets"),
                    ("📋 Action Log", "3_Action_Log"),
                ]
            for label, page in nav_pages:
                st.page_link(f"pages/{page}.py", label=label, use_container_width=True)

        # Recent chats
        st.divider()
        st.markdown("**Recent chats**")
        conversations = _get_cached_conversations()
        for conv in conversations:
            label = conv["title"][:30]
            if conv["status"] == "open":
                label = f"🟢 {label}"
            else:
                label = f"⚪ {label}"
            if st.button(label, key=f"conv_{conv['id']}", use_container_width=True):
                _load_conversation(conv["id"])
                st.rerun()

        st.divider()
        st.caption("⚠️ Do not type passwords or sensitive personal data in the chat.")
        st.divider()

        if st.button("🚪 Log out", use_container_width=True):
            st.session_state.clear()
            st.rerun()


def _load_conversation(conversation_id: int):
    """Load messages for an existing conversation into session state."""
    msgs = api.get_messages(conversation_id)
    st.session_state["conversation_id"] = conversation_id
    st.session_state["messages"] = []
    for m in msgs:
        role = "user" if m["sender"] == "user" else "assistant"
        raw_content = m.get("content", m.get("content_redacted", ""))
        content = _strip_inline_sources(raw_content) if role == "assistant" else raw_content
        entry = {"role": role, "content": content}
        if m.get("citations"):
            entry["citations"] = m["citations"]
        st.session_state["messages"].append(entry)


# ── Chat area ──────────────────────────────────────────────────────────────

def _render_chat():
    """Main chat area with message history, input, and talk-to-human."""
    _inject_theme()

    # ── Page header (always visible) ───────────────────────────────────────────
    hdr_left, hdr_right = st.columns([6, 2])
    with hdr_left:
        st.markdown(f"""
        <div style="display:flex; align-items:center; gap:14px; padding-bottom:10px;">
            {deadlock_wheel_svg(size=44, spinning=False)}
            <div>
                <b class="dl-serif" style="font-size:19px; color:#8ff7db; display:block; letter-spacing:1px;">AI-HAS ASSISTANT</b>
                <span style="font-size:12px; color:#d49b63;">
                    <i style="display:inline-block;width:7px;height:7px;border-radius:50%;background:#7ef7d4;margin-right:6px;box-shadow:0 0 8px #7ef7d4;"></i>
                    Online · IT Helpdesk
                </span>
            </div>
        </div>
        """, unsafe_allow_html=True)
    with hdr_right:
        if st.button("🧑‍💼 Talk to a human", use_container_width=True):
            st.session_state["_pending_prompt"] = "I want to talk to a human agent"
            st.rerun()

    st.markdown('<hr style="margin:0 0 20px 0; border-color:#2b3748;">', unsafe_allow_html=True)

    # ── Empty-state welcome hero (only shown when no messages and no pending prompt)
    if not st.session_state.get("messages") and not st.session_state.get("_pending_prompt"):
        user_name = st.session_state.get("user", {}).get("name", "there")
        st.markdown(f"""
        <div style="text-align:center; padding:34px 20px 26px;">
            <div style="display:inline-flex; justify-content:center; margin-bottom:18px;">
                {deadlock_wheel_svg(size=78, spinning=False)}
            </div>
            <h2 class="dl-serif" style="margin:0 0 8px 0; font-size:26px; font-weight:700; color:#8ff7db; letter-spacing:1.2px;">
                GREETINGS, {user_name.split()[0].upper()}
            </h2>
            <p style="color:#c4b6a6; font-size:15px; margin:0 0 28px 0; max-width:460px; margin-left:auto; margin-right:auto; line-height:1.6;">
                Welcome to the AI-HAS IT Helpdesk. Ask about VPNs, passwords,
                Wi-Fi, software access, or hardware issues.
            </p>
        </div>
        """, unsafe_allow_html=True)

        # Suggestion chip grid — queue prompt via session_state + rerun so it renders in the main chat flow
        st.markdown('<p style="text-align:center; color:#8aa0b2; font-size:12px; text-transform:uppercase; letter-spacing:1px; margin-bottom:12px;">Try asking about</p>', unsafe_allow_html=True)
        chips = [
            ("🌐  VPN not connecting", "My VPN is not connecting"),
            ("🔑  Forgot my password", "I forgot my password"),
            ("💻  Need software installed", "I need software installed"),
            ("📶  Wifi not working", "The wifi is not working"),
            ("🔓  Account locked out", "My account is locked out"),
            ("🖥️  Hardware issue", "I have a hardware issue"),
        ]
        for row_start in (0, 3):
            cols = st.columns(3)
            for idx, (label, prompt_text) in enumerate(chips[row_start:row_start + 3]):
                with cols[idx]:
                    if st.button(label, key=f"chip_{row_start + idx}", use_container_width=True):
                        st.session_state["_pending_prompt"] = prompt_text
                        st.rerun()

    # Display existing messages
    for msg in st.session_state.get("messages", []):
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])
            if msg["role"] == "assistant" and msg.get("citations"):
                for c in msg["citations"]:
                    st.caption(f"_Source: {c['title']}_")
            if msg.get("action"):
                action = msg["action"]
                if action.get("type") in ("create_ticket", "escalate_to_human"):
                    st.info(action["message"])
            if msg.get("escalated"):
                st.info("A human agent has been notified and will contact you.")

    # Process any queued prompt from suggestion chips or Talk-to-human button
    if pending := st.session_state.pop("_pending_prompt", None):
        _process_message(pending)

    # Chat input
    if prompt := st.chat_input("Ask for IT help..."):
        if prompt.strip():
            _process_message(prompt)


def _process_message(message: str):
    """Send a message and display the response with typing effect."""
    st.session_state["messages"].append({"role": "user", "content": message})
    with st.chat_message("user"):
        st.markdown(message)

    with st.chat_message("assistant"):
        loader = st.empty()
        loader.markdown(render_queue_loader(), unsafe_allow_html=True)
        result = api.send_message(
            st.session_state.get("conversation_id"),
            message,
        )
        loader.empty()

        if result is None:
            if st.session_state.get("messages"):
                st.session_state["messages"].pop()
            return

        st.session_state["conversation_id"] = result["conversation_id"]
        full_reply = _strip_inline_sources(result["reply"])
        st.write_stream(_word_stream(full_reply))

        citations = result.get("citations", [])
        if citations:
            for c in citations:
                st.caption(f"_Source: {c['title']}_")

        action = result.get("action")
        if action:
            # Only show the badge for ticket/escalation — reset reply is self-explanatory
            if action.get("type") in ("create_ticket", "escalate_to_human"):
                st.info(action["message"])

        if result.get("escalated"):
            st.info("A human agent has been notified and will contact you.")

    assistant_entry = {"role": "assistant", "content": full_reply}
    if citations:
        assistant_entry["citations"] = citations
    if action:
        assistant_entry["action"] = action
    if result.get("escalated"):
        assistant_entry["escalated"] = True
    st.session_state["messages"].append(assistant_entry)

    _refresh_conversations()


# ── Main ───────────────────────────────────────────────────────────────────

def main():
    _require_login()
    _render_sidebar()
    _render_chat()


if __name__ == "__main__":
    main()
