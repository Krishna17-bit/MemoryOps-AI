from __future__ import annotations
from typing import TypedDict
from src.memory_engine import detect_conflicts, extract_candidates, update_candidate_risk_scores
from src.models import ConflictRecord, MemoryCandidate, MemoryRecord
try:
    from langgraph.graph import END, StateGraph
except Exception:
    END = None
    StateGraph = None

class MemoryGraphState(TypedDict):
    text: str
    source: str
    default_project: str
    existing_memories: list[MemoryRecord]
    candidates: list[MemoryCandidate]
    conflicts: list[ConflictRecord]
    trace: list[dict]

def _extract_node(state: MemoryGraphState) -> MemoryGraphState:
    candidates = extract_candidates(state['text'], source=state.get('source','manual'), default_project=state.get('default_project','default'))
    state['candidates'] = candidates
    state['trace'].append({'step':'extract_candidates','status':'completed','count':len(candidates)})
    return state

def _conflict_node(state: MemoryGraphState) -> MemoryGraphState:
    conflicts = detect_conflicts(state['candidates'], state.get('existing_memories', []))
    state['conflicts'] = conflicts
    state['trace'].append({'step':'detect_conflicts','status':'completed','count':len(conflicts)})
    return state

def _risk_node(state: MemoryGraphState) -> MemoryGraphState:
    state['candidates'] = update_candidate_risk_scores(state['candidates'], state['conflicts'])
    state['trace'].append({'step':'score_memory_risks','status':'completed','count':len(state['candidates'])})
    return state

def run_memory_graph(text: str, existing_memories: list[MemoryRecord], source: str='manual', default_project: str='default') -> dict:
    initial_state: MemoryGraphState = {'text': text, 'source': source, 'default_project': default_project, 'existing_memories': existing_memories, 'candidates': [], 'conflicts': [], 'trace': []}
    if StateGraph is None:
        state = _extract_node(initial_state); state = _conflict_node(state); state = _risk_node(state); return state
    graph = StateGraph(MemoryGraphState)
    graph.add_node('extract_candidates', _extract_node)
    graph.add_node('detect_conflicts', _conflict_node)
    graph.add_node('score_memory_risks', _risk_node)
    graph.set_entry_point('extract_candidates')
    graph.add_edge('extract_candidates','detect_conflicts')
    graph.add_edge('detect_conflicts','score_memory_risks')
    graph.add_edge('score_memory_risks', END)
    return graph.compile().invoke(initial_state)
