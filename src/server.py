from __future__ import annotations
import os
import sqlite3
import json
from pathlib import Path
from typing import Literal
from fastapi import FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
import pandas as pd
from src.models import MemoryCandidate, MemoryRecord, ConflictRecord, AuditEvent, RetrievalResult
from src.memory_graph import run_memory_graph
from src.memory_engine import candidate_to_memory, retrieve_memories, get_embedding
from src.storage import init_db, load_memories, save_memories, save_candidates, save_conflicts, save_audit_events

BASE_DIR = Path(__file__).resolve().parent.parent
OUTPUT_DIR = BASE_DIR / 'outputs'
DB_PATH = OUTPUT_DIR / 'memoryops.db'

init_db(DB_PATH)

app = FastAPI(
    title="MemoryOps AI Server",
    description="Local-first memory governance layer REST API for AI agents.",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Request/Response schemas
class ExtractRequest(BaseModel):
    text: str
    source: str = "api"
    project: str = "default"

class RetrieveRequest(BaseModel):
    query: str
    project: str = "All"
    memory_type: str = "All"
    top_k: int = 8

class DirectWriteRequest(BaseModel):
    text: str
    project: str = "default"
    memory_type: Literal['preference','project_fact','decision','constraint','deadline','task','contact','sensitive_warning','tool_event','unknown'] = "unknown"
    subject: str = "general"
    importance: float = 0.5
    confidence: float = 0.5
    sensitivity: Literal['none','low','medium','high'] = "none"
    notes: str = ""

class UpdateMemoryRequest(BaseModel):
    text: str | None = None
    pinned: bool | None = None
    status: str | None = None
    notes: str | None = None

# Helper to log audits to DB
def log_audit(action: str, object_type: str, object_id: str = '', details: dict | None = None):
    event = AuditEvent(action=action, object_type=object_type, object_id=object_id, details=details or {})
    save_audit_events(DB_PATH, [event])
    return event

@app.get("/")
def read_root():
    return {"name": "MemoryOps AI Server", "version": "1.0.0", "status": "online"}

@app.post("/api/v1/extract", status_code=status.HTTP_201_CREATED)
def extract_endpoint(payload: ExtractRequest):
    try:
        memories = load_memories(DB_PATH)
        result = run_memory_graph(payload.text, existing_memories=memories, source=payload.source, default_project=payload.project)
        candidates = result['candidates']
        conflicts = result['conflicts']
        
        save_candidates(DB_PATH, candidates)
        save_conflicts(DB_PATH, conflicts)
        
        log_audit(
            action="extract_candidates",
            object_type="memory_batch",
            details={
                "candidate_count": len(candidates),
                "conflict_count": len(conflicts),
                "source": payload.source,
                "project": payload.project
            }
        )
        return {
            "candidates": [c.model_dump() for c in candidates],
            "conflicts": [c.model_dump() for c in conflicts]
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/v1/candidates")
def list_candidates():
    with sqlite3.connect(DB_PATH) as conn:
        df = pd.read_sql_query('SELECT * FROM memory_candidates', conn)
    if df.empty:
        return []
    records = []
    for row in df.to_dict(orient='records'):
        if row.get('sensitivity_reasons'):
            try:
                row['sensitivity_reasons'] = json.loads(row['sensitivity_reasons'])
            except:
                row['sensitivity_reasons'] = []
        else:
            row['sensitivity_reasons'] = []
        records.append(row)
    return records

@app.post("/api/v1/candidates/{id}/approve")
def approve_candidate(id: str, notes: str = ""):
    with sqlite3.connect(DB_PATH) as conn:
        df = pd.read_sql_query('SELECT * FROM memory_candidates WHERE candidate_id = ?', conn, params=(id,))
    if df.empty:
        raise HTTPException(status_code=404, detail="Candidate not found")
    
    row = df.to_dict(orient='records')[0]
    if row.get('sensitivity_reasons'):
        try:
            row['sensitivity_reasons'] = json.loads(row['sensitivity_reasons'])
        except:
            row['sensitivity_reasons'] = []
    else:
        row['sensitivity_reasons'] = []
    
    cand = MemoryCandidate(**row)
    mem = candidate_to_memory(cand, notes=notes)
    
    save_memories(DB_PATH, [mem])
    
    # Remove from candidates
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute('DELETE FROM memory_candidates WHERE candidate_id = ?', (id,))
        
    log_audit("approve_memory", "memory", mem.memory_id, details={"candidate_id": id, "text": mem.text})
    return mem.model_dump()

@app.post("/api/v1/candidates/{id}/reject")
def reject_candidate(id: str):
    with sqlite3.connect(DB_PATH) as conn:
        cursor = conn.cursor()
        cursor.execute('DELETE FROM memory_candidates WHERE candidate_id = ?', (id,))
        if cursor.rowcount == 0:
            raise HTTPException(status_code=404, detail="Candidate not found")
    log_audit("reject_candidate", "candidate", id)
    return {"status": "rejected", "candidate_id": id}

@app.post("/api/v1/memories/write", status_code=status.HTTP_201_CREATED)
def write_memory(payload: DirectWriteRequest):
    emb = get_embedding(payload.text)
    mem = MemoryRecord(
        text=payload.text,
        project=payload.project,
        memory_type=payload.memory_type,
        subject=payload.subject,
        importance=payload.importance,
        confidence=payload.confidence,
        sensitivity=payload.sensitivity,
        notes=payload.notes,
        embedding=emb
    )
    save_memories(DB_PATH, [mem])
    log_audit("write_memory_direct", "memory", mem.memory_id, details={"text": mem.text, "project": mem.project})
    return mem.model_dump()

@app.post("/api/v1/memories/retrieve")
def retrieve_endpoint(payload: RetrieveRequest):
    memories = load_memories(DB_PATH)
    results = retrieve_memories(
        query=payload.query,
        memories=memories,
        project=payload.project,
        memory_type=payload.memory_type,
        top_k=payload.top_k
    )
    log_audit("retrieve_memory", "retrieval_query", details={"query": payload.query, "project": payload.project, "result_count": len(results)})
    return [r.model_dump() for r in results]

@app.patch("/api/v1/memories/{id}")
def update_memory(id: str, payload: UpdateMemoryRequest):
    memories = load_memories(DB_PATH)
    match = [m for m in memories if m.memory_id == id]
    if not match:
        raise HTTPException(status_code=404, detail="Memory record not found")
    
    mem = match[0]
    text_changed = False
    if payload.text is not None and payload.text != mem.text:
        mem.text = payload.text
        text_changed = True
    if payload.pinned is not None:
        mem.pinned = payload.pinned
        mem.status = 'pinned' if mem.pinned else 'approved'
    if payload.status is not None:
        mem.status = payload.status
    if payload.notes is not None:
        mem.notes = payload.notes
        
    if text_changed:
        mem.embedding = get_embedding(mem.text)
        
    mem.version += 1
    # Update timestamp
    mem.updated_at = datetime.now(timezone.utc).isoformat()
    
    save_memories(DB_PATH, [mem])
    log_audit("edit_memory", "memory", id, details={"version": mem.version, "text_changed": text_changed})
    return mem.model_dump()

@app.delete("/api/v1/memories/{id}")
def delete_memory(id: str, soft_delete: bool = True):
    memories = load_memories(DB_PATH)
    match = [m for m in memories if m.memory_id == id]
    if not match:
        raise HTTPException(status_code=404, detail="Memory record not found")
        
    mem = match[0]
    if soft_delete:
        mem.status = "forgotten"
        save_memories(DB_PATH, [mem])
        log_audit("forget_memory", "memory", id, details={"soft_delete": True})
    else:
        with sqlite3.connect(DB_PATH) as conn:
            conn.execute("DELETE FROM memories WHERE memory_id = ?", (id,))
        log_audit("forget_memory", "memory", id, details={"soft_delete": False})
        
    return {"status": "forgotten", "memory_id": id}

@app.get("/api/v1/audit")
def get_audit():
    with sqlite3.connect(DB_PATH) as conn:
        df = pd.read_sql_query('SELECT * FROM audit_log ORDER BY created_at DESC', conn)
    if df.empty:
        return []
    records = []
    for row in df.to_dict(orient='records'):
        if row.get('details'):
            try:
                row['details'] = json.loads(row['details'])
            except:
                row['details'] = {}
        else:
            row['details'] = {}
        records.append(row)
    return records
