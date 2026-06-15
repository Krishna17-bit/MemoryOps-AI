from __future__ import annotations
import os
import json
from pathlib import Path
from typing import Literal
from fastapi import FastAPI, HTTPException, status, Depends
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import pandas as pd
from src.models import (
    MemoryCandidate, MemoryRecord, ConflictRecord, AuditEvent, Organization, Workspace, APIKeyRecord
)
from src.memory_engine import candidate_to_memory, retrieve_memories, get_embedding
from src.memory_graph import run_memory_graph
from src.auth import verify_api_key, APIKeyContext, seed_default_auth, hash_key
from src.db_adapter import (
    init_db_tables, save_memories, load_memories, save_candidates, load_candidates,
    save_conflicts, load_conflicts, save_audit_events, load_audit_events,
    delete_candidate, delete_memory, save_workspace, list_workspaces,
    save_api_key, list_api_keys, save_org
)

BASE_DIR = Path(__file__).resolve().parent.parent
OUTPUT_DIR = BASE_DIR / 'outputs'
DB_PATH = OUTPUT_DIR / 'memoryops.db'

app = FastAPI(
    title="MemoryOps AI Enterprise Server",
    description="Multi-tenant, governed memory layer REST API for AI agents.",
    version="1.1.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Seeding default records on app startup
@app.on_event("startup")
def startup_event():
    init_db_tables()
    dev_key = seed_default_auth()
    print("==================================================")
    print("MemoryOps AI Server started.")
    print(f"Default Development API Key: {dev_key}")
    print("Use this key in the 'X-API-Key' header for local calls.")
    print("==================================================")

# Request schemas
class ExtractRequest(BaseModel):
    text: str
    source: str = "api"
    workspace_id: str = "default_workspace"
    project: str = "" # Keep for UI backward compatibility

class RetrieveRequest(BaseModel):
    query: str
    workspace_id: str = "all"
    memory_type: str = "All"
    top_k: int = 8

class ConsolidateRequest(BaseModel):
    workspace_id: str = "default_workspace"

class DirectWriteRequest(BaseModel):
    text: str
    workspace_id: str = "default_workspace"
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

class CreateWorkspaceRequest(BaseModel):
    name: str

class CreateAPIKeyRequest(BaseModel):
    name: str
    workspace_id: str = "all" # Scope to all workspaces or a specific workspace_id

# Helper to log audits to DB
def log_audit(org_id: str, workspace_id: str, action: str, object_type: str, object_id: str = '', details: dict | None = None):
    event = AuditEvent(
        org_id=org_id,
        workspace_id=workspace_id,
        action=action,
        object_type=object_type,
        object_id=object_id,
        details=details or {}
    )
    save_audit_events(None, [event])
    return event

# Context Scoping Resolver
def resolve_workspace(request_ws: str, context: APIKeyContext) -> str:
    """Enforce token scoping. If key is scoped to a specific workspace, ignore requested workspace."""
    if context.workspace_id != "all":
        return context.workspace_id
    return request_ws

@app.get("/")
def read_root():
    return {"name": "MemoryOps AI Enterprise Server", "version": "1.1.0", "status": "online"}

@app.post("/api/v1/extract", status_code=status.HTTP_201_CREATED)
def extract_endpoint(payload: ExtractRequest, context: APIKeyContext = Depends(verify_api_key)):
    try:
        req_ws = payload.workspace_id
        if payload.project and payload.workspace_id == "default_workspace":
            req_ws = payload.project
            
        ws_id = resolve_workspace(req_ws, context)
        
        # Load active memories for duplicate/conflict detection
        memories = load_memories(None, org_id=context.org_id, workspace_id=ws_id)
        
        # Run extraction pipeline
        result = run_memory_graph(payload.text, existing_memories=memories, source=payload.source, default_project=ws_id)
        
        candidates = result['candidates']
        conflicts = result['conflicts']
        
        # Inject org and workspace details
        for c in candidates:
            c.org_id = context.org_id
            c.workspace_id = ws_id
            c.project = ws_id # For UI compatibility
        for conf in conflicts:
            conf.org_id = context.org_id
            conf.workspace_id = ws_id
            
        save_candidates(None, candidates)
        save_conflicts(None, conflicts)
        
        log_audit(
            org_id=context.org_id,
            workspace_id=ws_id,
            action="extract_candidates",
            object_type="memory_batch",
            details={
                "candidate_count": len(candidates),
                "conflict_count": len(conflicts),
                "source": payload.source,
                "api_key_name": context.key_name
            }
        )
        return {
            "candidates": [c.model_dump() for c in candidates],
            "conflicts": [c.model_dump() for c in conflicts]
        }
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/v1/candidates")
def list_candidates_endpoint(workspace_id: str = "all", context: APIKeyContext = Depends(verify_api_key)):
    ws_id = resolve_workspace(workspace_id, context)
    candidates = load_candidates(None, org_id=context.org_id, workspace_id=ws_id)
    return [c.model_dump() for c in candidates]

@app.post("/api/v1/candidates/{id}/approve")
def approve_candidate_endpoint(id: str, notes: str = "", context: APIKeyContext = Depends(verify_api_key)):
    # Load candidate
    candidates = load_candidates(None, org_id=context.org_id, workspace_id="all")
    match = [c for c in candidates if c.candidate_id == id]
    if not match:
        raise HTTPException(status_code=404, detail="Candidate not found")
    
    cand = match[0]
    
    # Enforce workspace constraints
    ws_id = resolve_workspace(cand.workspace_id, context)
    if cand.workspace_id != ws_id:
        raise HTTPException(status_code=403, detail="Not authorized to approve candidates for this workspace")
        
    mem = candidate_to_memory(cand, notes=notes)
    mem.org_id = context.org_id
    mem.workspace_id = ws_id
    
    save_memories(None, [mem])
    delete_candidate(id)
    
    log_audit(
        org_id=context.org_id,
        workspace_id=ws_id,
        action="approve_memory",
        object_type="memory",
        object_id=mem.memory_id,
        details={"candidate_id": id, "text": mem.text}
    )
    return mem.model_dump()

@app.post("/api/v1/candidates/{id}/reject")
def reject_candidate_endpoint(id: str, context: APIKeyContext = Depends(verify_api_key)):
    candidates = load_candidates(None, org_id=context.org_id, workspace_id="all")
    match = [c for c in candidates if c.candidate_id == id]
    if not match:
        raise HTTPException(status_code=404, detail="Candidate not found")
        
    cand = match[0]
    ws_id = resolve_workspace(cand.workspace_id, context)
    if cand.workspace_id != ws_id:
        raise HTTPException(status_code=403, detail="Not authorized to reject candidates for this workspace")
        
    delete_candidate(id)
    log_audit(context.org_id, ws_id, "reject_candidate", "candidate", id)
    return {"status": "rejected", "candidate_id": id}

@app.post("/api/v1/memories/write", status_code=status.HTTP_201_CREATED)
def write_memory_endpoint(payload: DirectWriteRequest, context: APIKeyContext = Depends(verify_api_key)):
    ws_id = resolve_workspace(payload.workspace_id, context)
    emb = get_embedding(payload.text)
    
    mem = MemoryRecord(
        org_id=context.org_id,
        workspace_id=ws_id,
        text=payload.text,
        project=ws_id, # Compatibility
        memory_type=payload.memory_type,
        subject=payload.subject,
        importance=payload.importance,
        confidence=payload.confidence,
        sensitivity=payload.sensitivity,
        notes=payload.notes,
        embedding=emb
    )
    save_memories(None, [mem])
    log_audit(context.org_id, ws_id, "write_memory_direct", "memory", mem.memory_id, details={"text": mem.text})
    return mem.model_dump()

@app.post("/api/v1/memories/retrieve")
def retrieve_endpoint(payload: RetrieveRequest, context: APIKeyContext = Depends(verify_api_key)):
    ws_id = resolve_workspace(payload.workspace_id, context)
    memories = load_memories(None, org_id=context.org_id, workspace_id=ws_id)
    
    results = retrieve_memories(
        query=payload.query,
        memories=memories,
        project=ws_id if ws_id != "all" else "All",
        top_k=payload.top_k
    )
    log_audit(
        org_id=context.org_id,
        workspace_id=ws_id,
        action="retrieve_memory",
        object_type="retrieval_query",
        details={"query": payload.query, "result_count": len(results)}
    )
    return [r.model_dump() for r in results]

@app.post("/api/v1/memories/consolidate")
def consolidate_memories_endpoint(payload: ConsolidateRequest, context: APIKeyContext = Depends(verify_api_key)):
    from src.consolidation import consolidate_workspace_memories
    ws_id = resolve_workspace(payload.workspace_id, context)
    if ws_id == "all":
        raise HTTPException(status_code=400, detail="Must specify a single workspace_id for consolidation, not 'all'")
    result = consolidate_workspace_memories(context.org_id, ws_id)
    return result

@app.patch("/api/v1/memories/{id}")
def update_memory_endpoint(id: str, payload: UpdateMemoryRequest, context: APIKeyContext = Depends(verify_api_key)):
    memories = load_memories(None, org_id=context.org_id, workspace_id="all")
    match = [m for m in memories if m.memory_id == id]
    if not match:
        raise HTTPException(status_code=404, detail="Memory record not found")
        
    mem = match[0]
    ws_id = resolve_workspace(mem.workspace_id, context)
    if mem.workspace_id != ws_id:
        raise HTTPException(status_code=403, detail="Not authorized to edit memories in this workspace")
        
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
    mem.updated_at = now_iso()
    
    save_memories(None, [mem])
    log_audit(context.org_id, ws_id, "edit_memory", "memory", id, details={"version": mem.version, "text_changed": text_changed})
    return mem.model_dump()

@app.delete("/api/v1/memories/{id}")
def delete_memory_endpoint(id: str, soft_delete: bool = True, context: APIKeyContext = Depends(verify_api_key)):
    memories = load_memories(None, org_id=context.org_id, workspace_id="all")
    match = [m for m in memories if m.memory_id == id]
    if not match:
        raise HTTPException(status_code=404, detail="Memory record not found")
        
    mem = match[0]
    ws_id = resolve_workspace(mem.workspace_id, context)
    if mem.workspace_id != ws_id:
        raise HTTPException(status_code=403, detail="Not authorized to delete memories in this workspace")
        
    if soft_delete:
        mem.status = "forgotten"
        save_memories(None, [mem])
        log_audit(context.org_id, ws_id, "forget_memory", "memory", id, details={"soft_delete": True})
    else:
        delete_memory(id)
        log_audit(context.org_id, ws_id, "forget_memory", "memory", id, details={"soft_delete": False})
        
    return {"status": "forgotten", "memory_id": id}

@app.get("/api/v1/audit")
def get_audit_endpoint(workspace_id: str = "all", context: APIKeyContext = Depends(verify_api_key)):
    ws_id = resolve_workspace(workspace_id, context)
    events = load_audit_events(None, org_id=context.org_id, workspace_id=ws_id)
    return [e.model_dump() for e in events]

# --- Admin API Key & Workspace Management Endpoints ---

@app.post("/api/v1/workspaces", status_code=status.HTTP_201_CREATED)
def create_workspace_endpoint(payload: CreateWorkspaceRequest, context: APIKeyContext = Depends(verify_api_key)):
    # Admin keys scoped to "all" can manage workspaces
    if context.workspace_id != "all":
        raise HTTPException(status_code=403, detail="Scoped API keys cannot create new workspaces.")
        
    ws = Workspace(org_id=context.org_id, name=payload.name)
    save_workspace(ws)
    log_audit(context.org_id, ws.workspace_id, "create_workspace", "workspace", ws.workspace_id, details={"name": ws.name})
    return ws.model_dump()

@app.get("/api/v1/workspaces")
def list_workspaces_endpoint(context: APIKeyContext = Depends(verify_api_key)):
    if context.workspace_id != "all":
        # Returns only their scoped workspace
        return [{"workspace_id": context.workspace_id, "org_id": context.org_id, "name": "Scoped Workspace"}]
        
    return list_workspaces(context.org_id)

@app.post("/api/v1/keys", status_code=status.HTTP_201_CREATED)
def create_api_key_endpoint(payload: CreateAPIKeyRequest, context: APIKeyContext = Depends(verify_api_key)):
    if context.workspace_id != "all":
        raise HTTPException(status_code=403, detail="Scoped API keys cannot generate new API keys.")
        
    import secrets
    raw_key = f"mops_{secrets.token_urlsafe(24)}"
    hashed = hash_key(raw_key)
    masked = f"mops_{raw_key[5:9]}...{raw_key[-4:]}"
    
    key_record = APIKeyRecord(
        org_id=context.org_id,
        workspace_id=payload.workspace_id,
        masked_key=masked,
        hashed_key=hashed,
        name=payload.name
    )
    save_api_key(key_record)
    log_audit(context.org_id, payload.workspace_id, "create_api_key", "api_key", key_record.key_id, details={"name": payload.name})
    
    return {
        "key_id": key_record.key_id,
        "name": key_record.name,
        "masked_key": key_record.masked_key,
        "status": key_record.status,
        "workspace_id": key_record.workspace_id,
        "api_key": raw_key, # Returned ONLY once on creation
        "warning": "Copy this API key now. It will not be shown again."
    }

@app.get("/api/v1/keys")
def list_api_keys_endpoint(context: APIKeyContext = Depends(verify_api_key)):
    if context.workspace_id != "all":
        raise HTTPException(status_code=403, detail="Scoped API keys cannot view org keys.")
    return list_api_keys(context.org_id)
