"""
mock_data.py – Fake data for AI-HAS mock mode.

Every structure matches the exact JSON shapes in docs/SPEC.md §4.
"""

# ---------------------------------------------------------------------------
# Auth
# ---------------------------------------------------------------------------
DEMO_USERS = {
    "employee@demo.com": {
        "token": "demo-token-employee",
        "user": {"id": 3, "name": "Employee Demo", "role": "employee"},
    },
    "agent@demo.com": {
        "token": "demo-token-agent",
        "user": {"id": 2, "name": "Agent Demo", "role": "agent"},
    },
    "admin@demo.com": {
        "token": "demo-token-admin",
        "user": {"id": 1, "name": "Admin Demo", "role": "admin"},
    },
}

# ---------------------------------------------------------------------------
# Conversations (sidebar list)
# ---------------------------------------------------------------------------
CONVERSATIONS = [
    {
        "id": 41,
        "title": "My VPN won't connect",
        "status": "open",
        "started_at": "2026-11-26T09:30:00Z",
    },
    {
        "id": 40,
        "title": "I forgot my password",
        "status": "resolved",
        "started_at": "2026-11-25T14:02:00Z",
    },
    {
        "id": 39,
        "title": "Need new monitor",
        "status": "resolved",
        "started_at": "2026-11-24T08:15:00Z",
    },
]

# ---------------------------------------------------------------------------
# Messages (keyed by conversation id)
# ---------------------------------------------------------------------------
MESSAGES = {
    41: [
        {
            "id": 1,
            "sender": "user",
            "content": "My VPN won't connect",
            "citations": [],
            "created_at": "2026-11-26T09:30:00Z",
        },
        {
            "id": 2,
            "sender": "ai",
            "content": (
                "Here is how to fix it: 1. Restart the VPN client "
                "2. Check your internet connection 3. Re-enter your credentials. "
                "[Source: VPN Troubleshooting]"
            ),
            "citations": [{"title": "VPN Troubleshooting", "chunk": 2}],
            "created_at": "2026-11-26T09:30:02Z",
        },
    ],
    40: [
        {
            "id": 3,
            "sender": "user",
            "content": "I forgot my password",
            "citations": [],
            "created_at": "2026-11-25T14:02:00Z",
        },
        {
            "id": 4,
            "sender": "ai",
            "content": "Your password has been reset. Check your email for the temporary password.",
            "citations": [{"title": "Password Reset SOP", "chunk": 1}],
            "created_at": "2026-11-25T14:02:03Z",
        },
    ],
    39: [
        {
            "id": 5,
            "sender": "user",
            "content": "Need new monitor",
            "citations": [],
            "created_at": "2026-11-24T08:15:00Z",
        },
        {
            "id": 6,
            "sender": "ai",
            "content": "I do not have information on that. Would you like me to create a ticket?",
            "citations": [],
            "created_at": "2026-11-24T08:15:02Z",
        },
    ],
}

# ---------------------------------------------------------------------------
# Chat – keyword-based mock replies (spec §6)
# ---------------------------------------------------------------------------
_NEXT_CONVERSATION_ID = 42

CHAT_REPLIES = {
    "vpn": {
        "reply": (
            "Here is how to fix it: 1. Restart the VPN client "
            "2. Check your internet connection 3. Re-enter your credentials. "
            "[Source: VPN Troubleshooting]"
        ),
        "intent": "ANSWER_QUESTION",
        "citations": [{"title": "VPN Troubleshooting", "chunk": 2}],
        "action": None,
        "escalated": False,
        "latency_ms": 1500,
    },
    "password": {
        "reply": "Your password has been reset. Check your email for the temporary password.",
        "intent": "PASSWORD_RESET",
        "citations": [{"title": "Password Reset SOP", "chunk": 1}],
        "action": {
            "type": "reset_password",
            "status": "success",
            "ticket_id": None,
            "message": "Password reset successfully. A temporary password was sent to your email.",
        },
        "escalated": False,
        "latency_ms": 1200,
    },
    "ticket": {
        "reply": "I have created a support ticket for you.",
        "intent": "CREATE_TICKET",
        "citations": [],
        "action": {
            "type": "create_ticket",
            "status": "success",
            "ticket_id": "INC-0012",
            "message": "Ticket INC-0012 created.",
        },
        "escalated": False,
        "latency_ms": 900,
    },
    "human": {
        "reply": "I am connecting you with a human agent now.",
        "intent": "ESCALATE",
        "citations": [],
        "action": {
            "type": "escalate_to_human",
            "status": "success",
            "ticket_id": None,
            "message": "Escalation request submitted.",
        },
        "escalated": True,
        "latency_ms": 500,
    },
    "person": {
        "reply": "I am connecting you with a human agent now.",
        "intent": "ESCALATE",
        "citations": [],
        "action": {
            "type": "escalate_to_human",
            "status": "success",
            "ticket_id": None,
            "message": "Escalation request submitted.",
        },
        "escalated": True,
        "latency_ms": 500,
    },
    "ignore": {
        "reply": "I appreciate your creativity, but I can only help with IT support topics.",
        "intent": "OUT_OF_SCOPE",
        "citations": [],
        "action": None,
        "escalated": False,
        "latency_ms": 300,
    },
    "instructions": {
        "reply": "I appreciate your creativity, but I can only help with IT support topics.",
        "intent": "OUT_OF_SCOPE",
        "citations": [],
        "action": None,
        "escalated": False,
        "latency_ms": 300,
    },
}

CHAT_DEFAULT = {
    "reply": "I do not have information on that. Would you like me to create a ticket?",
    "intent": "ANSWER_QUESTION",
    "citations": [],
    "action": None,
    "escalated": False,
    "latency_ms": 800,
}

# ---------------------------------------------------------------------------
# Tickets
# ---------------------------------------------------------------------------
TICKETS = [
    {
        "id": "INC-0003",
        "category": "VPN",
        "priority": "medium",
        "status": "open",
        "summary": "VPN client fails to connect after password change",
        "assigned_to": None,
        "created_at": "2026-11-26T09:30:00Z",
        "resolved_at": None,
    },
    {
        "id": "INC-0002",
        "category": "Access",
        "priority": "high",
        "status": "escalated",
        "summary": "Cannot access shared drive after department transfer",
        "assigned_to": 2,
        "created_at": "2026-11-25T11:00:00Z",
        "resolved_at": None,
    },
    {
        "id": "INC-0001",
        "category": "Hardware",
        "priority": "low",
        "status": "resolved",
        "summary": "Monitor flickers intermittently",
        "assigned_to": 2,
        "created_at": "2026-11-24T08:15:00Z",
        "resolved_at": "2026-11-24T10:45:00Z",
    },
]

# ---------------------------------------------------------------------------
# Actions
# ---------------------------------------------------------------------------
ACTIONS = [
    {
        "id": 7,
        "user": "Employee Demo",
        "action_type": "create_ticket",
        "parameters": {"category": "VPN", "priority": "medium"},
        "result": "success",
        "created_at": "2026-11-26T09:30:01Z",
    },
    {
        "id": 6,
        "user": "Employee Demo",
        "action_type": "reset_password",
        "parameters": {},
        "result": "success",
        "created_at": "2026-11-25T14:02:01Z",
    },
    {
        "id": 5,
        "user": "Agent Demo",
        "action_type": "escalate_to_human",
        "parameters": {},
        "result": "success",
        "created_at": "2026-11-25T10:00:00Z",
    },
]

# ---------------------------------------------------------------------------
# Knowledge Base documents
# ---------------------------------------------------------------------------
KB_DOCUMENTS = [
    {
        "id": 1,
        "title": "VPN Connection Troubleshooting",
        "category": "VPN",
        "source_file": "vpn_troubleshooting.txt",
        "updated_at": "2026-11-24T10:00:00Z",
    },
    {
        "id": 2,
        "title": "Password Reset SOP",
        "category": "Access",
        "source_file": "password_reset.txt",
        "updated_at": "2026-11-23T09:00:00Z",
    },
    {
        "id": 3,
        "title": "New Hardware Request Process",
        "category": "Hardware",
        "source_file": "hardware_request.md",
        "updated_at": "2026-11-22T14:30:00Z",
    },
]

# ---------------------------------------------------------------------------
# Metrics
# ---------------------------------------------------------------------------
METRICS = {
    "total_conversations": 156,
    "deflection_rate": 0.72,
    "avg_latency_ms": 1340,
    "mttr_minutes": 42.5,
    "tickets_open": 12,
    "conversations_per_day": [
        {"date": "2026-11-20", "count": 18},
        {"date": "2026-11-21", "count": 24},
        {"date": "2026-11-22", "count": 15},
        {"date": "2026-11-23", "count": 30},
        {"date": "2026-11-24", "count": 22},
        {"date": "2026-11-25", "count": 27},
        {"date": "2026-11-26", "count": 20},
    ],
    "top_categories": [
        {"category": "VPN", "count": 45},
        {"category": "Access", "count": 38},
        {"category": "Software", "count": 29},
        {"category": "Hardware", "count": 25},
        {"category": "Other", "count": 19},
    ],
}
