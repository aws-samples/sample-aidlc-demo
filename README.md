# AI-DLC Demo — AI-Driven Development Lifecycle

An end-to-end demo showing how AI agents can automate the software development lifecycle — from requirements grooming through code generation, peer review, testing, and cleanup — with real changes applied to a live Travel Destinations booking app.

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                   React UI (localhost:3000)                  │
│   Requirements Board → Grooming → Dev → Review → Test → ♻️  │
└────────────────────────────┬────────────────────────────────┘
                             │ REST / WebSocket
┌────────────────────────────▼────────────────────────────────┐
│              Pipeline Orchestrator (localhost:8000)          │
│         FastAPI · Bedrock Claude 4.5 · AgentCore Memory     │
└────────────────────────────┬────────────────────────────────┘
                             │ Real file writes + HTTP tests
┌────────────────────────────▼────────────────────────────────┐
│        Travel Destinations App (localhost:8080)              │
│   52 destinations · 8 regions · FastAPI + SQLite             │
│   Auto-reloads when AI writes code · Cleanup restores       │
└─────────────────────────────────────────────────────────────┘
```

## What It Does

1. **Select requirements** from a board of 16 pre-defined features
2. **🚀 Start Grooming** — AI (Claude 4.5 via Bedrock) breaks requirements into developer tasks
3. **Review tasks** — select which tasks to develop
4. **✓ Approve & Start Development** — AI generates real Python + HTML code, writes files to the Travel Destinations app
5. **🔍 Peer Review** — AI reviews the generated code for quality and security
6. **🧪 Testing** — Real HTTP tests run against the live app at localhost:8080
7. **🔄 CleanUp** — Restores the app to its original state from backup

**Everything is real** — no simulations. Code is written to disk, the app auto-reloads, tests hit real endpoints, and cleanup restores from backup.

## Quick Start

### Prerequisites
- Python 3.12+
- Node.js 18+
- AWS credentials with Bedrock access (Claude Sonnet 4.5)

### 1. Start the Travel Destinations App
```bash
cd sample-repo
pip install -r requirements.txt
uvicorn src.app:app --host 0.0.0.0 --port 8080 --reload
# Open http://localhost:8080
```

### 2. Start the Backend Orchestrator
```bash
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pip install "bedrock-agentcore>=1.6.0" greenlet sqlalchemy aiosqlite httpx
AGENT_MODE=demo python -m uvicorn app.main:app --host 0.0.0.0 --port 8000
```

### 3. Start the Frontend
```bash
cd frontend
npm install
npm run dev -- --port 3000
# Open http://localhost:3000
```

## Pipeline Flow

```
Select Requirements → 🚀 Start Grooming → Review Tasks → ✓ Approve & Develop
    → 💻 Code Generation (real files) → 🔍 Peer Review → 🧪 Testing (real HTTP)
    → 🔄 CleanUp (restore from backup)
```

## Security Configuration

The following settings are **required for any non-local deployment** and strongly recommended even for shared demo environments. All are configured via environment variables — see `backend/.env.example` for the full list.

### API Authentication

Set `API_KEY` in the backend environment to enforce authentication on all REST endpoints and the WebSocket. When unset, auth is silently skipped (intentional for local dev/tests).

```bash
# Generate a secure key
python -c "import secrets; print(secrets.token_urlsafe(32))"

# backend/.env
API_KEY=<generated-key>

# frontend/.env (Vite reads VITE_* vars at build time)
VITE_API_KEY=<same-key>
```

### Bedrock Guardrails (Prompt Injection Protection)

The backend attaches a Bedrock Guardrail to every `converse()` call when `BEDROCK_GUARDRAIL_ID` is set. Without this, prompt injection defense relies on the edge input sanitizer alone.

**To enable:**
1. Create a Guardrail in the [Bedrock console](https://console.aws.amazon.com/bedrock/home#/guardrails) with content filters for harmful content and prompt attacks.
2. Set the env vars:

```bash
# backend/.env
BEDROCK_GUARDRAIL_ID=<your-guardrail-id>
BEDROCK_GUARDRAIL_VERSION=DRAFT   # or a published version number
```

### CORS Origins

Restrict which origins can call the backend. Defaults to `http://localhost:3000`.

```bash
# backend/.env
CORS_ALLOWED_ORIGINS=https://your-frontend-domain.com
```

### Rate Limiting

The in-memory rate limiter (10 requests / 60 s per IP on pipeline endpoints) is a demo-grade control. For production, add an API Gateway or WAF rate rule in front of the backend.

```bash
# Optionally tune the defaults
RATE_LIMIT_WINDOW_SEC=60
RATE_LIMIT_MAX_PER_WINDOW=10
```

### Dependency Vulnerability Scans

Run before any deployment or after adding/upgrading dependencies:

```bash
bash scripts/run-security-scans.sh
# Outputs to .pcsr-scans/ (gitignored)
```

## Project Structure

```
ai-dlc-demo/
├── frontend/                    # React UI (Vite)
│   └── src/
│       ├── App.jsx              # Main app — board, pipeline, task views
│       ├── api.js               # API client + WebSocket
│       └── index.css            # Styles + animations
├── backend/                     # FastAPI pipeline orchestrator
│   └── app/
│       ├── main.py              # API endpoints, seed requirements
│       ├── agent.py             # Pipeline orchestrator (stage sequencing)
│       ├── agentcore_client.py  # Bedrock calls + real file writes
│       ├── pipeline_memory.py   # AgentCore Memory integration
│       ├── sample_app_manager.py # File writes, HTTP tests, cleanup
│       └── requirement_generator.py # AI requirement generation
├── sample-repo/                 # Travel Destinations target app
│   └── src/
│       ├── app.py               # FastAPI app with auto-route discovery
│       ├── models.py            # SQLAlchemy models
│       ├── database.py          # SQLite async config
│       ├── seed_data.py         # 52 destinations with photos
│       ├── schemas.py           # Pydantic schemas
│       ├── templates/
│       │   └── index.html       # Storefront UI (modified by AI)
│       └── routes/              # API routes (new ones auto-discovered)
│           ├── products.py
│           ├── customers.py
│           ├── orders.py
│           └── dashboard.py
├── agents/                      # Strands agents for AgentCore
│   └── deploy/                  # Self-contained deployable agents
│       ├── requirements_agent/
│       ├── grooming_agent/
│       ├── developer_agent/
│       ├── code_review_agent/
│       ├── qa_agent/
│       └── deployment_agent/
└── mcp-server/                  # MCP tool server (Jira, Bitbucket, etc.)
```

## Key Features

### AI-Powered (No Simulation)
- **Grooming**: Claude 4.5 breaks requirements into tasks with story points
- **Code Generation**: Claude 4.5 writes real Python + HTML code
- **Code Review**: Claude 4.5 reviews code for quality, security, best practices
- **Requirement Generation**: AI generates new requirements from brief ideas

### Real Execution
- Generated code is written to `sample-repo/src/`
- Travel Destinations app auto-reloads via uvicorn `--reload`
- New API routes auto-discovered by `app.py`
- HTTP tests run against the live app at localhost:8080
- Cleanup restores all files from backup

### AgentCore Integration
- 6 Strands agents deployed on Amazon Bedrock AgentCore Runtime
- AgentCore Memory for inter-agent context sharing
- Real ARNs displayed in the UI pipeline tracker

## Deployed Agents (AgentCore)

| Agent | ARN | Role |
|-------|-----|------|
| Requirements | `ai_dlc_requirements-QKv39D6xDW` | Analyzes requirements |
| Grooming | `ai_dlc_grooming-T9ak2ZACoB` | Breaks into tasks |
| Developer | `ai_dlc_developer-9QvhfQE3sX` | Writes code |
| Code Review | `ai_dlc_code_review-zuxG3J71zc` | Reviews code |
| QA | `ai_dlc_qa-nBBOap3yT4` | Runs tests |
| Deployment | `ai_dlc_deployment-B7ZxQy5bYU` | Handles cleanup |

## Travel Destinations App

52 destinations across 8 regions with real photos:
- Europe, Asia, Americas, Africa, Oceania, Caribbean, Middle East, Adventure
- Each with name, description, price, availability, and matching photo
- Search, category filters, and responsive card grid

## Requirements Board (16 items)

**UI-only**: Dark Mode, Sort Options, Hover Details, Footer, Loading Skeleton, Detail Modal

**UI + Backend**: Featured Banner, Price Range Filter, Statistics Dashboard, Recently Viewed, Comparison, Quick Book, Newsletter, Map View, Wishlist Hearts, Rating Stars
