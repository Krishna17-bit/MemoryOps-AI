from __future__ import annotations
from datetime import datetime, timezone
from typing import Any, Literal
from uuid import uuid4
from pydantic import BaseModel, Field

MemoryType = Literal['preference','project_fact','decision','constraint','deadline','task','contact','sensitive_warning','tool_event','unknown']
MemoryStatus = Literal['candidate','approved','rejected','pinned','stale','expired','forgotten']
SensitivityLevel = Literal['none','low','medium','high']

def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()

def new_id(prefix: str) -> str:
    return f'{prefix}_{uuid4().hex[:12]}'

class Organization(BaseModel):
    org_id: str = Field(default_factory=lambda: new_id('org'))
    name: str
    created_at: str = Field(default_factory=now_iso)

class Workspace(BaseModel):
    workspace_id: str = Field(default_factory=lambda: new_id('ws'))
    org_id: str
    name: str
    created_at: str = Field(default_factory=now_iso)

class APIKeyRecord(BaseModel):
    key_id: str = Field(default_factory=lambda: new_id('key'))
    masked_key: str
    hashed_key: str
    org_id: str
    workspace_id: str = "all" # Scoped to a specific workspace_id or "all"
    name: str = "Default Token"
    status: Literal['active','revoked'] = 'active'
    created_at: str = Field(default_factory=now_iso)

class MemoryCandidate(BaseModel):
    candidate_id: str = Field(default_factory=lambda: new_id('cand'))
    org_id: str = 'default_org'
    workspace_id: str = 'default_workspace'
    text: str
    source: str = 'manual'
    subject: str = 'general'
    project: str = 'default'
    memory_type: MemoryType = 'unknown'
    importance: float = 0.5
    confidence: float = 0.5
    sensitivity: SensitivityLevel = 'none'
    sensitivity_reasons: list[str] = Field(default_factory=list)
    duplicate_score: float = 0.0
    conflict_score: float = 0.0
    recommended_action: str = 'review'
    extraction_reason: str = ''
    created_at: str = Field(default_factory=now_iso)

class MemoryRecord(BaseModel):
    memory_id: str = Field(default_factory=lambda: new_id('mem'))
    org_id: str = 'default_org'
    workspace_id: str = 'default_workspace'
    text: str
    subject: str = 'general'
    project: str = 'default'
    memory_type: MemoryType = 'unknown'
    status: MemoryStatus = 'approved'
    importance: float = 0.5
    confidence: float = 0.5
    sensitivity: SensitivityLevel = 'none'
    sensitivity_reasons: list[str] = Field(default_factory=list)
    source: str = 'manual'
    pinned: bool = False
    version: int = 1
    created_at: str = Field(default_factory=now_iso)
    updated_at: str = Field(default_factory=now_iso)
    expires_at: str | None = None
    notes: str = ''
    embedding: list[float] | None = None

class ConflictRecord(BaseModel):
    conflict_id: str = Field(default_factory=lambda: new_id('conf'))
    org_id: str = 'default_org'
    workspace_id: str = 'default_workspace'
    candidate_id: str = ''
    memory_id: str = ''
    candidate_text: str = ''
    existing_text: str = ''
    conflict_type: str = 'possible_duplicate'
    score: float = 0.0
    reason: str = ''
    status: str = 'open'
    created_at: str = Field(default_factory=now_iso)

class AuditEvent(BaseModel):
    event_id: str = Field(default_factory=lambda: new_id('audit'))
    org_id: str = 'default_org'
    workspace_id: str = 'default_workspace'
    action: str
    object_type: str
    object_id: str = ''
    actor: str = 'local_user'
    details: dict[str, Any] = Field(default_factory=dict)
    created_at: str = Field(default_factory=now_iso)

class RetrievalResult(BaseModel):
    memory_id: str
    text: str
    subject: str
    project: str
    memory_type: str
    status: str
    importance: float
    confidence: float
    sensitivity: str
    score: float
    reason: str

class EvalResult(BaseModel):
    case_id: str
    input: str
    expected_detection: str
    actual_detection: str
    passed: bool
    details: dict[str, Any] = Field(default_factory=dict)
