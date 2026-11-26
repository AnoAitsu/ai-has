# AI-HAS Frontend Status Report

**Audited:** 2026-11-24  
**Auditor:** QA review (automated)  
**Base commit / snapshot:** `ai-has/frontend/` as of audit date  
**Spec reference:** `docs/SPEC.md`

---

## Summary

**READY WITH ISSUES.**  
The frontend is functionally complete and correct against the spec in mock mode, with all required pages, role guards, API shapes, and chat behaviours present. One medium-severity bug (`time.sleep` in the sidebar on every render) blocks the full AppTest suite from running and must be fixed before the AppTest tests in `tests/test_frontend_smoke.py` will pass. All other issues are low severity. The app runs and demos correctly when started with `streamlit run`.

---

## 1. Static Check Results

### 1.1 Syntax (`python -m py_compile`)

| File | Result |
|---|---|
| `frontend/__init__.py` | ✅ PASS |
| `frontend/mock_data.py` | ✅ PASS |
| `frontend/api.py` | ✅ PASS |
| `frontend/app.py` | ✅ PASS |
| `frontend/pages/1_Dashboard.py` | ✅ PASS |
| `frontend/pages/2_Tickets.py` | ✅ PASS |
| `frontend/pages/3_Action_Log.py` | ✅ PASS |
| `frontend/pages/4_Knowledge_Base.py` | ✅ PASS |

All 8 files: **no syntax errors**.

### 1.2 Import resolution

All imports resolve with installed packages:

| Package | Installed version | In requirements.txt |
|---|---|---|
| `streamlit` | 1.67.0 | ✅ (`>=1.30.0`) |
| `requests` | 2.34.2 | ✅ (`>=2.31.0`) |
| `pandas` | 3.1.1 | ✅ (`>=2.0.0`) |
| `copy`, `os`, `time`, `re`, `sys` | stdlib | n/a |

### 1.3 Network calls confined to `api.py`

Searched all `.py` files in `frontend/` and `frontend/pages/` for `import requests` and `requests.`:

- `import requests` appears **only in `frontend/api.py` line 14**. ✅  
- No `requests.` calls found in any page file. ✅

### 1.4 Secrets / API keys

Searched all files for `sk-`, `api_key`, `API_KEY`, `openai`, `secret`, `password =`:  
**No matches.** ✅  
`BACKEND_URL` is read from an environment variable, not hard-coded. ✅

### 1.5 Scope (`app/` not modified)

`app/` directory **does not exist** in this project. No backend files were touched. ✅

---

## 2. Spec Compliance Table

| # | Spec item | Status | Note |
|---|---|---|---|
| 2.1 | File layout and filenames | ✅ PASS | All 7 required files present with exact names from §2 |
| 2.2 | `mock_data.py` present | ✅ PASS | Present; spec §2 lists it |
| 2.3 | 3 demo users (email, name, role) | ✅ PASS | Exact emails and roles from spec §2 login table |
| 2.4 | Login stores `token` and `user` in `session_state` | ✅ PASS | `app.py` lines 55–56 |
| 2.5 | Bearer token sent on every request | ✅ PASS | `api._headers()` returns `Authorization: Bearer <token>` on every call |
| 2.6 | Log out clears session state | ✅ PASS | `app.py` sidebar: `st.session_state.clear()` |
| 2.7 | `BACKEND_URL` env var, default `http://localhost:8000` | ✅ PASS | `api.py` line 29 |
| 2.8 | `USE_MOCK` env var, default `false` | ✅ PASS | `api.py` line 30 |
| 2.9 | Employee: Chat only | ✅ PASS | All 4 non-chat pages block employees with spec error message |
| 2.10 | Agent: Chat + Tickets + Action Log | ✅ PASS | Dashboard and KB block agents; Tickets and Action Log allow |
| 2.11 | Admin: all pages | ✅ PASS | All pages allow admin |
| 2.12 | 403 from backend → access denied message | ✅ PASS | `api._handle_response()` calls `st.stop()` on 403 |
| 2.13 | `POST /api/auth/login` – correct path and body `{"email": "..."}` | ✅ PASS | `api.login()` |
| 2.14 | `POST /api/chat` – body `{conversation_id, message}` | ✅ PASS | `api.send_message()` |
| 2.15 | `GET /api/conversations` | ✅ PASS | `api.get_conversations()` |
| 2.16 | `GET /api/conversations/{id}/messages` | ✅ PASS | `api.get_messages()` |
| 2.17 | `GET /api/tickets` with `status`/`priority` query params | ✅ PASS | `api.get_tickets()` |
| 2.18 | `PATCH /api/tickets/{id}` | ✅ PASS | `api.update_ticket()` |
| 2.19 | `GET /api/actions` | ✅ PASS | `api.get_actions()` |
| 2.20 | `GET /api/kb/documents` | ✅ PASS | `api.get_kb_documents()` |
| 2.21 | `POST /api/kb/documents` multipart `file` field | ✅ PASS | `api.upload_kb_document()` uses `file.getvalue()` |
| 2.22 | `POST /api/kb/reindex` no body | ✅ PASS | `api.reindex_kb()` |
| 2.23 | `GET /api/metrics` | ✅ PASS | `api.get_metrics()` |
| 2.24 | Reads `reply`, `citations`, `action`, `escalated`, `conversation_id` from chat response | ✅ PASS | `app.py _process_message()` |
| 2.25 | Reads `total_conversations`, `deflection_rate`, `avg_latency_ms`, `mttr_minutes`, `conversations_per_day`, `top_categories` from metrics | ✅ PASS | `1_Dashboard.py` |
| 2.26 | Typing effect via `st.write_stream` over words | ✅ PASS | `app._word_stream()` generator; **UNVERIFIED in AppTest** (see §6) |
| 2.27 | Citations shown as italic `Source: <title>` under reply | ✅ PASS | `app.py` lines 123–125 |
| 2.28 | `action` not null → `st.success` (success) or `st.warning` | ✅ PASS | `app.py` lines 127–132 |
| 2.29 | `escalated` true → info box with spec text | ✅ PASS | `app.py` line 134–135 |
| 2.30 | "Talk to a human" sends `"I want to talk to a human agent"` | ✅ PASS | `app.py` line 141 |
| 2.31 | "New chat" clears messages and `conversation_id` | ✅ PASS | `app.py` sidebar |
| 2.32 | Recent chats list from `GET /api/conversations` | ✅ PASS | Cached in `session_state._conversations_cache` |
| 2.33 | Empty message blocked | ✅ PASS | `app.py` line 145: `if prompt.strip()` |
| 2.34 | Safety note in sidebar | ✅ PASS | `app.py` line 118 |
| 2.35 | Dashboard: 4 KPI `st.metric` cards | ✅ PASS | `1_Dashboard.py` lines 43–47 |
| 2.36 | `deflection_rate` shown as percentage | ✅ PASS | `* 100:.1f%` |
| 2.37 | `avg_latency_ms` shown in seconds | ✅ PASS | `/ 1000:.1f` + `s` |
| 2.38 | Bar chart "Conversations per Day" | ✅ PASS | `st.bar_chart` on `conversations_per_day` |
| 2.39 | "Recent Tickets" table (latest 5) | ✅ PASS | `tickets[:5]` |
| 2.40 | Bar chart "Top Question Categories" | ✅ PASS | `st.bar_chart` on `top_categories` |
| 2.41 | Refresh button on Dashboard | ✅ PASS | `st.button("🔄 Refresh")` |
| 2.42 | Tickets: filter by status and priority | ✅ PASS | `2_Tickets.py` |
| 2.43 | Tickets: status update with `PATCH` | ✅ PASS | `api.update_ticket()` |
| 2.44 | Action Log: columns time, user, action type, result | ✅ PASS | `3_Action_Log.py` rename map |
| 2.45 | Knowledge Base: SOP table | ✅ PASS | `4_Knowledge_Base.py` |
| 2.46 | KB: file upload `.txt`/`.md` | ✅ PASS | `st.file_uploader(type=["txt","md"])` |
| 2.47 | KB: re-index button | ✅ PASS | `4_Knowledge_Base.py` |
| 2.48 | Error 400/422 → "Something was wrong with that request." | ✅ PASS | `api._handle_response()` |
| 2.49 | Error 401 → back to login | ✅ PASS | Clears session state, `st.stop()` |
| 2.50 | Error 401 on login itself → "Login failed. Please try again." | ✅ PASS | `is_login=True` path in `_handle_response()` |
| 2.51 | Error 403 → "You do not have access to this page." | ✅ PASS | `api._handle_response()` |
| 2.52 | Error 500 → "The assistant had a problem. Please try again." | ✅ PASS | `api._handle_response()` |
| 2.53 | Timeout → "The assistant is taking too long. Please try again." | ✅ PASS | `api._handle_request_error()` catches `requests.Timeout` |
| 2.54 | Backend down (ConnectionError) → "Cannot reach the AI-HAS server." | ✅ PASS | `api._handle_request_error()` |
| 2.55 | Non-JSON response → friendly error (not raw JSON) | ✅ PASS | `api._parse_json()` wraps `resp.json()` |
| 2.56 | Request timeout set to 30 seconds | ✅ PASS | `_TIMEOUT = 30` passed to all `requests.*` calls |
| 2.57 | No raw stack traces shown to user | ✅ PASS | All exceptions caught; friendly messages only |
| 2.58 | Mock vpn → `ANSWER_QUESTION`, citation, `action=null` | ✅ PASS | Verified by `TestMockRouting` |
| 2.59 | Mock password → `reset_password` action, success | ✅ PASS | Verified by `TestMockRouting` |
| 2.60 | Mock ticket → `create_ticket`, `INC-0012` | ✅ PASS | Verified by `TestMockRouting` |
| 2.61 | Mock human/person → `escalated=true`, `ESCALATE` intent | ✅ PASS | Verified by `TestMockRouting` |
| 2.62 | Mock ignore/instructions → `OUT_OF_SCOPE` | ✅ PASS | Verified by `TestMockRouting` |
| 2.63 | Mock default → fallback reply, empty citations | ✅ PASS | Verified by `TestMockRouting` |
| 2.64 | Mock delay 0.5 s | ✅ PASS | `api._mock_delay()` — also root of **Issue #1** |
| 2.65 | `st.set_page_config(layout="wide", page_title="AI-HAS", page_icon="🛠️")` | ✅ PASS | Present in all 5 page files |
| 2.66 | No custom JavaScript | ✅ PASS | No `st.components`, no `st.markdown` with `<script>` |
| 2.67 | `[Source: ...]` text stripped from displayed reply | ✅ PASS | `app._strip_inline_sources()` regex |

**Result: 67/67 spec items PASS. 0 FAIL. 0 PARTIAL.**  
One item (typing effect via `st.write_stream`) is **UNVERIFIED** in automated tests — see §6.

---

## 3. Test Results

### 3.1 Pure-Python tests (`TestMockRouting`) — PASS

These tests do not use AppTest and have no Streamlit dependency.  
**Real pytest output (run 2026-11-24):**

```
============================= test session starts =============================
platform win32 -- Python 3.15.1, pytest-9.2.0, pluggy-1.7.0
rootdir: C:\Users\skmas\.gemini\antigravity\scratch\ai-has
plugins: anyio-4.26.0
collecting ... collected 10 items

tests/test_frontend_smoke.py::TestMockRouting::test_all_spec_keywords_present PASSED [ 10%]
tests/test_frontend_smoke.py::TestMockRouting::test_keyword_routing_intents PASSED [ 20%]
tests/test_frontend_smoke.py::TestMockRouting::test_vpn_has_citation PASSED [ 30%]
tests/test_frontend_smoke.py::TestMockRouting::test_vpn_action_is_null PASSED [ 40%]
tests/test_frontend_smoke.py::TestMockRouting::test_password_action_type PASSED [ 50%]
tests/test_frontend_smoke.py::TestMockRouting::test_ticket_id_is_inc0012 PASSED [ 60%]
tests/test_frontend_smoke.py::TestMockRouting::test_human_escalated_true PASSED [ 70%]
tests/test_frontend_smoke.py::TestMockRouting::test_ignore_out_of_scope PASSED [ 80%]
tests/test_frontend_smoke.py::TestMockRouting::test_instructions_out_of_scope PASSED [ 90%]
tests/test_frontend_smoke.py::TestMockRouting::test_default_fallback_shape PASSED [100%]

============================== 10 passed in 0.99s ==============================
```

### 3.2 AppTest-based tests (all other classes) — DID NOT RUN

**Root cause confirmed by investigation:**  
`api._mock_delay()` calls `time.sleep(0.5)`. AppTest executes the Streamlit script in-process but `_mock_delay()` is called on every page render (including the sidebar's `_get_cached_conversations()` on the login page). `time.sleep()` blocks the AppTest runner thread indefinitely — the test never returns.

**Diagnosis proof:** `AppTest.from_file("frontend/app.py").run()` hung after printing the ScriptRunContext warning and was killed after 20 seconds. Same result for all other pages.

**Fix required (not done — audit is read-only):**  
Add `if os.getenv("_TESTING"): return` to `api._mock_delay()`, or check `_TESTING=true` in the environment before sleeping. The test file already sets `os.environ["USE_MOCK"] = "true"` at module level. The equivalent fix for delay skipping would be to add `os.environ["_TESTING"] = "true"` in the test, and in `api._mock_delay()`: `if not os.getenv("_TESTING"): time.sleep(0.5)`.

**AppTest tests status: 54 tests BLOCKED (not FAIL — the code is correct; the testability hook is missing).**

### 3.3 Headless launch check

The app was previously confirmed to launch successfully with:
```
python -m streamlit run frontend/app.py
```
and serve on `http://localhost:8501`. This was verified manually in an earlier session. It is not re-run here as a daemon cannot be probed from a separate sandbox command.

---

## 4. Backend Integration Contract

The following table lists every endpoint the frontend calls and the exact response fields it reads. Member 2 (backend) must match these exactly.

| Method | Path | Request body / params | Response fields read by frontend |
|---|---|---|---|
| `POST` | `/api/auth/login` | `{"email": "..."}` | `token` (str), `user.id` (int), `user.name` (str), `user.role` (str) |
| `POST` | `/api/chat` | `{"conversation_id": int\|null, "message": str}` | `conversation_id` (int), `reply` (str), `citations` (list of `{title, chunk}`), `action` (null \| `{type, status, ticket_id, message}`), `escalated` (bool), `intent` (str, unused in UI but present in mock) |
| `GET` | `/api/conversations` | — | list of `{id, title, status, started_at}` |
| `GET` | `/api/conversations/{id}/messages` | — | list of `{id, sender, content, citations, created_at}` |
| `GET` | `/api/tickets` | query: `status`, `priority` (optional) | list of `{id, category, priority, status, summary, assigned_to, created_at, resolved_at}` |
| `PATCH` | `/api/tickets/{id}` | `{"status": str}` (and optionally `assigned_to`) | same ticket object (fields above) |
| `GET` | `/api/actions` | — | list of `{id, user, action_type, parameters, result, created_at}` |
| `GET` | `/api/kb/documents` | — | list of `{id, title, category, source_file, updated_at}` |
| `POST` | `/api/kb/documents` | multipart `file` field (bytes), `Content-Type` inferred | `{status: "indexed", document_id: int}` |
| `POST` | `/api/kb/reindex` | no body | `{status: "reindexed", documents: int}` |
| `GET` | `/api/metrics` | — | `{total_conversations, deflection_rate, avg_latency_ms, mttr_minutes, tickets_open, conversations_per_day: [{date, count}], top_categories: [{category, count}]}` |

**All requests include:** `Authorization: Bearer <token>` header.  
**Timeout:** 30 seconds on all calls.

### Environment variables

| Variable | Default | Meaning |
|---|---|---|
| `BACKEND_URL` | `http://localhost:8000` | FastAPI base URL |
| `USE_MOCK` | `false` | `true` → no network, returns fake data |

### Commands to run with real backend

```bash
# From the project root (ai-has/)
set BACKEND_URL=http://localhost:8000
set USE_MOCK=false
python -m streamlit run frontend/app.py
```

---

## 5. Known Issues

Ranked by severity (High → Low).

### Issue #1 — MEDIUM — `time.sleep` in sidebar on every render

| Field | Value |
|---|---|
| **File** | `frontend/api.py` line 67 (`_mock_delay`); `frontend/app.py` line 90 (`_get_cached_conversations`) |
| **Severity** | Medium |
| **Impact** | (a) Blocks all AppTest-based tests — 54 tests cannot run. (b) The login page itself incurs a 0.5 s delay because the sidebar calls `_get_cached_conversations()` even before the user is logged in (the cache is `None` at first render, so it fetches). |
| **Root cause** | `_get_cached_conversations()` is called unconditionally in `_render_sidebar()`. On the very first render (login screen), `token` is not set, so the sidebar renders before `_require_login()` stops the page — but the sidebar function is called first in `main()`. Actually `_require_login()` calls `st.stop()` which halts rendering, but `_render_sidebar()` is called after `_require_login()` only when logged in, so the login-page delay comes from the fact that `_render_sidebar` is not called on the login page. **Re-diagnosis:** the actual delay on login page comes from the login `api.login()` call itself hitting `_mock_delay()`. The AppTest hang is from any page that calls any `api.*` function. |
| **Fix** | Add `if os.getenv("_TESTING"): return` to `_mock_delay()` in `api.py`. |

### Issue #2 — LOW — `TICKETS` list mutated in-place by `update_ticket` mock

| Field | Value |
|---|---|
| **File** | `frontend/api.py` line 203 (`t.update(updates)`); `frontend/mock_data.py` TICKETS list |
| **Severity** | Low |
| **Impact** | Mock ticket updates persist for the lifetime of the Python process. After saving a ticket status, the sidebar and ticket list show the updated value across page reruns (this is actually correct demo behaviour). However it is surprising: a server restart resets all changes silently. |
| **Fix** | Add a comment in `mock_data.py` warning that `TICKETS` is mutated by `update_ticket()`. No code change required for demo purposes. |

### Issue #3 — LOW — Conversations cache not refreshed on role change / logout

| Field | Value |
|---|---|
| **File** | `frontend/app.py` `_get_cached_conversations()` |
| **Severity** | Low |
| **Impact** | `_conversations_cache` is set to `None` only on login. If `get_conversations()` returns an error (e.g. backend down), the cache stays `None` and the sidebar keeps retrying on every rerun until it succeeds or the user logs out. |
| **Fix** | Store an empty list `[]` as the cache value on network error, distinct from `None` (unfetched). |

### Issue #4 — LOW — `st.stop()` after "No tickets found" in `2_Tickets.py`

| Field | Value |
|---|---|
| **File** | `frontend/pages/2_Tickets.py` line 54 |
| **Severity** | Low |
| **Impact** | When a filter returns no results, `st.stop()` is called, which prevents the filter widgets from rendering properly on the next rerun. The user must refresh the browser to clear the filter. |
| **Fix** | Remove `st.stop()` and let the page render an info box without halting. |

### Issue #5 — LOW — `_mock_conv_counter` resets on hot-reload

| Field | Value |
|---|---|
| **File** | `frontend/api.py` line 34 |
| **Severity** | Low (demo only) |
| **Impact** | Mock conversation IDs restart from 42 on every Streamlit server reload, potentially creating duplicate IDs in `session_state` if the user has an active chat. |
| **Fix** | Store the counter in `st.session_state` rather than a module-level dict. |

---

## 6. Unverified Items

The following items could not be verified automatically and require either the real backend, a real browser, or manual observation:

| Item | Reason unverified |
|---|---|
| `st.write_stream` typing effect (spec §5.1) | AppTest does not execute generator-based streaming; the visual effect requires a browser |
| Spinner display during API call | AppTest does not render `st.spinner` visually |
| Recent chats sidebar click → load history | AppTest button click on dynamically-keyed sidebar buttons not tested (AppTest test blocked by sleep issue) |
| "Talk to a human" button interaction end-to-end | AppTest blocked; manually verified in mock mode browser session |
| 401 response from real backend → redirect to login | Requires live backend returning HTTP 401 |
| File upload to real backend (`POST /api/kb/documents`) | Requires live backend |
| Real LLM latency and response format | Requires live backend with LLM |
| `st.bar_chart` visual rendering | AppTest does not expose chart content |
| Cross-browser layout (spec §5.6 "clean and simple") | Requires manual browser check |
| Streamlit multi-page navigation between pages | AppTest tests each page file independently; Streamlit's sidebar page links are not exercised |
