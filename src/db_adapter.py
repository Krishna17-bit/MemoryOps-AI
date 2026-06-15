from __future__ import annotations
import os
import json
from pathlib import Path
from typing import Iterable
from sqlalchemy import (
    create_engine, MetaData, Table, Column, String, Float, Integer, Text,
    select, insert, update, delete
)
from src.models import (
    Organization, Workspace, APIKeyRecord, MemoryCandidate, MemoryRecord, ConflictRecord, AuditEvent
)

# Load environment variable with SQLite fallback
db_url = os.getenv("DATABASE_URL", "")
if not db_url:
    # Ensure outputs directory exists
    base_dir = Path(__file__).resolve().parent.parent
    outputs_dir = base_dir / 'outputs'
    outputs_dir.mkdir(exist_ok=True)
    db_path = outputs_dir / 'memoryops.db'
    db_url = f"sqlite:///{db_path}"

# For PostgreSQL, ensure proper dialect adapter is configured
if db_url.startswith("postgres://"):
    db_url = db_url.replace("postgres://", "postgresql://", 1)

engine = create_engine(db_url, pool_pre_ping=True)
metadata = MetaData()

# Define SQLAlchemy schema structures
organizations = Table(
    'organizations', metadata,
    Column('org_id', String(50), primary_key=True),
    Column('name', String(100)),
    Column('created_at', String(50))
)

workspaces = Table(
    'workspaces', metadata,
    Column('workspace_id', String(50), primary_key=True),
    Column('org_id', String(50)),
    Column('name', String(100)),
    Column('created_at', String(50))
)

api_keys = Table(
    'api_keys', metadata,
    Column('key_id', String(50), primary_key=True),
    Column('masked_key', String(50)),
    Column('hashed_key', String(128)),
    Column('org_id', String(50)),
    Column('workspace_id', String(50)),
    Column('name', String(100)),
    Column('status', String(20)),
    Column('created_at', String(50))
)

memories = Table(
    'memories', metadata,
    Column('memory_id', String(50), primary_key=True),
    Column('org_id', String(50)),
    Column('workspace_id', String(50)),
    Column('text', Text),
    Column('subject', String(100)),
    Column('project', String(100)),
    Column('memory_type', String(50)),
    Column('status', String(50)),
    Column('importance', Float),
    Column('confidence', Float),
    Column('sensitivity', String(20)),
    Column('sensitivity_reasons', Text),
    Column('source', String(50)),
    Column('pinned', Integer),
    Column('version', Integer),
    Column('created_at', String(50)),
    Column('updated_at', String(50)),
    Column('expires_at', String(50), nullable=True),
    Column('notes', Text),
    Column('embedding', Text, nullable=True)
)

memory_candidates = Table(
    'memory_candidates', metadata,
    Column('candidate_id', String(50), primary_key=True),
    Column('org_id', String(50)),
    Column('workspace_id', String(50)),
    Column('text', Text),
    Column('source', String(50)),
    Column('subject', String(100)),
    Column('project', String(100)),
    Column('memory_type', String(50)),
    Column('importance', Float),
    Column('confidence', Float),
    Column('sensitivity', String(20)),
    Column('sensitivity_reasons', Text),
    Column('duplicate_score', Float),
    Column('conflict_score', Float),
    Column('recommended_action', String(50)),
    Column('extraction_reason', Text),
    Column('created_at', String(50))
)

conflicts = Table(
    'conflicts', metadata,
    Column('conflict_id', String(50), primary_key=True),
    Column('org_id', String(50)),
    Column('workspace_id', String(50)),
    Column('candidate_id', String(50)),
    Column('memory_id', String(50)),
    Column('candidate_text', Text),
    Column('existing_text', Text),
    Column('conflict_type', String(50)),
    Column('score', Float),
    Column('reason', Text),
    Column('status', String(20)),
    Column('created_at', String(50))
)

audit_log = Table(
    'audit_log', metadata,
    Column('event_id', String(50), primary_key=True),
    Column('org_id', String(50)),
    Column('workspace_id', String(50)),
    Column('action', String(50)),
    Column('object_type', String(50)),
    Column('object_id', String(50)),
    Column('actor', String(50)),
    Column('details', Text),
    Column('created_at', String(50))
)

from sqlalchemy import inspect, text

def init_db_tables() -> None:
    """Creates database schema tables if they do not exist, and migrates existing ones."""
    metadata.create_all(engine)
    
    # Run auto-migrations to add org_id and workspace_id to older tables if they exist
    inspector = inspect(engine)
    with engine.begin() as conn:
        for table_name in ['memories', 'memory_candidates', 'conflicts', 'audit_log']:
            columns = [c['name'] for c in inspector.get_columns(table_name)]
            if 'org_id' not in columns:
                try:
                    conn.execute(text(f"ALTER TABLE {table_name} ADD COLUMN org_id VARCHAR(50) DEFAULT 'default_org'"))
                except Exception as e:
                    print(f"Migration error (org_id in {table_name}): {e}")
            if 'workspace_id' not in columns:
                try:
                    conn.execute(text(f"ALTER TABLE {table_name} ADD COLUMN workspace_id VARCHAR(50) DEFAULT 'default_workspace'"))
                except Exception as e:
                    print(f"Migration error (workspace_id in {table_name}): {e}")

# Database-agnostic upsert helper
def _upsert_row(conn, table, pkey_col: str, pkey_val: str, values: dict):
    select_stmt = select(table.c[pkey_col]).where(table.c[pkey_col] == pkey_val)
    res = conn.execute(select_stmt).fetchone()
    if res:
        update_stmt = update(table).where(table.c[pkey_col] == pkey_val).values(values)
        conn.execute(update_stmt)
    else:
        insert_stmt = insert(table).values(values)
        conn.execute(insert_stmt)

def save_org(org: Organization) -> None:
    init_db_tables()
    with engine.begin() as conn:
        _upsert_row(conn, organizations, 'org_id', org.org_id, org.model_dump())

def get_org(org_id: str) -> dict | None:
    init_db_tables()
    with engine.begin() as conn:
        res = conn.execute(select(organizations).where(organizations.c.org_id == org_id)).fetchone()
        return dict(res._mapping) if res else None

def list_orgs() -> list[dict]:
    init_db_tables()
    with engine.begin() as conn:
        res = conn.execute(select(organizations)).fetchall()
        return [dict(r._mapping) for r in res]

def save_workspace(ws: Workspace) -> None:
    init_db_tables()
    with engine.begin() as conn:
        _upsert_row(conn, workspaces, 'workspace_id', ws.workspace_id, ws.model_dump())

def list_workspaces(org_id: str) -> list[dict]:
    init_db_tables()
    with engine.begin() as conn:
        res = conn.execute(select(workspaces).where(workspaces.c.org_id == org_id)).fetchall()
        return [dict(r._mapping) for r in res]

def save_api_key(key: APIKeyRecord) -> None:
    init_db_tables()
    with engine.begin() as conn:
        _upsert_row(conn, api_keys, 'key_id', key.key_id, key.model_dump())

def get_api_key_by_hash(hashed: str) -> dict | None:
    init_db_tables()
    with engine.begin() as conn:
        res = conn.execute(select(api_keys).where(api_keys.c.hashed_key == hashed)).fetchone()
        return dict(res._mapping) if res else None

def list_api_keys(org_id: str) -> list[dict]:
    init_db_tables()
    with engine.begin() as conn:
        res = conn.execute(select(api_keys).where(api_keys.c.org_id == org_id)).fetchall()
        return [dict(r._mapping) for r in res]

def save_memories(db_path: Path | None, items: Iterable[MemoryRecord]) -> None:
    init_db_tables()
    with engine.begin() as conn:
        for m in items:
            d = m.model_dump()
            d['sensitivity_reasons'] = json.dumps(d.get('sensitivity_reasons', []))
            d['pinned'] = 1 if d.get('pinned') else 0
            d['embedding'] = json.dumps(d.get('embedding')) if d.get('embedding') is not None else None
            _upsert_row(conn, memories, 'memory_id', m.memory_id, d)

def load_memories(db_path: Path | None, org_id: str = "default_org", workspace_id: str = "all") -> list[MemoryRecord]:
    init_db_tables()
    with engine.begin() as conn:
        stmt = select(memories).where(memories.c.org_id == org_id)
        if workspace_id != "all":
            stmt = stmt.where(memories.c.workspace_id == workspace_id)
        res = conn.execute(stmt).fetchall()
        
    records = []
    for r in res:
        row = dict(r._mapping)
        try:
            row['sensitivity_reasons'] = json.loads(row['sensitivity_reasons'])
        except:
            row['sensitivity_reasons'] = []
        row['pinned'] = bool(row.get('pinned'))
        try:
            row['embedding'] = json.loads(row['embedding']) if row.get('embedding') else None
        except:
            row['embedding'] = None
        records.append(MemoryRecord(**row))
    return records

def save_candidates(db_path: Path | None, items: Iterable[MemoryCandidate]) -> None:
    init_db_tables()
    with engine.begin() as conn:
        for c in items:
            d = c.model_dump()
            d['sensitivity_reasons'] = json.dumps(d.get('sensitivity_reasons', []))
            _upsert_row(conn, memory_candidates, 'candidate_id', c.candidate_id, d)

def load_candidates(db_path: Path | None, org_id: str = "default_org", workspace_id: str = "all") -> list[MemoryCandidate]:
    init_db_tables()
    with engine.begin() as conn:
        stmt = select(memory_candidates).where(memory_candidates.c.org_id == org_id)
        if workspace_id != "all":
            stmt = stmt.where(memory_candidates.c.workspace_id == workspace_id)
        res = conn.execute(stmt).fetchall()
        
    records = []
    for r in res:
        row = dict(r._mapping)
        try:
            row['sensitivity_reasons'] = json.loads(row['sensitivity_reasons'])
        except:
            row['sensitivity_reasons'] = []
        records.append(MemoryCandidate(**row))
    return records

def delete_candidate(cand_id: str) -> None:
    init_db_tables()
    with engine.begin() as conn:
        conn.execute(delete(memory_candidates).where(memory_candidates.c.candidate_id == cand_id))

def delete_memory(mem_id: str) -> None:
    init_db_tables()
    with engine.begin() as conn:
        conn.execute(delete(memories).where(memories.c.memory_id == mem_id))

def save_conflicts(db_path: Path | None, items: Iterable[ConflictRecord]) -> None:
    init_db_tables()
    with engine.begin() as conn:
        for c in items:
            _upsert_row(conn, conflicts, 'conflict_id', c.conflict_id, c.model_dump())

def load_conflicts(db_path: Path | None, org_id: str = "default_org", workspace_id: str = "all") -> list[ConflictRecord]:
    init_db_tables()
    with engine.begin() as conn:
        stmt = select(conflicts).where(conflicts.c.org_id == org_id)
        if workspace_id != "all":
            stmt = stmt.where(conflicts.c.workspace_id == workspace_id)
        res = conn.execute(stmt).fetchall()
    return [ConflictRecord(**dict(r._mapping)) for r in res]

def save_audit_events(db_path: Path | None, items: Iterable[AuditEvent]) -> None:
    init_db_tables()
    with engine.begin() as conn:
        for event in items:
            d = event.model_dump()
            d['details'] = json.dumps(d.get('details', {}))
            _upsert_row(conn, audit_log, 'event_id', event.event_id, d)

def load_audit_events(db_path: Path | None, org_id: str = "default_org", workspace_id: str = "all") -> list[AuditEvent]:
    init_db_tables()
    with engine.begin() as conn:
        stmt = select(audit_log).where(audit_log.c.org_id == org_id)
        if workspace_id != "all":
            stmt = stmt.where(audit_log.c.workspace_id == workspace_id)
        stmt = stmt.order_by(audit_log.c.created_at.desc())
        res = conn.execute(stmt).fetchall()
        
    records = []
    for r in res:
        row = dict(r._mapping)
        try:
            row['details'] = json.loads(row['details'])
        except:
            row['details'] = {}
        records.append(AuditEvent(**row))
    return records
