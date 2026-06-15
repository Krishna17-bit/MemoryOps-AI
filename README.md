# MemoryOps AI

**MemoryOps AI** is a local-first memory governance layer for AI agents. It helps agents remember the right things, forget the wrong things, detect stale or conflicting memories, protect sensitive data, and expose an auditable memory trail.

This is infrastructure for making AI agents reliable over long-running work.

---

## Problem

Most AI agents fail in production because they:

- forget important context
- remember irrelevant context
- retrieve stale information
- repeat previous work
- use contradictory memory
- leak sensitive data into prompts
- cannot explain why a memory was used
- lack human approval before storing persistent memory

MemoryOps AI solves this with structured memory, governance, approval, retrieval, forgetting, conflict detection, and auditability.

---

## Core workflow & Architecture

```mermaid
graph TD
    %% Define Styles
    classDef client fill:#312e81,stroke:#6366f1,stroke-width:2px,color:#ffffff;
    classDef server fill:#1e1b4b,stroke:#818cf8,stroke-width:2px,color:#ffffff;
    classDef db fill:#0f172a,stroke:#334155,stroke-width:2px,color:#cbd5e1;
    classDef ui fill:#311042,stroke:#c084fc,stroke-width:2px,color:#ffffff;

    %% Nodes
    Agent[AI Agent / Application]:::client
    API[FastAPI REST Server]:::server
    DB[(SQLite Storage)]:::db
    UI[Streamlit Admin Dashboard]:::ui
    LLM[LLM/Local Heuristics Engine]:::server
    Embed[OpenAI Embedding Generator]:::server

    %% Flow - Write/Extraction Path
    Agent -- "1. Upload Chat Logs / Transcripts<br>[POST /api/v1/extract]" --> API
    API -- "2. Extract and analyze text" --> LLM
    LLM -- "3. Classify, scan PII, score risks" --> LLM
    LLM -- "4. Save pending review" --> DB
    
    %% Human-in-the-loop Approval Path
    UI -- "5. Fetch pending queue" --> DB
    UI -- "6. Approve, Reject, or Edit memories" --> UI
    UI -- "7. Generate Vector Embeddings" --> Embed
    Embed -- "8. Save approved record" --> DB

    %% Retrieval Path
    Agent -- "9. Query Relevant Context<br>[POST /api/v1/memories/retrieve]" --> API
    API -- "10. Embed Query" --> Embed
    API -- "11. Cosine similarity & weighted scoring" --> DB
    DB -- "12. Return Context Prompt Payload" --> Agent

    %% Audits & Policies
    API -- "13. Log actions & apply decay policies" --> DB
```

---

## Features

### Memory Inbox

Candidate memories extracted from uploaded logs, pasted text, documents, tasks, tickets, and agent traces.

Each candidate includes memory text, type, subject, project, importance, confidence, sensitivity risk, conflict risk, duplicate risk, recommended action, and extraction reason.

### Memory Store

Approved memory database with filters for project, memory type, status, pinned state, stale memories, expired memories, and sensitive memories.

### Memory Governance

Supported actions:

- approve memory
- reject memory
- edit memory
- pin memory
- unpin memory
- expire memory
- forget/delete memory
- mark stale
- resolve conflict
- export audit trail

### Conflict Center

Detects duplicate and contradictory memories, especially project facts such as budget updates, deadline changes, preference changes, and stale instructions.

### Privacy and Safety Scanner

Detects likely email addresses, phone numbers, API keys, passwords/secrets, access tokens, financial terms, legal/compliance terms, and health-sensitive terms.

### Retrieval Playground

Search approved memories by keyword, fuzzy match, project, memory type, recency, importance, and status.

### Agent API Playground

Generates API-like payloads for write memory, retrieve memory, forget memory, update memory, and audit memory.

### Evaluation Lab

Runs tests for memory extraction, duplicate detection, conflict detection, sensitive data detection, retrieval relevance, forgetting behavior, and audit completeness.

### Export Center

Exports candidate memories, approved memories, conflicts, audit logs, evaluation results, agent API spec, SQLite outputs, Markdown summary, and ZIP audit pack.

---

## Why this matters

RAG retrieves from a mostly static knowledge base. Memory is different: it is dynamic, personal, time-aware, editable, and governed.

MemoryOps AI is designed for AI agencies, SaaS teams, support agents, sales agents, coding agents, research agents, internal operations agents, compliance-sensitive workflows, and enterprise AI governance teams.

---

## Tech stack

- Python
- Streamlit (Dashboard UI)
- FastAPI (REST API Backend)
- Uvicorn (ASGI Server)
- SQLite (Local database and vector store)
- OpenAI (Semantic vector embeddings & LLM memory extraction)
- Httpx (SDK client request library)
- Pandas (Data processing)
- Pydantic (Data schema models)
- Plotly (Data charts)
- RapidFuzz (Local fuzzy matching fallback)
- LangGraph (Agent pipelines trace)
- JSON/CSV/ZIP exports
---

## Run locally

### 1. Install dependencies & config env
```bash
# Set up virtual environment
python -m venv .venv
source .venv/bin/activate  # Or .\.venv\Scripts\activate on Windows

# Install packages
pip install -r requirements.txt

# Copy environment template
cp .env.example .env       # Or copy .env.example .env on Windows
```

### 2. Start the FastAPI REST Server (Port 8000)
```bash
uvicorn src.server:app --port 8000 --reload
```
Once started, you can explore the interactive API Swagger docs at `http://127.0.0.1:8000/docs`.

### 3. Start the Streamlit Dashboard UI (Port 8501)
```bash
streamlit run app.py
```

### 4. Run the Agent SDK Integration Demo
```bash
python example_agent_integration.py
```

### 5. Running with Docker Compose (FastAPI, Streamlit, and PostgreSQL)
If you have Docker and Docker Compose installed, you can boot up the entire stack (FastAPI server, Streamlit dashboard, and a PostgreSQL database) in a single command:
```bash
# Start all containers in background
docker-compose up --build -d
```
* The FastAPI server will be available at `http://localhost:8000` (Swagger docs at `/docs`).
* The Streamlit control panel will be available at `http://localhost:8501`.
* Seeding: The server automatically seeds a default organization and a developer key `memoryops_dev_key_123456` in PostgreSQL/SQLite on boot.

---

## Folder structure

```text
MemoryOps-AI/
├── app.py                      # Streamlit Admin Panel & Control Dashboard
├── Dockerfile                  # Production multi-stage Docker build config
├── docker-compose.yml          # Orchestration for FastAPI, Streamlit, & Postgres
├── README.md
├── requirements.txt            # Python dependencies (incl. sqlalchemy, psycopg2, fastapi)
├── .env.example
├── .gitignore
├── .dockerignore
├── example_agent_integration.py# End-to-end Python SDK verification script
├── sdk_js/                     # Node.js / TypeScript Client SDK
│   ├── index.ts
│   └── package.json
├── src/
│   ├── __init__.py
│   ├── models.py               # Pydantic schemas (Org, Workspace, Keys, Records)
│   ├── auth.py                 # SHA-256 API key authentication middleware
│   ├── db_adapter.py           # Database-agnostic adapter (SQLite / PostgreSQL)
│   ├── consolidation.py        # Workspace memory compaction/summarization module
│   ├── memory_engine.py        # Semantic vector retrieval & heuristic classifications
│   ├── memory_graph.py         # Candidate extraction LangGraph node logic
│   ├── reporting.py            # Markdown summary & export ZIP generators
│   └── ui_styles.py            # Premium dark-glass indigo dashboard stylesheet
└── outputs/
    ├── memoryops.db            # Local SQLite database (when not running Postgres)
    └── memoryops_export_pack.zip
```

---

## Roadmap

- [x] FastAPI server mode & OpenAPI schema docs
- [x] SQLite & PostgreSQL backend adapters
- [x] Organization/workspace multi-tenancy isolation
- [x] Auth and API Key scoped permissions
- [x] Vector/Semantic retrieval with cosine similarity
- [x] Python and TypeScript SDKs
- [x] Memory compression and compaction consolidation
- [x] Docker and Docker-Compose containerization setup
- [ ] Slack/Jira/GitHub connectors
- [ ] Automatic timed memory decay decay
- [ ] Semantic contradiction detection agent nodes
- [ ] Hosted multi-tenant cloud dashboard

---

## Safety & Compliance
- Sensitive memories (detected by local scans) require human reviewer approval inside the inbox.
- Local heuristics are not a strict legal guarantee; production setups should enforce TLS encryption, DB access controls, and strict workspace isolation.
