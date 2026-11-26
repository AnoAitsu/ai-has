"""
api.py – All HTTP calls for AI-HAS frontend.

When USE_MOCK=true (env var), every function returns fake data from
mock_data.py and never touches the network.  Otherwise it calls the
FastAPI backend at BACKEND_URL.
"""

import copy
import os
import time
from typing import Any, Dict, List, Optional

import requests
import streamlit as st

from frontend.mock_data import (
    ACTIONS,
    CHAT_DEFAULT,
    CHAT_REPLIES,
    CONVERSATIONS,
    DEMO_USERS,
    KB_DOCUMENTS,
    MESSAGES,
    METRICS,
    TICKETS,
)

BACKEND_URL: str = os.getenv("BACKEND_URL", "http://localhost:8000")
USE_MOCK: bool = os.getenv("USE_MOCK", "false").lower() == "true"
_TIMEOUT: int = 60  # seconds

# Track next mock conversation id across calls
_mock_conv_counter: Dict[str, int] = {"next": 42}


# ── helpers ────────────────────────────────────────────────────────────────

def _headers() -> Dict[str, str]:
    """Return Authorization header using the token in session state."""
    token = st.session_state.get("token", "")
    return {"Authorization": f"Bearer {token}"}


def _parse_json(resp: requests.Response) -> Any:
    """Safely parse JSON from a response; return None on failure."""
    try:
        return resp.json()
    except (ValueError, requests.exceptions.JSONDecodeError):
        st.error("The server returned an unexpected response. Please try again.")
        return None


def _handle_response(resp: requests.Response, *, is_login: bool = False) -> Any:
    """Check status and return JSON, or show a user-friendly error."""
    if resp.status_code == 401:
        if is_login:
            st.error("Login failed. Please try again.")
            return None
        # Clear session so the user is sent back to login
        for key in ["token", "user"]:
            st.session_state.pop(key, None)
        st.error("Your session has expired. Please log in again.")
        st.stop()
    if resp.status_code == 403:
        st.error("You do not have access to this page.")
        st.stop()
    if resp.status_code in (400, 422):
        st.error("Something was wrong with that request.")
        return None
    if resp.status_code >= 500:
        st.error("The assistant had a problem. Please try again.")
        return None
    return _parse_json(resp)


def _handle_request_error(exc: requests.RequestException) -> None:
    """Show the right friendly message for any request exception."""
    if isinstance(exc, requests.Timeout):
        st.error("The assistant is taking too long. Please try again.")
    elif isinstance(exc, requests.ConnectionError):
        st.error("Cannot reach the AI-HAS server. Is the backend running?")
    else:
        st.error("Cannot reach the AI-HAS server. Is the backend running?")


def _mock_delay() -> None:
    """Simulate a short network delay in mock mode."""
    if os.getenv("_TESTING", "").lower() in ("1", "true"):
        return
    time.sleep(0.5)


# ── Auth ───────────────────────────────────────────────────────────────────

def login(email: str) -> Optional[Dict[str, Any]]:
    """POST /api/auth/login – returns {token, user} or None."""
    if USE_MOCK:
        _mock_delay()
        entry = DEMO_USERS.get(email)
        if entry is None:
            st.error("Login failed. Please try again.")
            return None
        return copy.deepcopy(entry)
    try:
        resp = requests.post(
            f"{BACKEND_URL}/api/auth/login",
            json={"email": email},
            timeout=_TIMEOUT,
        )
        return _handle_response(resp, is_login=True)
    except requests.RequestException as exc:
        _handle_request_error(exc)
        return None


# ── Chat ───────────────────────────────────────────────────────────────────

def send_message(conversation_id: Optional[int], message: str) -> Optional[Dict[str, Any]]:
    """POST /api/chat – send a user message, get the AI reply."""
    if USE_MOCK:
        _mock_delay()
        lower = message.lower()
        reply_data = None
        for keyword, data in CHAT_REPLIES.items():
            if keyword in lower:
                reply_data = copy.deepcopy(data)
                break
        if reply_data is None:
            reply_data = copy.deepcopy(CHAT_DEFAULT)

        # Assign or reuse conversation id
        if conversation_id is None:
            conversation_id = _mock_conv_counter["next"]
            _mock_conv_counter["next"] += 1
        reply_data["conversation_id"] = conversation_id
        return reply_data
    try:
        resp = requests.post(
            f"{BACKEND_URL}/api/chat",
            headers=_headers(),
            json={"conversation_id": conversation_id, "message": message},
            timeout=_TIMEOUT,
        )
        return _handle_response(resp)
    except requests.RequestException as exc:
        _handle_request_error(exc)
        return None


# ── Conversations ──────────────────────────────────────────────────────────

def get_conversations() -> List[Dict[str, Any]]:
    """GET /api/conversations – list current user's conversations."""
    if USE_MOCK:
        _mock_delay()
        return copy.deepcopy(CONVERSATIONS)
    try:
        resp = requests.get(
            f"{BACKEND_URL}/api/conversations",
            headers=_headers(),
            timeout=_TIMEOUT,
        )
        data = _handle_response(resp)
        return data if data else []
    except requests.RequestException as exc:
        _handle_request_error(exc)
        return []


def get_messages(conversation_id: int) -> List[Dict[str, Any]]:
    """GET /api/conversations/{id}/messages – message history."""
    if USE_MOCK:
        _mock_delay()
        return copy.deepcopy(MESSAGES.get(conversation_id, []))
    try:
        resp = requests.get(
            f"{BACKEND_URL}/api/conversations/{conversation_id}/messages",
            headers=_headers(),
            timeout=_TIMEOUT,
        )
        data = _handle_response(resp)
        return data if data else []
    except requests.RequestException as exc:
        _handle_request_error(exc)
        return []


# ── Tickets ────────────────────────────────────────────────────────────────

def get_tickets(
    status: Optional[str] = None,
    priority: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """GET /api/tickets – list tickets (agent/admin)."""
    if USE_MOCK:
        _mock_delay()
        result = copy.deepcopy(TICKETS)
        if status:
            result = [t for t in result if t["status"] == status]
        if priority:
            result = [t for t in result if t["priority"] == priority]
        return result
    try:
        params: Dict[str, str] = {}
        if status:
            params["status"] = status
        if priority:
            params["priority"] = priority
        resp = requests.get(
            f"{BACKEND_URL}/api/tickets",
            headers=_headers(),
            params=params,
            timeout=_TIMEOUT,
        )
        data = _handle_response(resp)
        return data if data else []
    except requests.RequestException as exc:
        _handle_request_error(exc)
        return []


def update_ticket(ticket_id: str, updates: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """PATCH /api/tickets/{id} – update ticket status/assignee."""
    if USE_MOCK:
        _mock_delay()
        for t in TICKETS:
            if t["id"] == ticket_id:
                t.update(updates)
                return copy.deepcopy(t)
        return None
    try:
        resp = requests.patch(
            f"{BACKEND_URL}/api/tickets/{ticket_id}",
            headers=_headers(),
            json=updates,
            timeout=_TIMEOUT,
        )
        return _handle_response(resp)
    except requests.RequestException as exc:
        _handle_request_error(exc)
        return None


# ── Actions ────────────────────────────────────────────────────────────────

def get_actions() -> List[Dict[str, Any]]:
    """GET /api/actions – action audit log."""
    if USE_MOCK:
        _mock_delay()
        return copy.deepcopy(ACTIONS)
    try:
        resp = requests.get(
            f"{BACKEND_URL}/api/actions",
            headers=_headers(),
            timeout=_TIMEOUT,
        )
        data = _handle_response(resp)
        return data if data else []
    except requests.RequestException as exc:
        _handle_request_error(exc)
        return []


# ── Knowledge Base ─────────────────────────────────────────────────────────

def get_kb_documents() -> List[Dict[str, Any]]:
    """GET /api/kb/documents – list indexed SOP documents."""
    if USE_MOCK:
        _mock_delay()
        return copy.deepcopy(KB_DOCUMENTS)
    try:
        resp = requests.get(
            f"{BACKEND_URL}/api/kb/documents",
            headers=_headers(),
            timeout=_TIMEOUT,
        )
        data = _handle_response(resp)
        return data if data else []
    except requests.RequestException as exc:
        _handle_request_error(exc)
        return []


def upload_kb_document(file) -> Optional[Dict[str, Any]]:
    """POST /api/kb/documents – upload an SOP file (multipart)."""
    if USE_MOCK:
        _mock_delay()
        return {"status": "indexed", "document_id": 13}
    try:
        resp = requests.post(
            f"{BACKEND_URL}/api/kb/documents",
            headers=_headers(),
            files={"file": (file.name, file.getvalue(), file.type or "text/plain")},
            timeout=_TIMEOUT,
        )
        return _handle_response(resp)
    except requests.RequestException as exc:
        _handle_request_error(exc)
        return None


def reindex_kb() -> Optional[Dict[str, Any]]:
    """POST /api/kb/reindex – rebuild the vector index."""
    if USE_MOCK:
        _mock_delay()
        return {"status": "reindexed", "documents": 12}
    try:
        resp = requests.post(
            f"{BACKEND_URL}/api/kb/reindex",
            headers=_headers(),
            timeout=_TIMEOUT,
        )
        return _handle_response(resp)
    except requests.RequestException as exc:
        _handle_request_error(exc)
        return None


# ── Metrics ────────────────────────────────────────────────────────────────

def get_metrics() -> Optional[Dict[str, Any]]:
    """GET /api/metrics – dashboard metrics (admin only)."""
    if USE_MOCK:
        _mock_delay()
        return copy.deepcopy(METRICS)
    try:
        resp = requests.get(
            f"{BACKEND_URL}/api/metrics",
            headers=_headers(),
            timeout=_TIMEOUT,
        )
        return _handle_response(resp)
    except requests.RequestException as exc:
        _handle_request_error(exc)
        return None
