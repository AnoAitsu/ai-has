import os, re, glob, sqlite3
from datetime import datetime
import requests
import anthropic
from flask import Flask, request, jsonify, render_template_string

MODEL = "llama3.2"
WEBHOOK_URL = os.getenv("WEBHOOK_URL", "")
DB = "aihas.db"

client = anthropic.Anthropic(base_url="http://localhost:11434", api_key="ollama")
app = Flask(__name__)

SYSTEM = (
    "You are AI-HAS, the AI Helpdesk Assistant: a sharp, warm, quick-witted IT sidekick. "
    "Be friendly with light humor (one quip max per reply), but drop the jokes if the user is frustrated or it is urgent. "
    "Always call search_docs first for IT questions. If the docs cover it, answer from them. "
    "If the docs do not cover it, still help: give 3 to 5 clear, practical troubleshooting steps and say it is general advice, not company policy. "
    "Every IT problem gets a real answer, never just a referral. "
    "Never invent company policies, links, or tools. "
    "For a password reset, ask for the username first, then call reset_password. Never say a reset link was sent unless you called reset_password. "
    "If the issue needs approval or you cannot solve it, call create_ticket and tell them a human will follow up. "
    "Keep replies short and human. A short numbered list of steps is fine."
)

TOOLS = [
    {"name": "search_docs",
     "description": "Search company IT documentation.",
     "input_schema": {"type": "object",
                      "properties": {"query": {"type": "string"}},
                      "required": ["query"]}},
    {"name": "reset_password",
     "description": "Reset an employee's password and email a temporary link.",
     "input_schema": {"type": "object",
                      "properties": {"username": {"type": "string"}},
                      "required": ["username"]}},
    {"name": "create_ticket",
     "description": "Escalate to a human IT agent when the issue can't be solved.",
     "input_schema": {"type": "object",
                      "properties": {"summary": {"type": "string"},
                                     "priority": {"type": "string", "enum": ["low", "medium", "high"]}},
                      "required": ["summary", "priority"]}},
]

# ---------- database ----------
def db():
    c = sqlite3.connect(DB)
    c.row_factory = sqlite3.Row
    return c

def init_db():
    with db() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS requests(id INTEGER PRIMARY KEY, ts TEXT, message TEXT, outcome TEXT);
        CREATE TABLE IF NOT EXISTS tickets(id INTEGER PRIMARY KEY, ts TEXT, summary TEXT, priority TEXT, status TEXT);
        CREATE TABLE IF NOT EXISTS actions(id INTEGER PRIMARY KEY, ts TEXT, action TEXT, detail TEXT);
        """)

def now():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")

# ---------- RAG (simple keyword search over docs/) ----------
def search_docs(query, k=3):
    q = set(re.findall(r"\w+", query.lower()))
    scored = []
    for path in glob.glob("docs/*.txt"):
        text = open(path, encoding="utf-8").read()
        for part in re.split(r"\n\s*\n", text):
            part = part.strip()
            if not part:
                continue
            score = len(q & set(re.findall(r"\w+", part.lower())))
            if score:
                scored.append((score, os.path.basename(path), part))
    scored.sort(reverse=True)
    results = [f"[{n}] {p}" for _, n, p in scored[:k]]
    return "\n\n".join(results) or "No matching documentation found."

# ---------- tools (function calling) ----------
def run_tool(name, args, state):
    if name == "search_docs":
        return search_docs(args["query"])
    if name == "reset_password":
        with db() as c:
            c.execute("INSERT INTO actions(ts,action,detail) VALUES(?,?,?)",
                      (now(), "reset_password", args["username"]))
        state["outcome"] = "resolved"
        return f"Password reset link sent to {args['username']} (expires in 30 minutes)."
    if name == "create_ticket":
        with db() as c:
            cur = c.execute("INSERT INTO tickets(ts,summary,priority,status) VALUES(?,?,?,?)",
                            (now(), args["summary"], args["priority"], "open"))
            tid = cur.lastrowid
        if WEBHOOK_URL:  # webhook automation
            try:
                requests.post(WEBHOOK_URL, json={"ticket_id": tid, **args}, timeout=5)
            except Exception:
                pass
        state["outcome"] = "escalated"
        return f"Ticket #{tid} created and sent to a human agent."
    return "Unknown tool."

def run_agent(history):
    state = {"outcome": "answered"}
    for _ in range(6):
        resp = client.messages.create(model=MODEL, max_tokens=1000,
                                      system=SYSTEM, tools=TOOLS, messages=history)
        history.append({"role": "assistant", "content": resp.content})
        if resp.stop_reason != "tool_use":
            text = "".join(b.text for b in resp.content if b.type == "text")
            return text, state
        results = []
        for b in resp.content:
            if b.type == "tool_use":
                results.append({"type": "tool_result", "tool_use_id": b.id,
                                "content": run_tool(b.name, b.input, state)})
        history.append({"role": "user", "content": results})
    return "Sorry, something went wrong. Please try again.", state

# ---------- pages ----------
CHAT_HTML = open("chat.html", encoding="utf-8").read()

DASH_HTML = open("dashboard.html", encoding="utf-8").read()

@app.route("/")
def home():
    return open("chat.html", encoding="utf-8").read()

@app.route("/chat", methods=["POST"])
def chat():
    msgs = request.get_json()["messages"]
    history = [{"role": m["role"], "content": m["content"]} for m in msgs]
    try:
        reply, state = run_agent(history)
    except Exception as e:
        return jsonify(reply=f"Error: {e}")
    with db() as c:
        c.execute("INSERT INTO requests(ts,message,outcome) VALUES(?,?,?)",
                  (now(), msgs[-1]["content"], state["outcome"]))
    return jsonify(reply=reply)

@app.route("/dashboard")
def dashboard():
    with db() as c:
        total = c.execute("SELECT COUNT(*) FROM requests").fetchone()[0]
        escalated = c.execute("SELECT COUNT(*) FROM requests WHERE outcome='escalated'").fetchone()[0]
        resets = c.execute("SELECT COUNT(*) FROM actions WHERE action='reset_password'").fetchone()[0]
        open_t = c.execute("SELECT COUNT(*) FROM tickets WHERE status='open'").fetchone()[0]
        tickets = c.execute("SELECT * FROM tickets ORDER BY id DESC LIMIT 50").fetchall()
        reqs = c.execute("SELECT * FROM requests ORDER BY id DESC LIMIT 30").fetchall()
    rate = round((total - escalated) / total * 100) if total else 0
    return render_template_string(open("dashboard.html", encoding="utf-8").read(), total=total, resets=resets, open_t=open_t,
                                  tickets=tickets, reqs=reqs, rate=rate)

@app.route("/escalate", methods=["POST"])
def escalate():
    note = (request.get_json() or {}).get("note", "User asked for a human agent")
    with db() as c:
        cur = c.execute("INSERT INTO tickets(ts,summary,priority,status) VALUES(?,?,?,?)",
                        (now(), note[:200], "medium", "open"))
        tid = cur.lastrowid
        c.execute("INSERT INTO requests(ts,message,outcome) VALUES(?,?,?)",
                  (now(), "Asked for a human agent", "escalated"))
    return jsonify(reply=f"Done. Ticket #{tid} was created and a human agent will follow up.")

@app.route("/clear", methods=["POST"])
def clear():
    with db() as c:
        c.executescript("DELETE FROM requests; DELETE FROM tickets; DELETE FROM actions;")
    return jsonify(ok=True)

if __name__ == "__main__":
    init_db()
    app.run(port=5001, debug=True)
