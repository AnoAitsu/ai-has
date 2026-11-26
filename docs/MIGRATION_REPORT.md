# AI-HAS Migration Report: OpenAI → Google Gemini

**Status: DONE WITH ISSUES**
All backend code migrated to `google-genai`; 26/26 unit tests pass; live API calls and end-to-end backend startup are UNVERIFIED (require `GEMINI_API_KEY` and installed packages).

---

## Files Changed

| File | Change |
|---|---|
| `app/llm.py` | **Created** — single Gemini wrapper (`generate_text`, `generate_json`, `generate_with_tools`), retry/backoff, in-memory cache, role conversion |
| `app/tools.py` | **Replaced** — all LLM calls now go through `app.llm`; removed `openai` import, removed `json.loads` on tool args (Gemini returns a dict) |
| `app/main.py` | **1 line changed** — `"assistant"` role → `"model"` in `_llm_history()` |
| `app/guardrails.py` | **Created** — stub with basic regex PII redaction and injection keyword check |
| `app/rag.py` | **Created** — ChromaDB local embeddings + Gemini answer synthesis |
| `scripts/ingest_sops.py` | **Created** — chunks `.txt`/`.md` from `data/sops/`, upserts into ChromaDB with default local embedding function |
| `scripts/smoke_llm.py` | **Created** — live check: text reply, JSON reply, function call |
| `tests/test_backend.py` | **Created** — 26 unit tests (no API key needed) |
| `requirements.txt` | Removed `openai>=1.30`, `langchain>=0.2`; added `google-genai>=1.0` |
| `.env.example` | Replaced `OPENAI_API_KEY`/`CHAT_MODEL` with `GEMINI_API_KEY`/`GEMINI_MODEL` |
| `docker-compose.yml` | Added `chroma_data` named volume for Chroma persistence |
| `README.md` | Updated setup steps, env vars table, free-tier note, ingestion instructions |

## Files NOT Changed (hard constraints respected)

- All of `frontend/` — zero changes ✅
- `app/db.py` — zero changes ✅
- `docs/SPEC.md` — zero changes ✅
- API contract (endpoints, request/response shapes) — unchanged ✅

---

## What Was Verified (run output)

### 1. `py_compile` — all backend files
```
python -m py_compile app/llm.py app/tools.py app/main.py app/db.py
                      app/guardrails.py app/rag.py
                      scripts/ingest_sops.py scripts/smoke_llm.py
ALL PY_COMPILE PASSED
```

### 2. pytest — 26/26 passed
```
platform win32 -- Python 3.15.1, pytest-9.2.0
collected 26 items

TestClassifyIntent::test_valid_intent_returned             PASSED
TestClassifyIntent::test_unknown_intent_becomes_escalate   PASSED
TestClassifyIntent::test_missing_key_becomes_escalate      PASSED
TestClassifyIntent::test_llm_error_becomes_escalate        PASSED
TestClassifyIntent::test_all_valid_intents[ANSWER_QUESTION] PASSED
TestClassifyIntent::test_all_valid_intents[PASSWORD_RESET]  PASSED
TestClassifyIntent::test_all_valid_intents[CREATE_TICKET]   PASSED
TestClassifyIntent::test_all_valid_intents[ESCALATE]        PASSED
TestClassifyIntent::test_all_valid_intents[OUT_OF_SCOPE]    PASSED
TestExtractToolCall::test_returns_args_on_tool_call         PASSED
TestExtractToolCall::test_returns_text_when_no_tool_call    PASSED
TestExtractToolCall::test_fallback_text_when_no_tool_and_no_text PASSED
TestExtractToolCall::test_args_come_back_as_dict_not_string PASSED
TestSummarize::test_returns_llm_text                        PASSED
TestSummarize::test_returns_fallback_on_llm_error           PASSED
TestGuardrails::test_redact_email                           PASSED
TestGuardrails::test_redact_phone                           PASSED
TestGuardrails::test_no_pii_unchanged                       PASSED
TestGuardrails::test_injection_detected                     PASSED
TestGuardrails::test_safe_message_not_flagged               PASSED
TestValidateArgs::test_valid_create_ticket                  PASSED
TestValidateArgs::test_missing_required_field_raises        PASSED
TestValidateArgs::test_bad_enum_raises                      PASSED
TestValidateArgs::test_unknown_tool_raises                  PASSED
TestValidateArgs::test_extra_fields_dropped                 PASSED
TestValidateArgs::test_reset_password_no_args               PASSED

26 passed in 0.14s
```

### 3. Zero live OpenAI references in code
```
grep for: openai|gpt-|OPENAI_API_KEY|langchain|tiktoken
Results: only comments/docstrings explaining the migration (no live imports)
```

### 4. Git branch
```
Branch: gemini-migration
Commits:
  65892ee  chore: initial snapshot before Gemini migration
  6c26145  feat: migrate LLM from OpenAI to Gemini (google-genai, local embeddings)
```

---

## UNVERIFIED Items

| Item | Why unverified | What to do |
|---|---|---|
| `google-genai` package installable | Not installed in this environment | `pip install -r requirements.txt` |
| `scripts/smoke_llm.py` live run | No `GEMINI_API_KEY` available | `python scripts/smoke_llm.py` after adding key to `.env` |
| Backend startup (`uvicorn`) | `google-genai`, `chromadb`, `fastapi` not installed | Install requirements, then `uvicorn app.main:app --port 8000` |
| SOP ingestion | Requires `chromadb` installed + SOP files | `python scripts/ingest_sops.py` |
| ChromaDB local model download | First run downloads ~80 MB | Needs internet once |
| End-to-end chat (`POST /api/chat`) | Requires running backend + API key | `curl` tests from README |
| Frontend ↔ backend integration | Requires both running | `python run.py` from project root |
| Gemini free-tier rate limits under load | Cannot test without real traffic | Demo: stay under 15 req/min |
| `app/guardrails.py` / `app/rag.py` real implementations | Stubs only — Member 1 owns these | Member 1 drops in real files; signatures are fixed |

---

## Known Issues

| Severity | File | Issue |
|---|---|---|
| High | `app/guardrails.py` | Stub only — basic regex. Member 1 must replace before production. |
| High | `app/rag.py` | Stub — returns real Gemini answers but Member 1's production RAG may differ. |
| Medium | `app/llm.py` | In-memory cache is process-local and not shared between workers. Under `uvicorn --workers N` each worker has its own cache. Acceptable for demo. |
| Low | `app/llm.py` | `GEMINI_MODEL` default is `gemini-2.0-flash-lite` — confirm this model name exists and is on the free tier at https://ai.google.dev/gemini-api/docs/models before first run. |
| Low | `data/chroma/` | Old Chroma persistence folder (if any) must be deleted and re-indexed after this migration. See README. |

---

## What You Must Do Manually

1. **Get a free Gemini API key** at https://aistudio.google.com
2. **Add it to `.env`**: `GEMINI_API_KEY=your-key-here` (also set `SECRET_KEY` and `INTERNAL_API_KEY`)
3. **Install packages**: `pip install -r requirements.txt` (inside `backend/Ai-HAS-main/`)
4. **Delete old Chroma data** if it exists: `rmdir /s /q data\chroma`
5. **Add SOP files** to `data/sops/` (`.txt` or `.md`)
6. **Run ingest**: `python scripts/ingest_sops.py`
7. **Run smoke test**: `python scripts/smoke_llm.py`
8. **Start backend**: `uvicorn app.main:app --port 8000`
9. **Start frontend**: `python run.py --mock` (mock) or `python run.py` (real backend)
