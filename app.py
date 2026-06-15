from __future__ import annotations
import json
from pathlib import Path
import pandas as pd
import plotly.express as px
import streamlit as st
import httpx
from src.memory_engine import candidate_to_memory, mark_stale_memories, retrieve_memories, get_embedding
from src.memory_graph import run_memory_graph
from src.models import AuditEvent, EvalResult
from src.reporting import agent_api_spec, export_zip, markdown_summary
from src.storage import dataframe_from_models, init_db, load_memories, save_audit_events, save_candidates, save_conflicts, save_memories
from src.ui_styles import APP_CSS

BASE_DIR = Path(__file__).resolve().parent
OUTPUT_DIR = BASE_DIR / 'outputs'
SAMPLE_DIR = BASE_DIR / 'sample_data'
DB_PATH = OUTPUT_DIR / 'memoryops.db'
OUTPUT_DIR.mkdir(exist_ok=True)
init_db(DB_PATH)

st.set_page_config(page_title='MemoryOps AI', page_icon='🧠', layout='wide', initial_sidebar_state='expanded')
st.markdown(APP_CSS, unsafe_allow_html=True)

def metric_card(label: str, value: str, note: str='') -> None:
    st.markdown(f"""<div class='metric-card'><div class='metric-label'>{label}</div><div class='metric-value'>{value}</div><div class='metric-note'>{note}</div></div>""", unsafe_allow_html=True)

def pill(text: str, cls: str='') -> str:
    return f"<span class='status-pill {cls}'>{text}</span>"

def audit(action: str, object_type: str, object_id: str='', details: dict | None=None) -> AuditEvent:
    event = AuditEvent(action=action, object_type=object_type, object_id=object_id, details=details or {})
    st.session_state.audit_log.append(event)
    save_audit_events(DB_PATH, [event])
    return event

def safe_df(items) -> pd.DataFrame:
    df = dataframe_from_models(items)
    return df if not df.empty else pd.DataFrame()

def check_server_status() -> bool:
    try:
        resp = httpx.get("http://127.0.0.1:8000/", timeout=0.3)
        return resp.status_code == 200
    except Exception:
        return False

for key, default in {
    'candidates': [], 'memories': [], 'conflicts': [], 'audit_log': [],
    'eval_results': [], 'trace': [], 'retrieval_results': []
}.items():
    if key not in st.session_state:
        st.session_state[key] = default

if not st.session_state.memories:
    st.session_state.memories = load_memories(DB_PATH)

with st.sidebar:
    st.markdown('### MemoryOps AI')
    st.caption('Persistent memory governance layer for reliable AI agents.')
    st.divider()
    default_project = st.text_input('Default project/workspace', value='Acme')
    st.success('Local-first mode: no paid API required')
    st.markdown('**Pipeline**')
    st.markdown('- extract candidate memories\n- classify memory type\n- detect sensitive data\n- detect conflicts/duplicates\n- approve/reject/edit\n- retrieve relevant memory\n- forget/expire/pin\n- audit every action')
    st.divider()
    if st.button('Reload memories from SQLite', use_container_width=True):
        st.session_state.memories = load_memories(DB_PATH)
        st.success('Reloaded memory store.')

st.markdown("""
<div class='hero'>
  <div class='hero-title'>MemoryOps AI</div>
  <div class='hero-subtitle'>
    Local-first memory governance layer for AI agents. Extract useful memories, detect sensitive data,
    find duplicates and contradictions, approve or forget memory, retrieve relevant context, and maintain
    an auditable memory trail for production agent workflows.
  </div>
</div>
""", unsafe_allow_html=True)

# API Server Status Header
server_online = check_server_status()
if server_online:
    st.markdown("""
    <div class="server-badge" style="margin-top: -10px;">
        <span class="status-dot dot-online"></span>
        <span style="color: #34d399; font-weight: bold;">API SERVER ONLINE (Port 8000)</span>
    </div>
    """, unsafe_allow_html=True)
else:
    st.markdown("""
    <div class="server-badge" style="margin-top: -10px;">
        <span class="status-dot dot-offline"></span>
        <span style="color: #ef4444; font-weight: bold;">API SERVER OFFLINE</span>
    </div>
    """, unsafe_allow_html=True)

approved_count = len([m for m in st.session_state.memories if m.status in {'approved','pinned'}])
sensitive_count = len([m for m in st.session_state.memories if m.sensitivity in {'medium','high'}])
open_conflicts = len([c for c in st.session_state.conflicts if c.status == 'open'])

m1, m2, m3, m4, m5 = st.columns(5)
with m1: metric_card('Candidates', str(len(st.session_state.candidates)), 'Pending review')
with m2: metric_card('Approved memories', str(approved_count), 'Stored context')
with m3: metric_card('Sensitive', str(sensitive_count), 'Medium/high risk')
with m4: metric_card('Conflicts', str(open_conflicts), 'Open checks')
with m5: metric_card('Audit events', str(len(st.session_state.audit_log)), 'Tracked actions')

# Custom tab layout incorporating new API Control Tab
tabs = st.tabs([
    'Memory Inbox', 'Memory Store', 'Conflict Center', 'Retrieval Playground', 
    'API Server Control', 'Policy Center', 'Agent API Playground', 
    'Evaluation Lab', 'Dashboard', 'Export Center'
])

# Tab 0: Memory Inbox
with tabs[0]:
    st.markdown('### Memory Inbox')
    mode = st.radio('Input mode', ['Use sample agent logs','Paste text','Upload TXT/JSON/CSV'], horizontal=True)
    input_text = ''
    if mode == 'Use sample agent logs':
        input_text = (SAMPLE_DIR / 'agent_logs.txt').read_text(encoding='utf-8')
        st.text_area('Sample logs', value=input_text, height=240)
    elif mode == 'Paste text':
        input_text = st.text_area('Paste conversation, document notes, tickets, or agent trace', height=260, placeholder='Paste text here...')
    else:
        up = st.file_uploader('Upload TXT, JSON, or CSV', type=['txt','json','csv'])
        if up is not None:
            raw = up.getvalue().decode('utf-8', errors='ignore')
            if up.name.lower().endswith('.csv'):
                df = pd.read_csv(up)
                st.dataframe(df, use_container_width=True, height=220)
                input_text = '\n'.join(' | '.join(str(v) for v in row.values()) for row in df.fillna('').to_dict(orient='records'))
            elif up.name.lower().endswith('.json'):
                try: input_text = json.dumps(json.loads(raw), indent=2)
                except Exception: input_text = raw
            else:
                input_text = raw
            st.text_area('Parsed input preview', value=input_text[:8000], height=220)
    c1, c2, c3 = st.columns([1,1,2])
    with c1: source = st.selectbox('Source', ['conversation','document','tool_run','ticket','manual'])
    with c2: run_btn = st.button('Extract candidate memories', use_container_width=True)
    with c3: st.caption('Candidates are not stored as approved memory until you approve them.')
    if run_btn:
        result = run_memory_graph(input_text, existing_memories=st.session_state.memories, source=source, default_project=default_project)
        st.session_state.candidates = result['candidates']
        st.session_state.conflicts = result['conflicts']
        st.session_state.trace = result['trace']
        save_candidates(DB_PATH, st.session_state.candidates)
        save_conflicts(DB_PATH, st.session_state.conflicts)
        audit('extract_candidates','memory_batch',details={'candidate_count':len(st.session_state.candidates),'conflict_count':len(st.session_state.conflicts),'source':source})
        st.success('Candidate memory extraction completed.')
    st.markdown('### Pipeline trace')
    if st.session_state.trace: st.dataframe(pd.DataFrame(st.session_state.trace), use_container_width=True, height=160)
    else: st.info('Run extraction to see the LangGraph trace.')
    st.markdown('### Candidate memories')
    if st.session_state.candidates:
        filter_action = st.selectbox('Filter by recommended action', ['All'] + sorted({c.recommended_action for c in st.session_state.candidates}))
        candidates = st.session_state.candidates if filter_action == 'All' else [c for c in st.session_state.candidates if c.recommended_action == filter_action]
        for i, cand in enumerate(candidates):
            risk_cls = 'pill-danger' if cand.sensitivity == 'high' else 'pill-warn' if cand.sensitivity in {'medium','low'} else 'pill-ok'
            with st.expander(f'{cand.memory_type} · {cand.project} · {cand.subject} · {cand.recommended_action}', expanded=i < 5):
                st.markdown(pill(cand.memory_type,'pill-blue') + pill(f'importance {cand.importance:.2f}','pill-warn') + pill(f'confidence {cand.confidence:.2f}','pill-blue') + pill(f'sensitivity {cand.sensitivity}', risk_cls) + pill(f'conflict {cand.conflict_score:.2f}', 'pill-danger' if cand.conflict_score > 0 else '') + pill(f'duplicate {cand.duplicate_score:.2f}', 'pill-warn' if cand.duplicate_score > 0 else ''), unsafe_allow_html=True)
                st.markdown(f"<div class='memory-box'>{cand.text}</div>", unsafe_allow_html=True)
                st.caption(f'Reason: {cand.extraction_reason}')
                if cand.sensitivity_reasons: st.warning('Sensitivity reasons: ' + ', '.join(cand.sensitivity_reasons))
                note = st.text_input('Approval note', key=f'note_{cand.candidate_id}', placeholder='Optional reviewer note...')
                b1,b2,b3 = st.columns(3)
                with b1:
                    if st.button('Approve memory', key=f'approve_{cand.candidate_id}', use_container_width=True):
                        memory = candidate_to_memory(cand, notes=note)
                        st.session_state.memories.append(memory)
                        save_memories(DB_PATH, [memory])
                        audit('approve_memory','memory',memory.memory_id,details={'candidate_id':cand.candidate_id,'text':cand.text})
                        st.success('Approved and stored.')
                with b2:
                    if st.button('Reject candidate', key=f'reject_{cand.candidate_id}', use_container_width=True):
                        cand.recommended_action = 'rejected'
                        audit('reject_candidate','candidate',cand.candidate_id,details={'text':cand.text})
                        st.warning('Candidate rejected for this session.')
                with b3:
                    payload = {'endpoint':'/memory/write','body':{'text':cand.text,'source':cand.source,'project':cand.project,'candidate_id':cand.candidate_id}}
                    st.download_button('API payload', data=json.dumps(payload, indent=2), file_name=f'{cand.candidate_id}_write_payload.json', mime='application/json', key=f'payload_{cand.candidate_id}', use_container_width=True)
    else:
        st.info('No candidate memories yet.')

# Tab 1: Memory Store
with tabs[1]:
    st.markdown('### Memory Store')
    memories = st.session_state.memories
    if memories:
        projects = ['All'] + sorted({m.project for m in memories})
        types = ['All'] + sorted({m.memory_type for m in memories})
        statuses = ['All'] + sorted({m.status for m in memories})
        f1,f2,f3,f4 = st.columns(4)
        with f1: project_filter = st.selectbox('Project', projects, key='store_project')
        with f2: type_filter = st.selectbox('Memory type', types, key='store_type')
        with f3: status_filter = st.selectbox('Status', statuses, key='store_status')
        with f4: only_pinned = st.checkbox('Pinned only', value=False)
        filtered = memories
        if project_filter != 'All': filtered = [m for m in filtered if m.project == project_filter]
        if type_filter != 'All': filtered = [m for m in filtered if m.memory_type == type_filter]
        if status_filter != 'All': filtered = [m for m in filtered if m.status == status_filter]
        if only_pinned: filtered = [m for m in filtered if m.pinned]
        for i, mem in enumerate(filtered):
            with st.expander(f'{mem.project} · {mem.memory_type} · {mem.subject} · {mem.status}', expanded=i < 3):
                cls = 'pill-danger' if mem.sensitivity == 'high' else 'pill-warn' if mem.sensitivity in {'medium','low'} else 'pill-ok'
                st.markdown(pill(mem.status,'pill-ok' if mem.status in {'approved','pinned'} else 'pill-warn') + pill(mem.memory_type,'pill-blue') + pill(f'sensitivity {mem.sensitivity}',cls) + pill('pinned' if mem.pinned else 'not pinned','pill-warn' if mem.pinned else ''), unsafe_allow_html=True)
                edited_text = st.text_area('Memory text', value=mem.text, key=f'edit_text_{mem.memory_id}', height=120)
                e1,e2,e3,e4,e5 = st.columns(5)
                with e1:
                    if st.button('Save edit', key=f'save_{mem.memory_id}', use_container_width=True):
                        # Regenerate embedding on edit save
                        mem.text = edited_text
                        mem.version += 1
                        mem.status = 'approved'
                        mem.embedding = get_embedding(mem.text)
                        save_memories(DB_PATH, [mem])
                        audit('edit_memory','memory',mem.memory_id,details={'version':mem.version})
                        st.success('Saved edit.')
                with e2:
                    if st.button('Pin/unpin', key=f'pin_{mem.memory_id}', use_container_width=True):
                        mem.pinned = not mem.pinned; mem.status = 'pinned' if mem.pinned else 'approved'
                        save_memories(DB_PATH, [mem]); audit('toggle_pin','memory',mem.memory_id,details={'pinned':mem.pinned}); st.success('Pin status updated.')
                with e3:
                    if st.button('Mark stale', key=f'stale_{mem.memory_id}', use_container_width=True):
                        mem.status = 'stale'; save_memories(DB_PATH, [mem]); audit('mark_stale','memory',mem.memory_id); st.warning('Marked stale.')
                with e4:
                    if st.button('Expire', key=f'expire_{mem.memory_id}', use_container_width=True):
                        mem.status = 'expired'; save_memories(DB_PATH, [mem]); audit('expire_memory','memory',mem.memory_id); st.warning('Expired.')
                with e5:
                    if st.button('Forget', key=f'forget_{mem.memory_id}', use_container_width=True):
                        mem.status = 'forgotten'; save_memories(DB_PATH, [mem]); audit('forget_memory','memory',mem.memory_id); st.error('Forgotten.')
        st.markdown('### Memory table')
        st.dataframe(safe_df(filtered), use_container_width=True, height=360)
        if st.button('Apply stale policy to all non-pinned memories', use_container_width=True):
            st.session_state.memories = mark_stale_memories(st.session_state.memories, stale_after_days=60)
            save_memories(DB_PATH, st.session_state.memories)
            audit('apply_stale_policy','memory_store',details={'stale_after_days':60})
            st.success('Stale policy applied.')
    else:
        st.info('No approved memories yet. Approve candidates from the Memory Inbox.')

# Tab 2: Conflict Center
with tabs[2]:
    st.markdown('### Conflict Center')
    if st.session_state.conflicts:
        st.dataframe(safe_df(st.session_state.conflicts), use_container_width=True, height=300)
        for conflict in st.session_state.conflicts:
            with st.expander(f'{conflict.conflict_type} · score {conflict.score:.2f} · {conflict.status}'):
                st.markdown('**Candidate memory**'); st.write(conflict.candidate_text)
                st.markdown('**Existing memory**'); st.write(conflict.existing_text)
                st.caption(conflict.reason)
                b1,b2,b3 = st.columns(3)
                with b1:
                    if st.button('Resolve as update', key=f'resolve_update_{conflict.conflict_id}', use_container_width=True): conflict.status='resolved_update'; audit('resolve_conflict_update','conflict',conflict.conflict_id); st.success('Resolved as update.')
                with b2:
                    if st.button('Resolve as duplicate', key=f'resolve_dup_{conflict.conflict_id}', use_container_width=True): conflict.status='resolved_duplicate'; audit('resolve_conflict_duplicate','conflict',conflict.conflict_id); st.success('Resolved as duplicate.')
                with b3:
                    if st.button('Keep open', key=f'keep_open_{conflict.conflict_id}', use_container_width=True): conflict.status='open'; audit('keep_conflict_open','conflict',conflict.conflict_id); st.info('Kept open.')
    else:
        st.success('No conflicts detected yet.')

# Tab 3: Retrieval Playground
with tabs[3]:
    st.markdown('### Retrieval Playground')
    query = st.text_input('Agent task/query', value='What should I remember about Acme budget, deadline, and export preference?')
    memories = st.session_state.memories
    projects = ['All'] + sorted({m.project for m in memories}) if memories else ['All']
    types = ['All'] + sorted({m.memory_type for m in memories}) if memories else ['All']
    r1,r2,r3 = st.columns(3)
    with r1: project_filter = st.selectbox('Project filter', projects, key='retrieval_project')
    with r2: type_filter = st.selectbox('Type filter', types, key='retrieval_type')
    with r3: top_k = st.slider('Top K', min_value=1, max_value=20, value=8)
    if st.button('Retrieve relevant memories', use_container_width=True):
        results = retrieve_memories(query, st.session_state.memories, project=project_filter, memory_type=type_filter, top_k=top_k)
        st.session_state.retrieval_results = results
        audit('retrieve_memory','retrieval_query',details={'query':query,'result_count':len(results)})
    if st.session_state.retrieval_results:
        for res in st.session_state.retrieval_results:
            st.markdown(f"<div class='memory-box'><b>{res.project} · {res.memory_type} · score {res.score:.3f}</b><br>{res.text}<br><small>{res.reason}</small></div>", unsafe_allow_html=True)
        context_payload = {'query':query,'retrieved_memories':[r.model_dump() for r in st.session_state.retrieval_results],'instruction':'Use these approved memories only if relevant. Ignore stale, expired, or forgotten memory.'}
        st.markdown('### Agent context payload')
        st.code(json.dumps(context_payload, indent=2, default=str), language='json')
    else:
        st.info('Run retrieval after approving memories.')

# Tab 4: API Server Control Center (NEW)
with tabs[4]:
    st.markdown('### API Server Control Center')
    if server_online:
        st.markdown("""
        <div class="server-badge">
            <span class="status-dot dot-online"></span>
            <span style="color: #34d399; font-size: 16px;">MemoryOps API Server is ONLINE</span>
        </div>
        """, unsafe_allow_html=True)
        st.info("API Server base URL: `http://127.0.0.1:8000` (Port 8000)")
        st.markdown("[Open Swagger REST Documentation (Interactive UI)](http://127.0.0.1:8000/docs)")
    else:
        st.markdown("""
        <div class="server-badge">
            <span class="status-dot dot-offline"></span>
            <span style="color: #ef4444; font-size: 16px;">MemoryOps API Server is OFFLINE</span>
        </div>
        """, unsafe_allow_html=True)
        st.warning("To connect external AI agents to this memory governance layer, you must start the FastAPI REST API server.")
        st.markdown("Run the following command in your terminal inside the project directory:")
        st.code("uvicorn src.server:app --port 8000 --reload", language="bash")
        
    st.divider()
    st.markdown("### Integration Snippets & Code Examples")
    
    st.markdown("#### 1. Python Client SDK Integration")
    st.code("""
from src.sdk import MemoryOpsClient

# Initialize client pointing to local API
client = MemoryOpsClient("http://127.0.0.1:8000")

# Write memory directly (bypassing the candidate extraction stage if needed)
client.write_memory(
    text="User prefers PostgreSQL over MongoDB.",
    project="Acme",
    memory_type="preference",
    subject="database"
)

# Submit raw chat history log to extract candidates into Human-in-the-Loop review queue
client.extract_memories(
    text="Let's release DocuFlow next week. The client email is support@docuflow.com",
    project="DocuFlow"
)

# Search & Retrieve relevant memories for LLM prompts
memories = client.retrieve_memories(
    query="What database constraints are there?",
    project="Acme"
)
    """, language="python")
    
    st.markdown("#### 2. Raw HTTP/cURL Write request")
    st.code("""
curl -X POST "http://127.0.0.1:8000/api/v1/memories/write" \
     -H "Content-Type: application/json" \
     -d '{
       "text": "Acme project deadline is December 15.",
       "project": "Acme",
       "memory_type": "deadline"
     }'
    """, language="bash")

# Tab 5: Policy Center
with tabs[5]:
    st.markdown('### Policy Center')
    policies = json.loads((SAMPLE_DIR / 'memory_policies.json').read_text(encoding='utf-8'))
    st.code(json.dumps(policies, indent=2), language='json')
    p1,p2,p3 = st.columns(3)
    with p1:
        st.checkbox('Sensitive memories require approval', value=True)
        st.checkbox('Auto-reject likely secrets', value=True)
    with p2:
        st.number_input('Stale after days', value=int(policies.get('stale_after_days',60)), min_value=1)
        st.number_input('Low-importance expiry days', value=int(policies.get('expire_low_importance_days',30)), min_value=1)
    with p3:
        st.checkbox('Pin project decisions by default', value=True)
        st.checkbox('Audit every memory read', value=True)
    st.info('Policy controls are UI-ready in v1. Production deployment should persist these policies per workspace/team.')

# Tab 6: Agent API Playground
with tabs[6]:
    st.markdown('### Agent API Playground')
    spec = agent_api_spec()
    st.code(json.dumps(spec, indent=2), language='json')
    endpoint = st.selectbox('Endpoint', [e['path'] for e in spec['endpoints']])
    payloads = {
        '/memory/write': {'text':'For Acme, remember that the client prefers CSV exports.','source':'conversation','project':'Acme','actor':'agent_or_user'},
        '/memory/retrieve': {'query':'What does Acme prefer for exports?','project':'Acme','memory_type':'preference','top_k':8},
        '/memory/forget': {'memory_id':'mem_xxxxx','reason':'User requested deletion or retention expired.'},
        '/memory/update': {'memory_id':'mem_xxxxx','updates':{'text':'Updated memory text','pinned':True}},
        '/memory/audit': {'memory_id':'optional','project':'optional'}
    }
    st.code(json.dumps({'endpoint':endpoint,'body':payloads.get(endpoint,{})}, indent=2), language='json')

# Tab 7: Evaluation Lab
with tabs[7]:
    st.markdown('### Evaluation Lab')
    eval_cases = json.loads((SAMPLE_DIR / 'memory_eval_cases.json').read_text(encoding='utf-8'))
    st.dataframe(pd.DataFrame(eval_cases), use_container_width=True, height=220)
    if st.button('Run memory evaluation tests', use_container_width=True):
        results=[]
        for case in eval_cases:
            graph_result = run_memory_graph(case['input'], existing_memories=st.session_state.memories, source='eval', default_project=default_project)
            candidates = graph_result['candidates']; conflicts = graph_result['conflicts']
            if any(c.sensitivity in {'medium','high'} for c in candidates): actual='sensitive'
            elif conflicts: actual='conflict'
            elif candidates: actual=candidates[0].memory_type
            else: actual='none'
            passed = case['expected_detection'] == actual
            results.append(EvalResult(case_id=case['case_id'], input=case['input'], expected_detection=case['expected_detection'], actual_detection=actual, passed=passed, details={'candidate_count':len(candidates),'conflict_count':len(conflicts)}))
        st.session_state.eval_results = results
        audit('run_eval','evaluation_suite',details={'case_count':len(results)})
        st.success('Evaluation completed.')
    if st.session_state.eval_results:
        st.dataframe(safe_df(st.session_state.eval_results), use_container_width=True, height=300)
        pass_count = len([r for r in st.session_state.eval_results if r.passed])
        st.metric('Pass rate', f'{pass_count}/{len(st.session_state.eval_results)}')

# Tab 8: Dashboard (Upgraded visual layout with dark style matching ui_styles)
with tabs[8]:
    st.markdown('### Dashboard')
    memories_df = safe_df(st.session_state.memories)
    candidates_df = safe_df(st.session_state.candidates)
    if not memories_df.empty:
        c1,c2 = st.columns(2)
        with c1:
            fig = px.histogram(memories_df, x='memory_type', title='Approved memories by type')
            fig.update_layout(height=360, paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)', font_color='#f1f5f9', title_font_color='#ffffff')
            fig.update_xaxes(showgrid=True, gridcolor='#1e293b')
            fig.update_yaxes(showgrid=True, gridcolor='#1e293b')
            st.plotly_chart(fig, use_container_width=True)
        with c2:
            fig = px.histogram(memories_df, x='sensitivity', title='Approved memories by sensitivity')
            fig.update_layout(height=360, paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)', font_color='#f1f5f9', title_font_color='#ffffff')
            fig.update_xaxes(showgrid=True, gridcolor='#1e293b')
            fig.update_yaxes(showgrid=True, gridcolor='#1e293b')
            st.plotly_chart(fig, use_container_width=True)
    if not candidates_df.empty:
        fig = px.scatter(candidates_df, x='importance', y='confidence', color='sensitivity', hover_data=['memory_type','project','subject','recommended_action'], title='Candidate memory importance vs confidence')
        fig.update_layout(height=420, paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)', font_color='#f1f5f9', title_font_color='#ffffff')
        fig.update_xaxes(showgrid=True, gridcolor='#1e293b')
        fig.update_yaxes(showgrid=True, gridcolor='#1e293b')
        st.plotly_chart(fig, use_container_width=True)
    if memories_df.empty and candidates_df.empty: st.info('Run extraction and approve memories to populate dashboard.')

# Tab 9: Export Center
with tabs[9]:
    st.markdown('### Export Center')
    candidates_df = safe_df(st.session_state.candidates)
    memories_df = safe_df(st.session_state.memories)
    conflicts_df = safe_df(st.session_state.conflicts)
    audit_df = safe_df(st.session_state.audit_log)
    e1,e2,e3,e4 = st.columns(4)
    with e1: st.download_button('Candidates CSV', data=candidates_df.to_csv(index=False), file_name='memory_candidates.csv', mime='text/csv', use_container_width=True)
    with e2: st.download_button('Memories CSV', data=memories_df.to_csv(index=False), file_name='approved_memories.csv', mime='text/csv', use_container_width=True)
    with e3: st.download_button('Conflicts CSV', data=conflicts_df.to_csv(index=False), file_name='memory_conflicts.csv', mime='text/csv', use_container_width=True)
    with e4: st.download_button('Audit CSV', data=audit_df.to_csv(index=False), file_name='memory_audit_log.csv', mime='text/csv', use_container_width=True)
    zip_path = export_zip(OUTPUT_DIR / 'memoryops_export_pack.zip', st.session_state.candidates, st.session_state.memories, st.session_state.conflicts, st.session_state.audit_log, st.session_state.eval_results, agent_api_spec())
    st.download_button('Download full MemoryOps export ZIP', data=zip_path.read_bytes(), file_name='memoryops_export_pack.zip', mime='application/zip', use_container_width=True)
    st.markdown('### Audit summary')
    st.markdown(markdown_summary(st.session_state.candidates, st.session_state.memories, st.session_state.conflicts, st.session_state.eval_results))
