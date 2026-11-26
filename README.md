# AI-HAS — AI Helpdesk Assistant System

An AI-powered IT Helpdesk portal built with **FastAPI**, **Streamlit**, **ChromaDB** (RAG), and **Ollama** (local LLM) or **Google Gemini** (cloud LLM).

## Features

- **RAG-Powered IT Support**: Answers employee questions using local Standard Operating Procedures (`backend/data/sops/`) indexed in ChromaDB with `all-MiniLM-L6-v2` embeddings and source citations.
- **Automated Actions & Ticketing**: Handles password resets, support ticket creation, and human agent escalation via structured LLM tool calling.
- **Guardrails & Security**: Automatic PII redaction (emails, phone numbers, card numbers, employee IDs), prompt-injection detection, and role-based access control (`employee`, `agent`, `admin`).
- **Role-Based Web Portal**:
  - **Employee**: Chat portal with conversation history and one-click human escalation.
  - **Agent**: Ticket management and action audit log.
  - **Admin**: KPI metrics dashboard, ticket management, action log, and Knowledge Base SOP uploader/re-indexer.

---

## Project Structure

```text
ai-has/
├── .streamlit/config.toml      # Streamlit theme & navigation config
├── backend/
│   ├── app/                    # FastAPI app, DB, RAG, guardrails, LLM & tools
│   ├── data/sops/              # IT SOP markdown/text knowledge base files
│   ├── scripts/                # ingest_sops.py & smoke_llm.py
│   ├── tests/                  # Backend & RAG/guardrail unit tests
│   ├── .env.example            # Environment variable template
│   ├── Dockerfile
│   └── requirements.txt
├── frontend/
│   ├── pages/                  # Dashboard, Tickets, Action Log, Knowledge Base
│   ├── app.py                  # Main chat & login portal
│   ├── api.py                  # Backend API client (+ offline mock mode)
│   ├── theme.py                # UI styling & queue loader
│   ├── nav.py                  # Role-aware sidebar navigation
│   ├── Dockerfile
│   └── requirements.txt
├── tests/                      # Streamlit frontend smoke tests
├── docs/                       # Status & migration documentation
├── legacy/ollama-prototype/    # Earlier Flask prototype (archived)
├── docker-compose.yml
└── run.py                      # Unified launcher for backend + frontend
```

---

## Prerequisites

1. **Python 3.11 or 3.12** ([python.org](https://www.python.org/downloads/))
2. **LLM Provider** (choose one):
   - **Option A — Local & Free (Recommended): [Ollama](https://ollama.com/download)**
     ```bash
     ollama pull llama3.2
     ```
     Make sure Ollama is running (`ollama serve` or the Ollama desktop app).
   - **Option B — Cloud: Google Gemini API Key**
     Get a key from [Google AI Studio](https://aistudio.google.com/).

---

## Setup & Run Locally

### 1. Clone the repository
```bash
git clone <your-repo-url>
cd ai-has
```

### 2. Create a virtual environment & install dependencies
**Windows (PowerShell):**
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r backend\requirements.txt -r frontend\requirements.txt
```

**macOS / Linux:**
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r backend/requirements.txt -r frontend/requirements.txt
```

### 3. Configure environment variables
Copy the example env file and edit it:
```powershell
# Windows
copy backend\.env.example backend\.env
```
```bash
# macOS / Linux
cp backend/.env.example backend/.env
```
In `backend/.env`, set:
- `SECRET_KEY` and `INTERNAL_API_KEY` to random strings
- `LLM_PROVIDER=ollama` (with `OLLAMA_MODEL=llama3.2`) **or** `LLM_PROVIDER=gemini` (with `GEMINI_API_KEY=...`)

### 4. Index the Knowledge Base SOPs
Run once before first launch (downloads the ~80 MB local embedding model on first run):
```bash
cd backend
python scripts/ingest_sops.py
cd ..
```

### 5. Start the application
```bash
python run.py
```
This starts both servers and opens your browser:
- **Helpdesk Portal (Streamlit)**: `http://localhost:8501`
- **Backend API & Dashboard**: `http://localhost:8000` (`http://localhost:8000/docs` for Swagger UI)

Optional launch flags:
- `python run.py --no-open` — start without auto-opening a browser tab
- `python run.py --mock` — run the frontend in offline mock mode (no backend/LLM required)

---

## Demo Accounts

When `SEED_DEMO_USERS=true` (default), three demo accounts are available on the login screen:
- `employee@demo.com` — Employee (Chat Portal)
- `agent@demo.com` — Agent (Chat + Tickets + Action Log)
- `admin@demo.com` — Admin (All pages including Dashboard & Knowledge Base)

---

## Running Tests

```bash
pytest backend/tests/ tests/test_frontend_smoke.py -v
```

---

## Running with Docker

Ensure `backend/.env` exists, then from the project root:
```bash
docker compose up --build
```
- Frontend: `http://localhost:8501`
- Backend: `http://localhost:8000`
