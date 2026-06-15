from __future__ import annotations
import json, zipfile
from pathlib import Path
from src.storage import dataframe_from_models

def agent_api_spec() -> dict:
    return {
        'name':'MemoryOps AI Agent Memory API',
        'version':'1.0.0',
        'endpoints':[
            {'method':'POST','path':'/memory/write','description':'Submit memory text for extraction, scoring, governance, and approval.'},
            {'method':'POST','path':'/memory/retrieve','description':'Retrieve approved memories relevant to a task/query.'},
            {'method':'POST','path':'/memory/forget','description':'Forget or expire an approved memory.'},
            {'method':'PATCH','path':'/memory/update','description':'Edit, pin, expire, or mark stale a memory.'},
            {'method':'GET','path':'/memory/audit','description':'Return audit events for memory actions.'}
        ]
    }

def markdown_summary(candidates, memories, conflicts, eval_results) -> str:
    approved=[m for m in memories if getattr(m,'status','') in {'approved','pinned'}]
    sensitive=[m for m in memories if getattr(m,'sensitivity','') in {'medium','high'}]
    open_conflicts=[c for c in conflicts if getattr(c,'status','')=='open']
    passed=[e for e in eval_results if getattr(e,'passed',False)]
    return f'''# MemoryOps AI Audit Summary

## Counts

- Candidate memories: {len(candidates)}
- Approved/pinned memories: {len(approved)}
- Sensitive approved memories: {len(sensitive)}
- Open conflicts: {len(open_conflicts)}
- Evaluation cases: {len(eval_results)}
- Evaluation passed: {len(passed)}

## Governance notes

MemoryOps AI uses local-first extraction, sensitivity detection, conflict detection, approval queues, retrieval, forgetting controls, and audit logs.

All sensitive or conflicting memories should be reviewed before operational use.
'''

def export_zip(zip_path: Path, candidates, memories, conflicts, audit_events, eval_results, api_spec: dict) -> Path:
    zip_path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path, 'w', compression=zipfile.ZIP_DEFLATED) as z:
        z.writestr('memory_candidates.csv', dataframe_from_models(candidates).to_csv(index=False))
        z.writestr('approved_memories.csv', dataframe_from_models(memories).to_csv(index=False))
        z.writestr('conflicts.csv', dataframe_from_models(conflicts).to_csv(index=False))
        z.writestr('audit_log.csv', dataframe_from_models(audit_events).to_csv(index=False))
        z.writestr('evaluation_results.csv', dataframe_from_models(eval_results).to_csv(index=False))
        z.writestr('agent_api_spec.json', json.dumps(api_spec, indent=2, default=str))
        z.writestr('memoryops_summary.md', markdown_summary(candidates, memories, conflicts, eval_results))
    return zip_path
