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

---

## Quick demo

1. Run the app.
2. Open **Memory Inbox**.
3. Select **Use sample agent logs**.
4. Click **Extract candidate memories**.
5. Approve useful memories.
6. Open **Memory Store** to inspect approved memories.
7. Open **Conflict Center** to inspect duplicates/conflicts.
8. Open **Retrieval Playground** and search a task query.
9. Open **Policy Center** to inspect forgetting/safety policies.
10. Open **Evaluation Lab** and run memory tests.
11. Open **Export Center** to download an audit pack.

---

## Folder structure

```text
MemoryOps-AI/
├── app.py
├── README.md
├── requirements.txt
├── .env.example
├── .gitignore
├── run_windows.bat
├── run_mac_linux.sh
├── sample_data/
│   ├── agent_logs.txt
│   ├── memory_eval_cases.json
│   └── memory_policies.json
├── src/
│   ├── __init__.py
│   ├── models.py
│   ├── memory_engine.py
│   ├── memory_graph.py
│   ├── storage.py
│   ├── reporting.py
│   └── ui_styles.py
└── outputs/
    ├── memoryops.db
    └── memoryops_export_pack.zip
```

---

## Roadmap

- FastAPI server mode
- OpenAPI schema
- FAISS/Chroma semantic retrieval
- Postgres backend
- workspace/team memory
- role-based approvals
- Slack/Jira/GitHub connectors
- agent SDK
- memory compression
- automatic memory decay
- semantic contradiction detection
- hosted dashboard
- Docker deployment
- enterprise policy templates

---

## Safety
- Sensitive memories should require human approval.
- Local heuristic detection is not a legal/compliance guarantee.
- Production deployment should use access control, encryption, and retention policies.
