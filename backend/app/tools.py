"""Function execution layer: tool schemas (Section 9), LLM routing via app.llm,
the mocked ticket/password-reset handlers, and the webhook sender (Section 10).

All Gemini calls go through app.llm — this module never imports the SDK directly.
"""
import json
import logging
import os
import threading
import urllib.request

from app import db
from app.db import ticket_ref
from app import llm
from app.llm import LLMUnavailable  # re-export so callers stay the same

log = logging.getLogger("aihas.tools")

# --------------------------------------------------------------- prompts (Section 9)
INTENT_PROMPT = (
    "You are an IT helpdesk router. Classify the user message into one of these intents:\n"
    "- ANSWER_QUESTION: Any IT-related question or troubleshooting request. This includes VPN, "
    "wifi/network, password help (how-to, forgotten, policy), email, Outlook, Office 365, Teams, Zoom, "
    "software installation/licensing, hardware issues (printer, laptop, monitor, keyboard, mouse, docking station), "
    "MFA/2FA setup, OneDrive, SharePoint, file access, remote desktop, browser problems, Windows/macOS how-tos, "
    "general IT policy questions, and anything else a corporate helpdesk handles.\n"
    "- PASSWORD_RESET: User explicitly asks to reset/change their password right now (not just asking how).\n"
    "- CREATE_TICKET: User explicitly asks to log/create/raise a support ticket.\n"
    "- ESCALATE: User wants to speak to a human / human agent / live support.\n"
    "- OUT_OF_SCOPE: Clearly non-IT topic (e.g. cooking, sports, math homework). When in doubt, use ANSWER_QUESTION.\n"
    'Reply with JSON only: {"intent": "<INTENT>"}'
)
EXTRACTION_PROMPT = (
    "Extract the parameters needed to perform the requested action. "
    "Do not guess missing values; ask the user for them."
)
ESCALATION_PROMPT = (
    "Summarize this conversation for a human agent in three sentences: "
    "the problem, what was tried, and what remains."
)
VALID_INTENTS = {"ANSWER_QUESTION", "PASSWORD_RESET", "CREATE_TICKET", "ESCALATE", "OUT_OF_SCOPE"}

# --------------------------------------------------------------- tool schemas (Section 9)
# Kept in OpenAI format; app.llm.generate_with_tools converts them to Gemini.
TOOLS = [
    {"type": "function", "function": {
        "name": "create_ticket",
        "description": "Create a support ticket for an issue the assistant cannot solve.",
        "parameters": {"type": "object", "properties": {
            "category": {"type": "string", "enum": ["VPN", "Access", "Hardware", "Software", "Other"]},
            "priority": {"type": "string", "enum": ["low", "medium", "high"]},
            "summary": {"type": "string"}},
            "required": ["category", "priority", "summary"]}}},
    {"type": "function", "function": {
        "name": "reset_password",
        "description": "Start a password reset for the logged-in user only.",
        "parameters": {"type": "object", "properties": {}, "required": []}}},
    {"type": "function", "function": {
        "name": "escalate_to_human",
        "description": "Escalate the conversation to a human support agent.",
        "parameters": {"type": "object", "properties": {
            "reason": {"type": "string"}}, "required": ["reason"]}}},
]
_SCHEMAS = {t["function"]["name"]: t["function"]["parameters"] for t in TOOLS}


class ToolArgumentError(Exception):
    """Model-supplied arguments did not match the tool schema."""


# --------------------------------------------------------------- LLM calls
def classify_intent(text: str) -> str:
    """Temperature 0, JSON only. Anything unparseable becomes ESCALATE."""
    try:
        data = llm.generate_json(INTENT_PROMPT, text)
        intent = data.get("intent", "ESCALATE")
    except Exception:
        return "ESCALATE"
    return intent if intent in VALID_INTENTS else "ESCALATE"


def extract_tool_call(history: list, tool_name: str):
    """Ask the model to fill a tool's arguments from the conversation.

    Returns (args, None) on a tool call, or (None, text) when the model is
    asking the user for missing details.

    history is a list of {role, content} dicts. Roles may be 'user' or
    'assistant' — app.llm converts 'assistant' to 'model' automatically.
    """
    tool = next(t for t in TOOLS if t["function"]["name"] == tool_name)
    result = llm.generate_with_tools(
        system_prompt=EXTRACTION_PROMPT,
        messages=history,
        tools=[tool],
    )
    if result["tool_calls"]:
        tc = result["tool_calls"][0]
        # Gemini already returns args as a dict (no json.loads needed)
        return tc["args"], None
    return None, (result["text"] or "Could you give me a few more details about the problem?")


def summarize_for_agent(messages: list) -> str:
    """Three-sentence handoff summary. Never blocks an escalation if the LLM is down."""
    transcript = "\n".join(f"{m['sender']}: {m['content_redacted']}" for m in messages)
    try:
        return llm.generate_text(ESCALATION_PROMPT, transcript, temperature=0.2).strip()
    except Exception:
        return "Summary unavailable (LLM error). See the conversation history."


# --------------------------------------------------------------- webhook (W1, W2, W3)
def send_webhook(payload: dict) -> None:
    """Fire-and-forget POST to WEBHOOK_URL. With no URL set it only logs
    (that is the mock). Never raises, never delays the chat reply."""
    url = os.getenv("WEBHOOK_URL", "").strip()
    if not url:
        log.info("webhook (no WEBHOOK_URL, logged only): %s", json.dumps(payload))
        return

    def _post():
        try:
            req = urllib.request.Request(
                url, data=json.dumps(payload).encode(),
                headers={"Content-Type": "application/json"}, method="POST")
            urllib.request.urlopen(req, timeout=5).close()
        except Exception as exc:
            log.warning("webhook delivery failed: %s", exc)

    threading.Thread(target=_post, daemon=True).start()


# --------------------------------------------------------------- argument validation
def validate_args(name: str, args: dict) -> dict:
    schema = _SCHEMAS.get(name)
    if schema is None:
        raise ToolArgumentError(f"unknown tool: {name}")
    props = schema["properties"]
    clean = {}
    for key in schema["required"]:
        if key not in args or not str(args[key]).strip():
            raise ToolArgumentError(f"missing argument: {key}")
    for key, value in args.items():
        if key not in props:
            continue  # drop anything the schema does not define (e.g. a user id)
        if not isinstance(value, str):
            raise ToolArgumentError(f"{key} must be a string")
        if "enum" in props[key] and value not in props[key]["enum"]:
            raise ToolArgumentError(f"{key} must be one of {props[key]['enum']}")
        clean[key] = value.strip()
    return clean


# --------------------------------------------------------------- handlers (mocked systems)
def _ticket_payload(event, ticket, user, summary, conversation_summary) -> dict:
    return {
        "event": event,
        "ticket_id": ticket["ticket_id"],
        "user": {"id": user["id"], "name": user["name"]},
        "category": ticket["category"],
        "priority": ticket["priority"],
        "summary": summary,
        "conversation_summary": conversation_summary,
        "created_at": ticket["created_at"],
    }


def _create_ticket(conn, redact, user, conversation_id, category, priority, summary,
                   conversation_summary, event, action_type, reason=None) -> dict:
    summary = redact(summary)
    conversation_summary = redact(conversation_summary)
    ticket = db.insert_ticket(conn, conversation_id, category, priority, summary=summary)
    params = {"category": category, "priority": priority, "summary": summary}
    if reason is not None:
        params = {"reason": redact(reason)}
    db.log_action(conn, user["id"], action_type, params, {"ticket_id": ticket["ticket_id"]})
    send_webhook(_ticket_payload(event, ticket, user, summary, conversation_summary))
    return ticket


def execute_tool(conn, redact, user: dict, conversation_id: int, name: str, args: dict,
                 conversation_summary: str = "") -> dict:
    """Run one approved function. The acting user always comes from the
    authenticated session (`user`), never from the model's arguments.
    `redact` is Member 1's redact_pii, applied to any free text stored or sent out."""
    args = validate_args(name, args)

    if name == "create_ticket":
        ticket = _create_ticket(conn, redact, user, conversation_id, args["category"],
                                args["priority"], args["summary"], conversation_summary,
                                "ticket.created", "create_ticket")
        db.set_conversation_status(conn, conversation_id, "open")
        return {"ticket": ticket,
                "message": f"Ticket {ticket['ticket_id']} created. Support will contact you."}

    if name == "escalate_to_human":
        ticket = _create_ticket(conn, redact, user, conversation_id, "Other", "high",
                                args["reason"], conversation_summary,
                                "ticket.escalated", "escalate_to_human", reason=args["reason"])
        db.set_conversation_status(conn, conversation_id, "escalated")
        return {"ticket": ticket, "escalated": True,
                "message": (f"I've escalated this to a human agent. Ticket {ticket['ticket_id']} was "
                            "created with a summary of our conversation. Support will contact you.")}

    if name == "reset_password":
        result = {"status": "reset_started", "simulated": True}
        db.log_action(conn, user["id"], "reset_password", {}, result)
        send_webhook({"event": "password.reset", "user": {"id": user["id"], "name": user["name"]},
                      "created_at": db.now_iso()})
        db.set_conversation_status(conn, conversation_id, "resolved", keep_escalated=True)
        return {"result": result,
                "message": ("I've started a password reset for your account. Follow the instructions "
                            "you receive to choose a new password. For your security, never type your "
                            "password into this chat.")}

    raise ToolArgumentError(f"unknown tool: {name}")
