from __future__ import annotations
import re
from datetime import datetime, timedelta, timezone
from typing import Iterable
from rapidfuzz import fuzz
from src.models import ConflictRecord, MemoryCandidate, MemoryRecord, RetrievalResult

EMAIL_RE = re.compile(r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b')
PHONE_RE = re.compile(r'(\+?\d[\d\s\-().]{8,}\d)')
TOKEN_RE = re.compile(r'\b(?:sk|xoxb|ghp|pat|api|key|token|secret)[A-Za-z0-9_\-]{6,}\b', re.I)
MONEY_RE = re.compile(r'(\$|₹|€|£)\s?\d[\d,]*(?:\.\d+)?|\b\d[\d,]*\s?(?:usd|inr|eur|gbp|dollars|rupees)\b', re.I)
DATE_WORD_RE = re.compile(r'\b(today|tomorrow|monday|tuesday|wednesday|thursday|friday|saturday|sunday|deadline|due|by)\b', re.I)
SENSITIVE_TERMS = ['patient','health','medical','diagnosis','passport','password','secret','token','api key','bank','salary','ssn','aadhaar','credit card']
DECISION_TERMS = ['decided','decision','approved','release','agreed','finalized']
PREFERENCE_TERMS = ['prefer','preference','likes','style','tone','always','keep']
CONSTRAINT_TERMS = ['do not', "don't", 'never','avoid','must not','constraint']
TASK_TERMS = ['todo','task','need to','build','fix','add','create','implement']
TOOL_TERMS = ['tool:', 'created jira','github issue','slack','exported','uploaded']
UPDATE_TERMS = ['actually','update','updated','changed','change','instead','from','to']

def split_candidate_units(text: str) -> list[str]:
    normalized = text.replace('\r\n','\n').replace('\r','\n')
    chunks=[]
    for raw in normalized.split('\n'):
        line=raw.strip(' -•\t')
        if not line: continue
        if len(line)>420:
            chunks.extend([p.strip() for p in re.split(r'(?<=[.!?])\s+', line) if len(p.strip())>15])
        else:
            chunks.append(line)
    return chunks

def detect_sensitivity(text: str) -> tuple[str, list[str]]:
    reasons=[]; lower=text.lower()
    if EMAIL_RE.search(text): reasons.append('email')
    if PHONE_RE.search(text): reasons.append('phone')
    if TOKEN_RE.search(text): reasons.append('possible_secret_or_token')
    for term in SENSITIVE_TERMS:
        if term in lower: reasons.append(term.replace(' ','_'))
    if 'possible_secret_or_token' in reasons or 'password' in reasons or 'secret' in reasons or 'api_key' in reasons:
        return 'high', sorted(set(reasons))
    if reasons: return 'medium', sorted(set(reasons))
    if MONEY_RE.search(text): return 'low', ['financial_amount']
    return 'none', []

def classify_memory_type(text: str) -> tuple[str, str]:
    lower=text.lower()
    if any(t in lower for t in CONSTRAINT_TERMS): return 'constraint','contains constraint language'
    if any(t in lower for t in PREFERENCE_TERMS): return 'preference','contains preference language'
    if any(t in lower for t in DECISION_TERMS): return 'decision','contains decision/release/finalization language'
    if DATE_WORD_RE.search(text): return 'deadline','contains deadline/date language'
    if any(t in lower for t in TOOL_TERMS): return 'tool_event','contains tool or integration event'
    if any(t in lower for t in TASK_TERMS): return 'task','contains task/action language'
    if EMAIL_RE.search(text) or PHONE_RE.search(text): return 'contact','contains contact details'
    if 'project' in lower or 'client' in lower or 'budget' in lower: return 'project_fact','contains project/client fact language'
    return 'unknown','general text'

def infer_subject_project(text: str, default_project: str='default') -> tuple[str,str]:
    lower=text.lower(); project=default_project or 'default'; subject='general'
    for pattern in [r'\bfor\s+([A-Z][A-Za-z0-9_\- ]{2,40}?)(?:,|\sproject|\sonboarding|\sbudget|\sdeadline|\sMVP|\.)', r'\b([A-Z][A-Za-z0-9_\-]+)\s+project\b', r'\bclient\s+([A-Z][A-Za-z0-9_\- ]{2,40})(?:,|\.|\s)']:
        m=re.search(pattern,text)
        if m:
            candidate=m.group(1).strip()
            if candidate: project=candidate; break
    if 'budget' in lower: subject='budget'
    elif 'deadline' in lower or 'due' in lower: subject='deadline'
    elif 'prefer' in lower or 'style' in lower: subject='preference'
    elif 'release' in lower: subject='release'
    elif 'jira' in lower: subject='jira'
    elif 'slack' in lower: subject='slack'
    elif 'email' in lower: subject='contact'
    elif 'secret' in lower or 'token' in lower or 'api key' in lower: subject='secret_handling'
    return subject, project

def score_importance(text: str, memory_type: str, sensitivity: str) -> float:
    lower=text.lower(); score=0.35
    if memory_type in {'decision','constraint','deadline','project_fact'}: score+=0.25
    if memory_type in {'preference','task'}: score+=0.15
    if any(t in lower for t in ['must','deadline','budget','release','approved','do not','always','never']): score+=0.2
    if sensitivity in {'medium','high'}: score+=0.1
    if len(text)>180: score-=0.08
    return max(0.05,min(0.98,round(score,2)))

def score_confidence(text: str, memory_type: str) -> float:
    if len(text.strip())<20: return 0.35
    if memory_type=='unknown': return 0.45
    if ':' in text or any(k in text.lower() for k in ['remember','decided','prefer','deadline','budget','do not']): return 0.78
    return 0.62

def recommended_action(memory_type: str, sensitivity: str, importance: float) -> str:
    if sensitivity=='high': return 'review_or_reject_sensitive'
    if memory_type=='unknown' and importance<0.5: return 'reject_low_signal'
    if importance>=0.65: return 'approve_after_review'
    return 'review'

def extract_candidates(text: str, source: str='manual', default_project: str='default') -> list[MemoryCandidate]:
    candidates=[]
    for unit in split_candidate_units(text):
        if len(unit)<15: continue
        lower=unit.lower()
        if lower.startswith('agent: noted') or lower.startswith('agent: got it'): continue
        memory_type, reason=classify_memory_type(unit)
        sensitivity, reasons=detect_sensitivity(unit)
        subject, project=infer_subject_project(unit, default_project)
        importance=score_importance(unit, memory_type, sensitivity)
        confidence=score_confidence(unit, memory_type)
        candidates.append(MemoryCandidate(text=unit,source=source,subject=subject,project=project,memory_type=memory_type,importance=importance,confidence=confidence,sensitivity=sensitivity,sensitivity_reasons=reasons,recommended_action=recommended_action(memory_type,sensitivity,importance),extraction_reason=reason))
    return candidates

def detect_conflicts(candidates: Iterable[MemoryCandidate], memories: Iterable[MemoryRecord]) -> list[ConflictRecord]:
    conflicts=[]; memory_list=list(memories)
    for cand in candidates:
        for mem in memory_list:
            if mem.status in {'forgotten','expired'}: continue
            sim=fuzz.token_set_ratio(cand.text, mem.text)/100.0
            same_scope=(cand.project.lower()==mem.project.lower() and cand.subject.lower()==mem.subject.lower())
            lc=cand.text.lower(); lm=mem.text.lower()
            is_update=any(t in lc for t in UPDATE_TERMS)
            both_money=bool(MONEY_RE.search(cand.text) and MONEY_RE.search(mem.text))
            both_deadline='deadline' in lc and 'deadline' in lm
            if sim>=0.88:
                conflicts.append(ConflictRecord(candidate_id=cand.candidate_id,memory_id=mem.memory_id,candidate_text=cand.text,existing_text=mem.text,conflict_type='possible_duplicate',score=round(sim,2),reason='high fuzzy similarity with existing memory'))
            elif same_scope and (is_update or both_money or both_deadline):
                conflicts.append(ConflictRecord(candidate_id=cand.candidate_id,memory_id=mem.memory_id,candidate_text=cand.text,existing_text=mem.text,conflict_type='possible_contradiction_or_update',score=round(max(sim,0.72),2),reason='same project/subject with update, budget, or deadline language'))
    return conflicts

def update_candidate_risk_scores(candidates: list[MemoryCandidate], conflicts: list[ConflictRecord]) -> list[MemoryCandidate]:
    by_candidate={}
    for c in conflicts: by_candidate.setdefault(c.candidate_id,[]).append(c)
    for cand in candidates:
        related=by_candidate.get(cand.candidate_id,[])
        dup=[c.score for c in related if c.conflict_type=='possible_duplicate']
        con=[c.score for c in related if c.conflict_type!='possible_duplicate']
        cand.duplicate_score=round(max(dup),2) if dup else 0.0
        cand.conflict_score=round(max(con),2) if con else 0.0
        if cand.sensitivity=='high': cand.recommended_action='review_or_reject_sensitive'
        elif cand.conflict_score>=0.7: cand.recommended_action='review_conflict'
        elif cand.duplicate_score>=0.88: cand.recommended_action='reject_duplicate'
        elif cand.importance>=0.65 and cand.confidence>=0.6: cand.recommended_action='approve_after_review'
    return candidates

def candidate_to_memory(candidate: MemoryCandidate, notes: str='') -> MemoryRecord:
    expires_at=None
    if candidate.importance<0.45 and candidate.sensitivity=='none':
        expires_at=(datetime.now(timezone.utc)+timedelta(days=30)).isoformat()
    return MemoryRecord(text=candidate.text,subject=candidate.subject,project=candidate.project,memory_type=candidate.memory_type,status='approved',importance=candidate.importance,confidence=candidate.confidence,sensitivity=candidate.sensitivity,sensitivity_reasons=candidate.sensitivity_reasons,source=candidate.source,pinned=candidate.memory_type in {'decision','constraint'} and candidate.sensitivity!='high',expires_at=expires_at,notes=notes)

def retrieve_memories(query: str, memories: Iterable[MemoryRecord], project: str='All', memory_type: str='All', top_k: int=8) -> list[RetrievalResult]:
    q=query.lower().strip(); results=[]
    for mem in memories:
        if mem.status in {'forgotten','expired','rejected'}: continue
        if project!='All' and mem.project!=project: continue
        if memory_type!='All' and mem.memory_type!=memory_type: continue
        fuzzy=fuzz.token_set_ratio(q, mem.text.lower())/100.0 if q else 0.0
        score=(0.55*fuzzy)+(0.20*mem.importance)+(0.10*mem.confidence)+(0.15 if mem.project.lower() in q else 0)+(0.12 if mem.subject.lower() in q else 0)+(0.10 if mem.pinned else 0)
        if q and score<0.22: continue
        results.append(RetrievalResult(memory_id=mem.memory_id,text=mem.text,subject=mem.subject,project=mem.project,memory_type=mem.memory_type,status=mem.status,importance=mem.importance,confidence=mem.confidence,sensitivity=mem.sensitivity,score=round(min(score,1.0),3),reason=f'fuzzy={fuzzy:.2f}, importance={mem.importance:.2f}, confidence={mem.confidence:.2f}'))
    return sorted(results, key=lambda r:r.score, reverse=True)[:top_k]

def mark_stale_memories(memories: Iterable[MemoryRecord], stale_after_days: int=60) -> list[MemoryRecord]:
    now=datetime.now(timezone.utc); updated=[]
    for mem in memories:
        if mem.pinned or mem.status in {'forgotten','expired'}: updated.append(mem); continue
        try: updated_at=datetime.fromisoformat(mem.updated_at.replace('Z','+00:00'))
        except Exception: updated_at=now
        if (now-updated_at).days>=stale_after_days: mem.status='stale'
        updated.append(mem)
    return updated
