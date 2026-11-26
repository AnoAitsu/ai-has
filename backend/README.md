# AI-HAS: AI-Powered Enterprise Helpdesk & Workflow Automation System

Backend (FastAPI + SQLite + Gemini) for the capstone design paper.
LLM: **Google Gemini API (free tier)** — no paid subscription required.
Embeddings: **local** (sentence-transformers via ChromaDB) — no embedding API calls.

> **Free-tier note:** Gemini free tier rate limits are ~15 requests/min. For a demo
> this is fine. Google may use free-tier data to improve products, so use only
> fictional SOP content (no real employee PII).

## Quick start

Prerequisites: Python 3.11+, a free Gemini API key from [Google AI Studio](https://aistudio.google.com).

```bash
python -m venv venv
venv\Scripts\activate          # Windows
# source venv/bin/activate     # macOS/Linux

pip install -r requirements.txt
cp .env.example .env           # then fill in GEMINI_API_KEY, SECRET_KEY, INTERNAL_API_KEY
python scripts/ingest_sops.py  # indexes data/sops/ with local embeddings (downloads ~80 MB once)
uvicorn app.main:app --port 8000
```

Interactive docs: http://localhost:8000/docs

Docker: `docker compose up --build` (backend on 8000, Streamlit on 8501).

## Environment variables

| Variable | Required | Default | Meaning |
|---|---|---|---|
| `GEMINI_API_KEY` | ✅ | — | Free key from https://aistudio.google.com |
| `SECRET_KEY` | ✅ | — | Signs bearer tokens (use a long random string) |
| `INTERNAL_API_KEY` | ✅ | — | Guards internal-only endpoints |
| `GEMINI_MODEL` | no | `gemini-2.0-flash-lite` | Model name (must be on the free tier) |
| `LLM_TIMEOUT_SECONDS` | no | `25` | Request timeout for Gemini calls |
| `WEBHOOK_URL` | no | `` | n8n or other webhook URL (empty = log only) |
| `DATABASE_PATH` | no | `data/aihas.db` | SQLite file path |
| `SEED_DEMO_USERS` | no | `true` | Auto-create demo users on startup |

## Demo users

On first start, three users are seeded automatically:

| Email | Role |
|---|---|
| `employee@demo.com` | employee |
| `agent@demo.com` | agent |
| `admin@demo.com` | admin |

Print their bearer tokens:
```bash
python -m app.db
```

## SOP ingestion and ChromaDB

Embeddings are computed **locally** using ChromaDB's default embedding function
(sentence-transformers/all-MiniLM-L6-v2). The model downloads on first run (~80 MB)
and is cached. No embedding API key is needed.

**Important:** If you change the embedding model, you must delete the old Chroma
persistence folder and re-run ingest so all vectors are rebuilt:

```bash
# Windows
rmdir /s /q data\chroma
# macOS/Linux
rm -rf data/chroma
python scripts/ingest_sops.py
```

## RAG and guardrails (Member 1)

| File | What it does |
|---|---|
| `app/rag.py` | chunking, local embeddings, ChromaDB retrieval (top-4, similarity threshold), grounded answer with the Section 9 prompts through `app.llm` |
| `app/guardrails.py` | PII redaction, prompt-injection rules plus LLM classifier, output check |
| `scripts/ingest_sops.py` | indexes `data/sops/*.txt|md` into ChromaDB and registers each file in `knowledge_documents` |
| `data/sops/` | the 12 SOPs from Appendix D (header lines `Title:` and `Category:`) |

- `answered=False` with empty `citations` means the reply is not grounded in an SOP (nothing relevant found, or the model said it does not know).
- Tune `SIMILARITY_THRESHOLD` in `.env`: set `LOG_LEVEL`/logging to INFO and read the `similarity=` lines for your test questions.
- `INJECTION_LLM_CHECK=0` turns off the LLM injection classifier (rules stay on). Use it if a small local model flags normal messages or if latency is too high.

## Tests

```bash
pytest tests/ -v                      # unit tests (no API key needed)
python scripts/smoke_llm.py          # live Gemini check (needs GEMINI_API_KEY)
```

## How a chat request flows (Section 6)

1. `redact_pii` on the message, then the redacted text is stored.
2. `is_injection` check. Unsafe → fixed refusal, logged as `guardrail_block`.
3. Intent classification (Gemini, temperature 0, JSON mode).
4. Branch:
   - `ANSWER_QUESTION`: `answer_with_rag` (local ChromaDB + Gemini).
   - `PASSWORD_RESET`: `reset_password` for authenticated user (mocked), webhook W3.
   - `CREATE_TICKET`: model fills `create_ticket` from recent conversation, webhook W1.
   - `ESCALATE`: three-sentence summary, high-priority ticket, webhook W2.
   - `OUT_OF_SCOPE`: polite redirect to IT topics.
5. AI reply stored with citations and `latency_ms`.

## Contract with Member 1

`app/main.py` imports these from `app/guardrails.py` and `app/rag.py`:

| Module | Function | Expected signature |
|---|---|---|
| `app/guardrails.py` | `redact_pii(text: str) -> str` | returns text with `[EMAIL]`, `[PHONE]`, ... tags |
| `app/guardrails.py` | `is_injection(text: str) -> bool` | `True` means unsafe |
| `app/rag.py` | `answer_with_rag(question: str) -> dict` | `{"reply": str, "citations": [{"title": str, "chunk": int}], "answered": bool}` |
| `scripts/ingest_sops.py` | run with no arguments | indexes `data/sops/`; KB endpoints call it |

Implemented by Member 1 (see **RAG and guardrails** above).

## Endpoints (Appendix A)

| Endpoint | Roles |
|---|---|
| `POST /api/auth/login` | public |
| `POST /api/chat` | employee, agent, admin |
| `GET /api/conversations` | any authenticated |
| `GET /api/conversations/{id}/messages` | owner, agent, admin |
| `GET /api/tickets`, `PATCH /api/tickets/{id}` | agent, admin |
| `POST /api/tickets`, `POST /api/functions/reset_password` | internal (bearer + X-Internal-Key) |
| `GET /api/actions`, `GET /api/metrics` | admin |
| `GET/POST /api/kb/documents`, `POST /api/kb/reindex` | admin |

## Webhooks (Section 10)

Set `WEBHOOK_URL`. If empty, payload is only written to the backend log (the mock).

| Workflow | `event` |
|---|---|
| W1 ticket created | `ticket.created` |
| W2 escalation | `ticket.escalated` |
| W3 password reset | `password.reset` |
