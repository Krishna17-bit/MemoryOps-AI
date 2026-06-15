# MemoryOps AI

**MemoryOps AI** is a local-first memory governance layer for AI agents. It helps agents remember the right things, forget the wrong things, detect stale or conflicting memories, protect sensitive data, and expose an auditable memory trail.

This is not another chatbot. It is infrastructure for making AI agents reliable over long-running work.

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

## Core workflow

```text
Conversation / document / agent run
→ candidate memory extraction
→ memory type classification
→ importance + confidence scoring
→ PII/secrets/sensitive-data scan
→ conflict and duplicate detection
→ human approval queue
→ approved memory store
→ retrieval playground
→ edit / pin / expire / forget
→ full audit trail
→ evaluation lab
→ export pack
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
- Streamlit
- SQLite
- Pandas
- Pydantic
- Plotly
- RapidFuzz
- LangGraph
- JSON/CSV/ZIP exports
- optional AI provider keys

The app works locally without paid API subscriptions.

---

## Run locally

### Windows

```powershell
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
streamlit run app.py
```

### macOS / Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
streamlit run app.py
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

## Suggested GitHub repo name

```text
MemoryOps-AI
```

## Suggested GitHub description

```text
Local-first memory governance layer for AI agents with memory extraction, approval queues, conflict detection, privacy scanning, retrieval, forgetting policies, audit logs, evaluation, and export packs.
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

- `.env` is ignored by Git.
- API keys should never be committed.
- Sensitive memories should require human approval.
- Local heuristic detection is not a legal/compliance guarantee.
- Production deployment should use access control, encryption, and retention policies.
