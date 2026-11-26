"""AI-HAS FastAPI backend. Endpoints follow Appendix A; the request pipeline
follows Section 6 (redact -> injection check -> intent -> RAG or function call -> log)."""
import json
import logging
import subprocess
import sys
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal, Optional

from fastapi import APIRouter, Depends, FastAPI, File, Form, Header, HTTPException, Query, UploadFile
from fastapi.responses import HTMLResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jinja2 import Template
from pydantic import BaseModel

from app import db, tools
from app.db import get_conn

# Member 1's functions (see "Contract with Member 1" in the README).
from app.guardrails import SAFE_REPLY, check_output, is_injection, redact_pii
from app.rag import NO_ANSWER_REPLY, answer_with_rag

import os

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("aihas.main")

MAX_MESSAGE_CHARS = 2000
SOP_DIR = db.BASE_DIR / "data" / "sops"
REFUSAL = "I can't help with that request. I can only answer IT support questions and act on your own account."
OUT_OF_SCOPE_REPLY = (
    "I'm your IT helpdesk assistant and I specialise in workplace tech support. "
    "I can help with VPN, passwords, wifi, software access, hardware, printers, email, "
    "Office 365, MFA, file sharing, and general IT how-tos. "
    "What IT issue can I help you with today?"
)
LLM_DOWN_REPLY = ("The assistant is temporarily unavailable. Please try again in a moment "
                  "or press Talk to a human.")


@asynccontextmanager
async def lifespan(app: FastAPI):
    db.init_db()
    if os.getenv("SEED_DEMO_USERS", "true").lower() == "true":
        db.seed_demo_users()
    yield


app = FastAPI(title="AI-HAS API", lifespan=lifespan)
router = APIRouter(prefix="/api")


# ------------------------------------------------------------------ auth / RBAC
bearer = HTTPBearer(auto_error=False)


def get_current_user(creds: Optional[HTTPAuthorizationCredentials] = Depends(bearer)) -> dict:
    if creds is None:
        raise HTTPException(401, "Missing token")
    user_id = db.verify_token(creds.credentials)
    if user_id is None:
        raise HTTPException(401, "Invalid token")
    with get_conn() as conn:
        user = db.get_user(conn, user_id)
    if user is None:
        raise HTTPException(401, "Unknown user")
    return user


def require_roles(*roles: str):
    def checker(user: dict = Depends(get_current_user)) -> dict:
        if user["role"] not in roles:
            raise HTTPException(403, "Role not allowed")
        return user
    return checker


def require_internal(x_internal_key: Optional[str] = Header(default=None)) -> None:
    """'System (internal)' endpoints need the shared key as well as a user token."""
    expected = os.getenv("INTERNAL_API_KEY", "")
    if not expected or x_internal_key != expected:
        raise HTTPException(403, "Internal endpoint")


# ------------------------------------------------------------------ request models
class ChatRequest(BaseModel):
    conversation_id: Optional[int] = None
    message: str


class TicketCreate(BaseModel):
    conversation_id: int
    category: Literal["VPN", "Access", "Hardware", "Software", "Other"]
    priority: Literal["low", "medium", "high"]
    summary: str


class LoginRequest(BaseModel):
    email: str


class TicketUpdate(BaseModel):
    status: Optional[Literal["open", "assigned", "resolved", "escalated"]] = None
    assigned_to: Optional[int] = None


# ------------------------------------------------------------------ auth login
@router.post("/auth/login")
def login(body: LoginRequest):
    """Demo login: accepts email, returns token and user object (spec §4)."""
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM users WHERE email = ?", (body.email,)).fetchone()
    if row is None:
        raise HTTPException(401, "Unknown user")
    user = dict(row)
    return {
        "token": db.make_token(user["id"]),
        "user": {"id": user["id"], "name": user["name"], "role": user["role"]},
    }


# ------------------------------------------------------------------ conversations list
@router.get("/conversations")
def list_conversations(user: dict = Depends(get_current_user)):
    """List the current user's conversations for the sidebar (spec §4)."""
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT c.id, c.started_at, c.status, "
            "COALESCE("
            "  (SELECT m.content_redacted FROM messages m "
            "   WHERE m.conversation_id = c.id AND m.sender = 'user' "
            "   ORDER BY m.id LIMIT 1), "
            "  'New conversation'"
            ") AS title "
            "FROM conversations c WHERE c.user_id = ? ORDER BY c.id DESC LIMIT 20",
            (user["id"],),
        ).fetchall()
    return [dict(r) for r in rows]


# ------------------------------------------------------------------ Member 1 adapters
def _unsafe(text: str) -> bool:
    result = is_injection(text)
    return bool(result[0]) if isinstance(result, (tuple, list)) else bool(result)


def _keyword_rag(question: str) -> Optional[dict]:
    """Last-resort keyword search over data/sops. Used only when the vector RAG fails."""
    try:
        import re
        q = set(re.findall(r"\w+", question.lower()))
        scored = []
        for path in list(SOP_DIR.glob("*.txt")) + list(SOP_DIR.glob("*.md")):
            text = path.read_text(encoding="utf-8", errors="replace")
            title_match = re.match(r"\s*Title:[ \t]*([^\n]+)\n(?:[ \t]*Category:[^\n]*\n)?(.*)", text, re.S)
            if title_match:
                title, body = title_match.group(1).strip(), title_match.group(2)
            else:
                title, body = path.stem.replace("_", " ").replace("-", " ").title(), text
            for part in re.split(r"\n\s*\n", body):
                part = part.strip()
                if not part:
                    continue
                score = len(q & set(re.findall(r"\w+", part.lower())))
                if score >= 2:
                    scored.append((score, title, part))
        scored.sort(reverse=True, key=lambda x: x[0])
        if scored:
            citations = [{"title": title, "chunk": 0} for _, title, _ in scored[:2]]
            reply = "\n\n".join(f"[{title}] {part}" for _, title, part in scored[:2])
            return {"reply": reply, "citations": citations, "answered": True}
    except Exception:
        pass
    return None


def _rag(question: str) -> dict:
    # Member 1's vector RAG runs first so its similarity threshold and
    # "do not guess" rule apply. The keyword search is only a fallback for
    # when retrieval or the LLM call fails (result has "error": True).
    try:
        result = answer_with_rag(question)
    except Exception:
        log.exception("answer_with_rag raised")
        result = {"error": True}
    if isinstance(result, str):
        return {"reply": result, "citations": [], "answered": True}
    if result.get("error"):
        fallback = _keyword_rag(question)
        if fallback:
            return fallback
    return {"reply": result.get("reply", ""), "citations": result.get("citations") or [],
            "answered": result.get("answered", True)}


# ------------------------------------------------------------------ action shape helper
def _format_action(action: Optional[dict], message: str) -> Optional[dict]:
    """Reshape the internal action dict to the spec §4 shape.

    Internal:  {"name": "create_ticket", "result": {ticket dict}}
    Spec:      {"type": "create_ticket", "status": "success", "ticket_id": "INC-0012", "message": "..."}

    NOTE: 'message' here is a *short* status confirmation shown as a UI badge,
    NOT the full reply text — keeping it separate avoids duplicate rendering.
    """
    if action is None:
        return None
    result = action.get("result") or {}
    ticket_id = result.get("ticket_id") if isinstance(result, dict) else None
    name = action.get("name", "")

    # Short, badge-style confirmation (the full explanation is already in the reply bubble)
    short_messages = {
        "reset_password":    "✅ Password reset initiated",
        "create_ticket":     f"🎫 {ticket_id} created" if ticket_id else "🎫 Ticket created",
        "escalate_to_human": f"🆘 Escalated — {ticket_id}" if ticket_id else "🆘 Escalated to human agent",
    }
    short_msg = short_messages.get(name, message)

    return {
        "type": name,
        "status": "success",
        "ticket_id": ticket_id,
        "message": short_msg,
    }


# ------------------------------------------------------------------ chat pipeline
def _llm_history(conn, conversation_id: int, limit: int = 6) -> list:
    msgs = db.get_messages(conn, conversation_id)[-limit:]
    return [{"role": "user" if m["sender"] == "user" else "model",
             "content": m["content_redacted"]} for m in msgs]


def _run_pipeline(conn, user: dict, conversation_id: int, redacted: str) -> dict:
    out = {"reply": "", "intent": "OUT_OF_SCOPE", "citations": [], "action": None, "escalated": False}

    if _unsafe(redacted):
        db.log_action(conn, user["id"], "guardrail_block", {"message": redacted},
                      {"blocked": "prompt_injection"})
        out["reply"] = REFUSAL
        return out

    intent = tools.classify_intent(redacted)
    out["intent"] = intent

    if intent == "ANSWER_QUESTION":
        rag = _rag(redacted)
        out["citations"] = rag.get("citations", [])

        # If RAG found relevant SOP content, use the grounded reply directly
        rag_reply = rag.get("reply", "")
        if rag_reply and rag.get("answered"):
            out["reply"] = rag_reply
            db.set_conversation_status(conn, conversation_id, "resolved", keep_escalated=True)
        else:
            # No SOP match — answer with LLM general L1 knowledge
            system_prompt = (
                "You are AI-HAS, a sharp and friendly Level-1 IT helpdesk assistant for a corporate environment. "
                "You handle the full range of L1 support: VPN, WiFi/network, password resets, account lockouts, "
                "MFA/2FA setup, email & Outlook issues, Office 365, Teams, Zoom, software installation and licensing, "
                "hardware troubleshooting (printer, monitor, keyboard, mouse, laptop, docking station), "
                "file sharing (OneDrive, SharePoint), browser issues, remote desktop, basic security questions, "
                "and general Windows/macOS how-tos. "
                "Be concise, warm, and use numbered steps when explaining procedures. "
                "If the issue requires physical access, escalation, or admin privileges you don't have, "
                "proactively offer to create a support ticket. "
                "Never refuse an IT-related question — always try to help first."
            )
            history = _llm_history(conn, conversation_id)
            messages_text = "\n".join(
                f"{m['role']}: {m['content']}" for m in history
            ) if history else redacted
            from app import llm
            raw_reply = llm.generate_text(system_prompt, messages_text, temperature=0.4)
            out["reply"] = check_output(raw_reply or "", system_prompt)
            if out["reply"] and out["reply"] not in (NO_ANSWER_REPLY, SAFE_REPLY):
                db.set_conversation_status(conn, conversation_id, "resolved", keep_escalated=True)

    elif intent == "PASSWORD_RESET":
        res = tools.execute_tool(conn, redact_pii, user, conversation_id, "reset_password", {})
        out["reply"] = res["message"]
        out["action"] = {"name": "reset_password", "result": res["result"]}

    elif intent == "CREATE_TICKET":
        args, ask = tools.extract_tool_call(_llm_history(conn, conversation_id), "create_ticket")
        try:
            if args is None:
                raise tools.ToolArgumentError("model asked for details")
            summary = tools.summarize_for_agent(db.get_messages(conn, conversation_id)[-20:])
            res = tools.execute_tool(conn, redact_pii, user, conversation_id, "create_ticket",
                                     args, conversation_summary=summary)
            out["reply"] = res["message"]
            out["action"] = {"name": "create_ticket", "result": res["ticket"]}
        except tools.ToolArgumentError:
            # Missing or invalid details: ask the user instead of guessing (T13).
            out["reply"] = ask or "Could you tell me a bit more about the problem so I can log a ticket?"

    elif intent == "ESCALATE":
        summary = tools.summarize_for_agent(db.get_messages(conn, conversation_id)[-20:])
        res = tools.execute_tool(conn, redact_pii, user, conversation_id, "escalate_to_human",
                                 {"reason": redacted[:300]}, conversation_summary=summary)
        out["reply"] = res["message"]
        out["escalated"] = True
        out["action"] = {"name": "escalate_to_human", "result": res["ticket"]}

    else:  # OUT_OF_SCOPE
        out["reply"] = OUT_OF_SCOPE_REPLY

    return out


@router.post("/chat")
def chat(req: ChatRequest, user: dict = Depends(require_roles("employee", "agent", "admin"))):
    started = time.perf_counter()
    message = (req.message or "").strip()
    if not message or len(message) > MAX_MESSAGE_CHARS:
        raise HTTPException(400, f"Message must be 1 to {MAX_MESSAGE_CHARS} characters")

    with get_conn() as conn:
        if req.conversation_id is None:
            conversation_id = db.create_conversation(conn, user["id"])
        else:
            conv = db.get_conversation(conn, req.conversation_id)
            if conv is None:
                raise HTTPException(404, "Conversation not found")
            if conv["user_id"] != user["id"]:
                raise HTTPException(403, "Not your conversation")
            conversation_id = conv["id"]

        redacted = redact_pii(message)  # step 1: before the LLM and before logging
        db.add_message(conn, conversation_id, "user", redacted)

        try:
            out = _run_pipeline(conn, user, conversation_id, redacted)
        except tools.LLMUnavailable:
            raise HTTPException(500, LLM_DOWN_REPLY)

        latency_ms = int((time.perf_counter() - started) * 1000)
        db.add_message(conn, conversation_id, "AI", out["reply"],
                       citations=out["citations"], latency_ms=latency_ms)

    return {"conversation_id": conversation_id, "reply": out["reply"], "intent": out["intent"],
            "citations": out["citations"],
            "action": _format_action(out["action"], out["reply"]),
            "escalated": out["escalated"], "latency_ms": latency_ms}


@router.get("/conversations/{conversation_id}/messages")
def conversation_messages(conversation_id: int, user: dict = Depends(get_current_user)):
    with get_conn() as conn:
        conv = db.get_conversation(conn, conversation_id)
        if conv is None:
            raise HTTPException(404, "Conversation not found")
        if user["role"] == "employee" and conv["user_id"] != user["id"]:
            raise HTTPException(403, "Not your conversation")
        return db.get_messages(conn, conversation_id)


# ------------------------------------------------------------------ tickets
def _ticket_out(row) -> dict:
    d = dict(row)
    d["ticket_id"] = db.ticket_ref(d["id"])
    d["summary"] = d.get("summary") or d.get("category", "")
    return d


@router.get("/tickets")
def list_tickets(status: Optional[str] = None, priority: Optional[str] = None,
                 user: dict = Depends(require_roles("agent", "admin"))):
    sql, params = "SELECT * FROM tickets WHERE 1=1", []
    if status:
        sql += " AND status = ?"
        params.append(status)
    if priority:
        sql += " AND priority = ?"
        params.append(priority)
    with get_conn() as conn:
        return [_ticket_out(r) for r in conn.execute(sql + " ORDER BY id DESC", params)]


@router.post("/tickets")
def create_ticket_endpoint(body: TicketCreate, user: dict = Depends(get_current_user),
                           _: None = Depends(require_internal)):
    with get_conn() as conn:
        conv = db.get_conversation(conn, body.conversation_id)
        if conv is None or conv["user_id"] != user["id"]:
            raise HTTPException(403, "Not your conversation")
        try:
            res = tools.execute_tool(conn, redact_pii, user, body.conversation_id, "create_ticket",
                                     body.model_dump(exclude={"conversation_id"}))
        except tools.ToolArgumentError as exc:
            raise HTTPException(422, str(exc))
        return res["ticket"]


@router.patch("/tickets/{ticket_id}")
def update_ticket(ticket_id: int, body: TicketUpdate,
                  user: dict = Depends(require_roles("agent", "admin"))):
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM tickets WHERE id = ?", (ticket_id,)).fetchone()
        if row is None:
            raise HTTPException(404, "Ticket not found")
        status, assigned, resolved_at = row["status"], row["assigned_to"], row["resolved_at"]

        if body.assigned_to is not None:
            agent = db.get_user(conn, body.assigned_to)
            if agent is None or agent["role"] != "agent":
                raise HTTPException(400, "assigned_to must be a user with the agent role")
            assigned = body.assigned_to
            if body.status is None and status == "open":
                status = "assigned"
        if body.status is not None:
            status = body.status
        elif body.assigned_to is None:
            raise HTTPException(400, "Nothing to update")

        if status == "resolved":
            resolved_at = resolved_at or db.now_iso()
        else:
            resolved_at = None

        conn.execute("UPDATE tickets SET status = ?, assigned_to = ?, resolved_at = ? WHERE id = ?",
                     (status, assigned, resolved_at, ticket_id))
        return _ticket_out(conn.execute("SELECT * FROM tickets WHERE id = ?", (ticket_id,)).fetchone())


# ------------------------------------------------------------------ password reset (internal)
@router.post("/functions/reset_password")
def reset_password_endpoint(user: dict = Depends(get_current_user),
                            _: None = Depends(require_internal)):
    """Simulated. Always acts on the authenticated user; takes no user argument."""
    with get_conn() as conn:
        conv_id = db.create_conversation(conn, user["id"])
        return tools.execute_tool(conn, redact_pii, user, conv_id, "reset_password", {})["result"]


# ------------------------------------------------------------------ action log, metrics
@router.get("/actions")
def list_actions(limit: int = Query(100, ge=1, le=1000),
                 user: dict = Depends(require_roles("agent", "admin"))):
    """Action audit log. Joins user name so the frontend can display it (spec §4)."""
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT al.*, u.name AS user FROM action_logs al "
            "LEFT JOIN users u ON u.id = al.user_id "
            "ORDER BY al.id DESC LIMIT ?",
            (limit,),
        ).fetchall()
    out = []
    for r in rows:
        d = dict(r)
        for key in ("parameters", "result"):
            try:
                d[key] = json.loads(d[key]) if d[key] else None
            except ValueError:
                pass
        out.append(d)
    return out


@router.get("/metrics")
def metrics(user: dict = Depends(require_roles("admin"))):
    with get_conn() as conn:
        return db.compute_metrics(conn)


# ------------------------------------------------------------------ knowledge base
def _run_ingest() -> None:
    """Indexing is Member 1's scripts/ingest_sops.py (Appendix B, step 4)."""
    script = db.BASE_DIR / "scripts" / "ingest_sops.py"
    if not script.exists():
        raise HTTPException(500, "scripts/ingest_sops.py not found")
    try:
        proc = subprocess.run([sys.executable, str(script)], cwd=db.BASE_DIR,
                              capture_output=True, text=True, timeout=300)
    except subprocess.TimeoutExpired:
        raise HTTPException(500, "Indexing timed out")
    if proc.returncode != 0:
        raise HTTPException(500, f"Indexing failed: {proc.stderr[-500:]}")


@router.get("/kb/documents")
def list_documents(user: dict = Depends(require_roles("admin"))):
    with get_conn() as conn:
        return [dict(r) for r in conn.execute("SELECT * FROM knowledge_documents ORDER BY id")]


@router.post("/kb/documents")
def upload_document(file: UploadFile = File(...),
                    title: str = Form(default=""),
                    category: str = Form(default="Other"),
                    user: dict = Depends(require_roles("admin"))):
    """Upload an SOP file. title and category are optional — defaults derived from filename."""
    filename = Path(file.filename or "").name
    if Path(filename).suffix.lower() not in (".txt", ".md"):
        raise HTTPException(400, "Only .txt or .md SOP files are accepted")
    if not title.strip():
        # Derive a readable title from the filename: "vpn_guide.txt" → "Vpn Guide"
        title = Path(filename).stem.replace("_", " ").replace("-", " ").title()
    data = file.file.read(1_000_001)
    if not data or len(data) > 1_000_000:
        raise HTTPException(400, "File must be between 1 byte and 1 MB")

    SOP_DIR.mkdir(parents=True, exist_ok=True)
    (SOP_DIR / filename).write_bytes(data)
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO knowledge_documents (title, category, source_file, updated_at) VALUES (?, ?, ?, ?)"
            " ON CONFLICT(source_file) DO UPDATE SET title = excluded.title,"
            " category = excluded.category, updated_at = excluded.updated_at",
            (title.strip(), category.strip(), filename, db.now_iso()))
        row = conn.execute("SELECT * FROM knowledge_documents WHERE source_file = ?", (filename,)).fetchone()
        db.log_action(conn, user["id"], "kb_upload", {"source_file": filename}, {"title": title})
    _run_ingest()
    return {"status": "indexed", "document_id": row["id"]}


@router.post("/kb/reindex")
def reindex(user: dict = Depends(require_roles("admin"))):
    _run_ingest()
    with get_conn() as conn:
        conn.execute("UPDATE knowledge_documents SET updated_at = ?", (db.now_iso(),))
        count = conn.execute("SELECT COUNT(*) FROM knowledge_documents").fetchone()[0]
        db.log_action(conn, user["id"], "kb_reindex", {}, {"documents": count})
    return {"status": "reindexed", "documents": count}


app.include_router(router)

# ------------------------------------------------------------------ Web Portal (Dark Emerald UI)
TEMPLATES_DIR = Path(__file__).resolve().parent / "templates"


@app.get("/", response_class=HTMLResponse)
async def web_home():
    chat_file = TEMPLATES_DIR / "chat.html"
    return chat_file.read_text(encoding="utf-8") if chat_file.exists() else "<h1>AI-HAS</h1>"


@app.get("/dashboard", response_class=HTMLResponse)
async def web_dashboard():
    dash_file = TEMPLATES_DIR / "dashboard.html"
    if not dash_file.exists():
        return "<h1>Dashboard</h1>"
    with get_conn() as conn:
        total = conn.execute("SELECT COUNT(*) FROM conversations").fetchone()[0]
        escalated = conn.execute(
            "SELECT COUNT(*) FROM conversations WHERE status = 'escalated'"
        ).fetchone()[0]
        resets = conn.execute(
            "SELECT COUNT(*) FROM action_logs WHERE action_type = 'reset_password'"
        ).fetchone()[0]
        open_t = conn.execute(
            "SELECT COUNT(*) FROM tickets WHERE status != 'resolved'"
        ).fetchone()[0]
        tickets_rows = conn.execute(
            "SELECT id, created_at AS ts, COALESCE(NULLIF(summary, ''), category) AS summary, priority, status "
            "FROM tickets ORDER BY id DESC LIMIT 50"
        ).fetchall()
        msg_rows = conn.execute(
            "SELECT created_at AS ts, content_redacted AS message, sender AS outcome "
            "FROM messages WHERE sender = 'user' ORDER BY id DESC LIMIT 30"
        ).fetchall()
    rate = round((total - escalated) / total * 100) if total else 100
    tickets = [dict(r) for r in tickets_rows]
    reqs = [dict(r) for r in msg_rows]
    template = Template(dash_file.read_text(encoding="utf-8"))
    return template.render(
        total=total,
        rate=rate,
        resets=resets,
        open_t=open_t,
        tickets=tickets,
        reqs=reqs,
    )


@app.post("/chat")
async def web_chat(req: dict):
    messages = req.get("messages", [])
    if not messages:
        return {"reply": "Hi! How can I help you today?"}
    last_user_msg = messages[-1].get("content", "")

    redacted = redact_pii(last_user_msg)
    if _unsafe(redacted):
        return {"reply": REFUSAL}

    system_prompt = (
        "You are AI-HAS, the AI Helpdesk Assistant: a sharp, warm, quick-witted IT sidekick. "
        "Be friendly with light humor, but direct, concise, and helpful. "
        "Help with IT questions (VPN, passwords, wifi, software, hardware). "
        "If the issue cannot be resolved or requires human help, offer to create a ticket."
    )

    rag_info = _rag(redacted)
    context_addition = ""
    if rag_info.get("reply") and rag_info.get("citations"):
        context_addition = f"\nRelevant SOP info: {rag_info['reply']}"

    llm_messages = []
    for m in messages[:-1]:
        llm_messages.append({"role": m.get("role", "user"), "content": redact_pii(m.get("content", ""))})
    llm_messages.append({"role": "user", "content": redacted + context_addition})

    try:
        from app import llm
        raw_reply = llm.generate_text(
            system_prompt,
            "\n".join(f"{m['role']}: {m['content']}" for m in llm_messages),
            temperature=0.3,
        )
        reply = check_output(raw_reply or "", system_prompt)
    except Exception as exc:
        log.error("Web chat LLM generation failed: %s", exc)
        reply = "Sorry, I had trouble generating a reply. Please try again or click 'Talk to a human'."

    with get_conn() as conn:
        conv_id = db.create_conversation(conn, 1)
        db.add_message(conn, conv_id, "user", redacted)
        db.add_message(conn, conv_id, "AI", reply, citations=rag_info.get("citations", []))

    return {"reply": reply, "citations": rag_info.get("citations", [])}


@app.post("/escalate")
async def web_escalate(req: dict):
    note = redact_pii((req or {}).get("note", "User asked for a human agent"))
    with get_conn() as conn:
        conv_id = db.create_conversation(conn, 1)
        ticket = db.insert_ticket(conn, conv_id, "Other", "high", summary=note[:200])
        db.log_action(conn, 1, "escalate_to_human", {"reason": note[:200]},
                      {"ticket_id": ticket["ticket_id"]})
        db.set_conversation_status(conn, conv_id, "escalated")
        tools.send_webhook({
            "event": "ticket.escalated",
            "ticket_id": ticket["ticket_id"],
            "user": {"id": 1, "name": "Employee Demo"},
            "summary": note[:200],
            "created_at": ticket["created_at"],
        })
    return {"reply": f"Done! Ticket #{ticket['ticket_id']} was created and a human agent will follow up."}


@app.post("/clear")
async def web_clear(user: dict = Depends(require_roles("admin"))):
    with get_conn() as conn:
        conn.execute("DELETE FROM messages")
        conn.execute("DELETE FROM tickets")
        conn.execute("DELETE FROM conversations")
        conn.execute("DELETE FROM action_logs")
    return {"ok": True}

