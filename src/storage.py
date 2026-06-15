from __future__ import annotations
import json, sqlite3
from pathlib import Path
from typing import Iterable
import pandas as pd
from src.models import AuditEvent, ConflictRecord, MemoryCandidate, MemoryRecord

def _json_dump(value) -> str:
    return json.dumps(value, ensure_ascii=False, default=str)

def _json_load(value):
    if value in (None, ''): return []
    try: return json.loads(value)
    except Exception: return []

def init_db(db_path: Path) -> None:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(db_path) as conn:
        conn.execute('CREATE TABLE IF NOT EXISTS memory_candidates (candidate_id TEXT PRIMARY KEY,text TEXT,source TEXT,subject TEXT,project TEXT,memory_type TEXT,importance REAL,confidence REAL,sensitivity TEXT,sensitivity_reasons TEXT,duplicate_score REAL,conflict_score REAL,recommended_action TEXT,extraction_reason TEXT,created_at TEXT)')
        conn.execute('CREATE TABLE IF NOT EXISTS memories (memory_id TEXT PRIMARY KEY,text TEXT,subject TEXT,project TEXT,memory_type TEXT,status TEXT,importance REAL,confidence REAL,sensitivity TEXT,sensitivity_reasons TEXT,source TEXT,pinned INTEGER,version INTEGER,created_at TEXT,updated_at TEXT,expires_at TEXT,notes TEXT,embedding TEXT)')
        conn.execute('CREATE TABLE IF NOT EXISTS conflicts (conflict_id TEXT PRIMARY KEY,candidate_id TEXT,memory_id TEXT,candidate_text TEXT,existing_text TEXT,conflict_type TEXT,score REAL,reason TEXT,status TEXT,created_at TEXT)')
        conn.execute('CREATE TABLE IF NOT EXISTS audit_log (event_id TEXT PRIMARY KEY,action TEXT,object_type TEXT,object_id TEXT,actor TEXT,details TEXT,created_at TEXT)')
        try:
            conn.execute('ALTER TABLE memories ADD COLUMN embedding TEXT')
        except sqlite3.OperationalError:
            pass

def save_candidates(db_path: Path, candidates: Iterable[MemoryCandidate]) -> None:
    init_db(db_path); rows=[]
    for c in candidates:
        d=c.model_dump(); d['sensitivity_reasons']=_json_dump(d.get('sensitivity_reasons',[])); rows.append(d)
    if not rows: return
    with sqlite3.connect(db_path) as conn:
        for row in rows:
            conn.execute('INSERT OR REPLACE INTO memory_candidates VALUES (:candidate_id,:text,:source,:subject,:project,:memory_type,:importance,:confidence,:sensitivity,:sensitivity_reasons,:duplicate_score,:conflict_score,:recommended_action,:extraction_reason,:created_at)', row)

def save_memories(db_path: Path, memories: Iterable[MemoryRecord]) -> None:
    init_db(db_path); rows=[]
    for m in memories:
        d=m.model_dump()
        d['sensitivity_reasons']=_json_dump(d.get('sensitivity_reasons',[]))
        d['pinned']=1 if d.get('pinned') else 0
        d['embedding']=_json_dump(d.get('embedding')) if d.get('embedding') is not None else None
        rows.append(d)
    if not rows: return
    with sqlite3.connect(db_path) as conn:
        for row in rows:
            conn.execute('INSERT OR REPLACE INTO memories VALUES (:memory_id,:text,:subject,:project,:memory_type,:status,:importance,:confidence,:sensitivity,:sensitivity_reasons,:source,:pinned,:version,:created_at,:updated_at,:expires_at,:notes,:embedding)', row)

def save_conflicts(db_path: Path, conflicts: Iterable[ConflictRecord]) -> None:
    init_db(db_path); rows=[c.model_dump() for c in conflicts]
    if not rows: return
    with sqlite3.connect(db_path) as conn:
        for row in rows:
            conn.execute('INSERT OR REPLACE INTO conflicts VALUES (:conflict_id,:candidate_id,:memory_id,:candidate_text,:existing_text,:conflict_type,:score,:reason,:status,:created_at)', row)

def save_audit_events(db_path: Path, events: Iterable[AuditEvent]) -> None:
    init_db(db_path); rows=[]
    for event in events:
        d=event.model_dump(); d['details']=_json_dump(d.get('details',{})); rows.append(d)
    if not rows: return
    with sqlite3.connect(db_path) as conn:
        for row in rows:
            conn.execute('INSERT OR REPLACE INTO audit_log VALUES (:event_id,:action,:object_type,:object_id,:actor,:details,:created_at)', row)

def load_memories(db_path: Path) -> list[MemoryRecord]:
    init_db(db_path)
    with sqlite3.connect(db_path) as conn:
        df=pd.read_sql_query('SELECT * FROM memories', conn)
    if df.empty: return []
    records=[]
    for row in df.to_dict(orient='records'):
        row['sensitivity_reasons']=_json_load(row.get('sensitivity_reasons'))
        row['pinned']=bool(row.get('pinned'))
        row['embedding']=_json_load(row.get('embedding')) if row.get('embedding') not in (None, '') else None
        records.append(MemoryRecord(**row))
    return records

def dataframe_from_models(items) -> pd.DataFrame:
    rows=[]
    for item in items:
        row=item.model_dump() if hasattr(item,'model_dump') else dict(item)
        for key,value in list(row.items()):
            if isinstance(value,(list,dict)): row[key]=json.dumps(value, ensure_ascii=False, default=str)
        rows.append(row)
    return pd.DataFrame(rows)
