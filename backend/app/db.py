"""SQLite layer for AI-HAS (Section 7 tables) plus simple bearer-token helpers.

Run `python -m app.db` to create the database, seed the demo users and print
one bearer token per user.
"""
import hashlib
import hmac
import json
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT NOT NULL,
    email       TEXT NOT NULL UNIQUE,
    role        TEXT NOT NULL CHECK (role IN ('employee', 'agent', 'admin')),
    created_at  TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS conversations (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id     INTEGER NOT NULL REFERENCES users(id),
    started_at  TEXT NOT NULL,
    status      TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'resolved', 'escalated'))
);
CREATE TABLE IF NOT EXISTS messages (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    conversation_id  INTEGER NOT NULL REFERENCES conversations(id),
    sender           TEXT NOT NULL CHECK (sender IN ('user', 'AI')),
    content_redacted TEXT NOT NULL,
    citations        TEXT,
    latency_ms       INTEGER,
    created_at       TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS tickets (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    conversation_id  INTEGER NOT NULL REFERENCES conversations(id),
    category         TEXT NOT NULL,
    priority         TEXT NOT NULL,
    status           TEXT NOT NULL DEFAULT 'open',
    summary          TEXT,
    assigned_to      INTEGER REFERENCES users(id),
    created_at       TEXT NOT NULL,
    resolved_at      TEXT
);
CREATE TABLE IF NOT EXISTS action_logs (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id      INTEGER NOT NULL REFERENCES users(id),
    action_type  TEXT NOT NULL,
    parameters   TEXT,
    result       TEXT,
    created_at   TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS knowledge_documents (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    title        TEXT NOT NULL,
    category     TEXT NOT NULL,
    source_file  TEXT NOT NULL UNIQUE,
    updated_at   TEXT NOT NULL
);
"""

DEMO_USERS = [
    ("Employee Demo", "employee@demo.com", "employee"),
    ("Agent Demo", "agent@demo.com", "agent"),
    ("Admin Demo", "admin@demo.com", "admin"),
]


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def db_path() -> str:
    return os.getenv("DATABASE_PATH", str(BASE_DIR / "data" / "aihas.db"))


@contextmanager
def get_conn():
    """One connection per use. Autocommit, so no write lock is held while
    the backend waits on the LLM."""
    Path(db_path()).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path(), timeout=10, isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    try:
        yield conn
    finally:
        conn.close()


def init_db() -> None:
    with get_conn() as conn:
        conn.execute("PRAGMA journal_mode=WAL")
        conn.executescript(SCHEMA)
        cols = {r["name"] for r in conn.execute("PRAGMA table_info(tickets)").fetchall()}
        if "summary" not in cols:
            conn.execute("ALTER TABLE tickets ADD COLUMN summary TEXT")


def seed_demo_users() -> None:
    with get_conn() as conn:
        if conn.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0:
            for name, email, role in DEMO_USERS:
                conn.execute(
                    "INSERT INTO users (name, email, role, created_at) VALUES (?, ?, ?, ?)",
                    (name, email, role, now_iso()),
                )


# ---------------------------------------------------------------- tokens
def _sign(user_id: int) -> str:
    key = os.getenv("SECRET_KEY", "dev-secret-change-me").encode()
    return hmac.new(key, str(user_id).encode(), hashlib.sha256).hexdigest()[:32]


def make_token(user_id: int) -> str:
    return f"{user_id}.{_sign(user_id)}"


def verify_token(token: str):
    """Return the user id for a valid token, else None."""
    try:
        uid_str, sig = token.split(".", 1)
        uid = int(uid_str)
    except (ValueError, AttributeError):
        return None
    return uid if hmac.compare_digest(sig, _sign(uid)) else None


# --------------------------------------------------------------- helpers
def row_to_dict(row):
    return dict(row) if row is not None else None


def get_user(conn, user_id: int):
    return row_to_dict(conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone())


def create_conversation(conn, user_id: int) -> int:
    cur = conn.execute(
        "INSERT INTO conversations (user_id, started_at, status) VALUES (?, ?, 'open')",
        (user_id, now_iso()),
    )
    return cur.lastrowid


def get_conversation(conn, conversation_id: int):
    return row_to_dict(
        conn.execute("SELECT * FROM conversations WHERE id = ?", (conversation_id,)).fetchone()
    )


def set_conversation_status(conn, conversation_id: int, status: str, keep_escalated: bool = False):
    """keep_escalated=True never downgrades an escalated conversation."""
    sql = "UPDATE conversations SET status = ? WHERE id = ?"
    if keep_escalated:
        sql += " AND status != 'escalated'"
    conn.execute(sql, (status, conversation_id))


def add_message(conn, conversation_id: int, sender: str, content_redacted: str,
                citations=None, latency_ms=None) -> int:
    cur = conn.execute(
        "INSERT INTO messages (conversation_id, sender, content_redacted, citations, latency_ms, created_at)"
        " VALUES (?, ?, ?, ?, ?, ?)",
        (conversation_id, sender, content_redacted,
         json.dumps(citations) if citations else None, latency_ms, now_iso()),
    )
    return cur.lastrowid


def get_messages(conn, conversation_id: int):
    rows = conn.execute(
        "SELECT * FROM messages WHERE conversation_id = ? ORDER BY id", (conversation_id,)
    ).fetchall()
    out = []
    for r in rows:
        d = dict(r)
        d["content"] = d["content_redacted"]
        d["citations"] = json.loads(d["citations"]) if d["citations"] else []
        out.append(d)
    return out


def log_action(conn, user_id: int, action_type: str, parameters: dict, result: dict) -> int:
    cur = conn.execute(
        "INSERT INTO action_logs (user_id, action_type, parameters, result, created_at)"
        " VALUES (?, ?, ?, ?, ?)",
        (user_id, action_type, json.dumps(parameters), json.dumps(result), now_iso()),
    )
    return cur.lastrowid


def ticket_ref(ticket_id: int) -> str:
    """Display id used in the UI and webhook payload, e.g. INC-0012."""
    return f"INC-{ticket_id:04d}"


def insert_ticket(conn, conversation_id: int, category: str, priority: str, summary: str = "") -> dict:
    created_at = now_iso()
    cur = conn.execute(
        "INSERT INTO tickets (conversation_id, category, priority, status, summary, created_at)"
        " VALUES (?, ?, ?, 'open', ?, ?)",
        (conversation_id, category, priority, summary, created_at),
    )
    return {"id": cur.lastrowid, "ticket_id": ticket_ref(cur.lastrowid),
            "conversation_id": conversation_id, "category": category,
            "priority": priority, "status": "open", "summary": summary,
            "created_at": created_at}


def compute_metrics(conn) -> dict:
    """Formulas from Section 7. deflection_rate is a fraction (0.0 to 1.0)."""
    one = lambda sql: conn.execute(sql).fetchone()[0]
    total = one("SELECT COUNT(*) FROM conversations")
    deflected = one(
        "SELECT COUNT(*) FROM conversations c WHERE c.status = 'resolved' "
        "AND NOT EXISTS (SELECT 1 FROM tickets t WHERE t.conversation_id = c.id)"
    )
    avg_latency = one("SELECT AVG(latency_ms) FROM messages WHERE sender = 'AI' AND latency_ms IS NOT NULL")
    mttr = one(
        "SELECT AVG((julianday(resolved_at) - julianday(created_at)) * 1440) "
        "FROM tickets WHERE resolved_at IS NOT NULL"
    )
    open_tickets = one("SELECT COUNT(*) FROM tickets WHERE status != 'resolved'")

    # Top categories: category of the first SOP cited in each AI answer.
    cat_by_title = {r["title"]: r["category"] for r in
                    conn.execute("SELECT title, category FROM knowledge_documents")}
    counts: dict = {}
    for r in conn.execute("SELECT citations FROM messages WHERE sender = 'AI' AND citations IS NOT NULL"):
        try:
            cites = json.loads(r["citations"])
            cat = cat_by_title.get(cites[0]["title"])
        except (ValueError, KeyError, IndexError, TypeError):
            continue
        if cat:
            counts[cat] = counts.get(cat, 0) + 1
    top = [{"category": k, "count": v} for k, v in sorted(counts.items(), key=lambda kv: -kv[1])[:5]]

    # Conversations per day (last 7 days)
    cpd_rows = conn.execute(
        "SELECT substr(started_at, 1, 10) AS date, COUNT(*) AS count "
        "FROM conversations GROUP BY date ORDER BY date DESC LIMIT 7"
    ).fetchall()
    conversations_per_day = [{"date": r["date"], "count": r["count"]} for r in reversed(cpd_rows)]

    return {
        "total_conversations": total,
        "deflection_rate": round(deflected / total, 4) if total else 0.0,
        "avg_latency_ms": int(avg_latency) if avg_latency else 0,
        "mttr_minutes": round(mttr, 1) if mttr else 0.0,
        "tickets_open": open_tickets,
        "conversations_per_day": conversations_per_day,
        "top_categories": top,
    }


if __name__ == "__main__":
    init_db()
    seed_demo_users()
    with get_conn() as c:
        for u in c.execute("SELECT * FROM users ORDER BY id"):
            print(f"{u['role']:<9} {u['email']:<24} token: {make_token(u['id'])}")
