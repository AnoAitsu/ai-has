# AI-HAS — AI Helpdesk Assistant System

An AI-powered IT Helpdesk portal built with FastAPI, Streamlit, ChromaDB, and Ollama (local LLM) or Google Gemini (cloud LLM).

---

## 📸 Screenshots

**Login Screen**
<img width="1919" height="1034" alt="image" src="https://github.com/user-attachments/assets/5fbd5d55-c343-48ea-9d96-9dae56b0802f" />

**Employee Chat Portal**
<img width="1919" height="1023" alt="image" src="https://github.com/user-attachments/assets/c7cb65c4-9b61-4316-a91b-304e384ed510" />

**AI Response in Action**
<img width="1426" height="288" alt="image" src="https://github.com/user-attachments/assets/3ce92351-7e87-4931-85f4-4188c9c7848f" />
<img width="1918" height="1023" alt="image" src="https://github.com/user-attachments/assets/7cfa163a-b9e8-401d-9405-de1980d6fc67" />

**Agent View**
<img width="1919" height="1025" alt="image" src="https://github.com/user-attachments/assets/f8251dcd-3cdc-413c-b2bf-781f456e2009" />

**Admin View**
<img width="1919" height="1026" alt="image" src="https://github.com/user-attachments/assets/07f829fb-aaeb-46d6-b1ee-3a2115ca3b4f" />

---

## ✨ Features

| Feature | Description |
|---|---|
| 🔍 RAG-Powered IT Support | Answers employee questions using local SOPs indexed in ChromaDB with source citations |
| 🎫 Automated Ticketing | Handles password resets, ticket creation, and human agent escalation via LLM tool calling |
| 🛡️ Guardrails & Security | PII redaction, prompt-injection detection, and role-based access control |
| 🎭 Role-Based Portal | Separate views and permissions for Employee, Agent, and Admin roles |

---

## 📁 Project Structure

```
ai-has/
├── .streamlit/config.toml
├── backend/
│   ├── app/                    FastAPI app — DB, RAG, guardrails, LLM & tools
│   ├── data/sops/              IT SOP knowledge base files
│   ├── scripts/
│   │   ├── ingest_sops.py      Indexes SOPs into ChromaDB
│   │   └── smoke_llm.py        LLM connectivity smoke test
│   ├── tests/                  Backend & RAG/guardrail unit tests
│   ├── .env.example
│   ├── Dockerfile
│   └── requirements.txt
├── frontend/
│   ├── pages/                  Dashboard, Tickets, Action Log, Knowledge Base
│   ├── app.py                  Main chat & login portal
│   ├── api.py                  Backend API client
│   ├── theme.py                UI theme & queue loader
│   ├── nav.py                  Role-aware sidebar navigation
│   ├── Dockerfile
│   └── requirements.txt
├── tests/
│   └── test_frontend_smoke.py
├── docs/
│   └── screenshots/
├── legacy/ollama-prototype/    Earlier Flask prototype (archived)
├── docker-compose.yml
├── run.py                      Unified launcher
└── README.md
```

---

## 🔧 Prerequisites

🐍 Python 3.11 or 3.12 — [python.org](https://www.python.org/downloads/)

🤖 LLM Provider (choose one):

| Option | Setup |
|---|---|
| Ollama — Local & Free (Recommended) | Install [Ollama](https://ollama.com/download), run `ollama pull llama3.2`, make sure Ollama is running |
| Google Gemini — Cloud | Get a free API key from [Google AI Studio](https://aistudio.google.com/) |

---

## 🚀 Setup & Run

**1. Clone the repository**

```bash
git clone https://github.com/AnoAitsu/ai-has.git
cd ai-has
```

**2. Create a virtual environment and install dependencies**

Windows:
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r backend\requirements.txt -r frontend\requirements.txt
```

macOS / Linux:
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r backend/requirements.txt -r frontend/requirements.txt
```

**3. Configure environment variables**

```powershell
copy backend\.env.example backend\.env   # Windows
```
```bash
cp backend/.env.example backend/.env     # macOS / Linux
```

Open `backend/.env` and set the following:

| Variable | What to set |
|---|---|
| `SECRET_KEY` | Any long random string |
| `INTERNAL_API_KEY` | Any long random string |
| `LLM_PROVIDER` | `ollama` or `gemini` |
| `OLLAMA_MODEL` | `llama3.2` (if using Ollama) |
| `GEMINI_API_KEY` | Your API key (if using Gemini) |

**4. Index the knowledge base**

Run once before first launch. Downloads the ~80 MB embedding model on first run:

```bash
cd backend
python scripts/ingest_sops.py
cd ..
```

**5. Start the application**

```bash
python run.py
```

Both servers start and your browser opens automatically:

| Service | URL |
|---|---|
| 🏢 Helpdesk Portal | http://localhost:8501 |
| ⚙️ Backend API | http://localhost:8000 |
| 📖 Swagger / API Docs | http://localhost:8000/docs |

Optional flags:
```bash
python run.py --no-open   # start without opening the browser
python run.py --mock      # run frontend in offline mode (no backend or LLM needed)
```

---

## 👤 Demo Accounts

When `SEED_DEMO_USERS=true` (default), these accounts are available on the login screen:

| Email | Role | Access |
|---|---|---|
| employee@demo.com | Employee | Chat Portal |
| agent@demo.com | Agent | Chat + Tickets + Action Log |
| admin@demo.com | Admin | All pages including Dashboard & Knowledge Base |

---

## 🧪 Running Tests

```bash
pytest backend/tests/ tests/test_frontend_smoke.py -v
```

Expected: **123 tests passing** — 29 backend, 27 RAG/guardrails, 67 frontend smoke

---

## 🐳 Running with Docker

Make sure `backend/.env` exists, then from the project root:

```bash
docker compose up --build
```

| Service | URL |
|---|---|
| Frontend | http://localhost:8501 |
| Backend | http://localhost:8000 |

---

## 🔑 Environment Variables

| Variable | Default | Description |
|---|---|---|
| `LLM_PROVIDER` | `ollama` | `ollama` or `gemini` |
| `OLLAMA_BASE_URL` | `http://localhost:11434` | Ollama server URL |
| `OLLAMA_MODEL` | `llama3.2` | Ollama model name |
| `GEMINI_API_KEY` | *(required for gemini)* | Google AI Studio API key |
| `GEMINI_MODEL` | `gemini-2.0-flash-lite` | Gemini model name |
| `SECRET_KEY` | *(required)* | JWT signing key |
| `INTERNAL_API_KEY` | *(required)* | Internal API authentication key |
| `DATABASE_PATH` | `data/aihas.db` | SQLite database path |
| `SEED_DEMO_USERS` | `true` | Auto-create demo accounts on startup |
| `SIMILARITY_THRESHOLD` | `0.30` | Minimum RAG similarity score (0–1) |
| `LLM_TIMEOUT_SECONDS` | `60` | Seconds before LLM call times out |
| `INJECTION_LLM_CHECK` | `0` | Use LLM for prompt injection detection (set `1` to enable) |
