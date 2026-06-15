from __future__ import annotations
import json
import secrets
from pathlib import Path
import pandas as pd
import plotly.express as px
import streamlit as st
import httpx
from src.memory_engine import candidate_to_memory, mark_stale_memories, retrieve_memories, get_embedding
from src.memory_graph import run_memory_graph
from src.models import (
    AuditEvent, EvalResult, Organization, Workspace, APIKeyRecord
)
from src.reporting import agent_api_spec, export_zip, markdown_summary
from src.auth import hash_key, seed_default_auth
from src.db_adapter import (
    dataframe_from_models, init_db_tables, load_memories, save_audit_events, 
    save_candidates, save_conflicts, save_memories, delete_candidate,
    list_orgs, list_workspaces, save_workspace, list_api_keys, save_api_key, 
    save_org, load_candidates, load_conflicts, load_audit_events
)
from src.ui_styles import APP_CSS

BASE_DIR = Path(__file__).resolve().parent
OUTPUT_DIR = BASE_DIR / 'outputs'
SAMPLE_DIR = BASE_DIR / 'sample_data'

# Initialize database tables
init_db_tables()

st.set_page_config(page_title='MemoryOps AI Dashboard', page_icon='🧠', layout='wide', initial_sidebar_state='expanded')
st.markdown(APP_CSS, unsafe_allow_html=True)

def metric_card(label: str, value: str, note: str='') -> None:
    st.markdown(f"""<div class='metric-card'><div class='metric-label'>{label}</div><div class='metric-value'>{value}</div><div class='metric-note'>{note}</div></div>""", unsafe_allow_html=True)

def pill(text: str, cls: str='') -> str:
    return f"<span class='status-pill {cls}'>{text}</span>"

def check_server_status() -> bool:
    try:
        resp = httpx.get("http://127.0.0.1:8000/", timeout=0.3)
        return resp.status_code == 200
    except Exception:
        return False

# Initialize Session State
for key, default in {
    'candidates': [], 'memories': [], 'conflicts': [], 'audit_log': [],
    'eval_results': [], 'trace': [], 'retrieval_results': []
}.items():
    if key not in st.session_state:
        st.session_state[key] = default

# Sidebar Management (Org & Workspace)
with st.sidebar:
    st.markdown('### MemoryOps AI')
    st.caption('Multi-tenant governance layer for reliable AI agents.')
    st.divider()
    
    # 1. Organization selector
    orgs = list_orgs()
    if not orgs:
        seed_default_auth()
        orgs = list_orgs()
        
    org_map = {o['name']: o['org_id'] for o in orgs}
    selected_org_name = st.selectbox('Organization (Tenant)', list(org_map.keys()))
    org_id = org_map[selected_org_name]
    
    # 2. Workspace selector
    workspaces = list_workspaces(org_id)
    if not workspaces:
        default_ws = Workspace(org_id=org_id, name="Default Workspace")
        save_workspace(default_ws)
        workspaces = list_workspaces(org_id)
        
    ws_map = {w['name']: w['workspace_id'] for w in workspaces}
    selected_ws_name = st.selectbox('Active Workspace', list(ws_map.keys()))
    workspace_id = ws_map[selected_ws_name]
    
    st.success(f'Org ID: `{org_id}`\nWorkspace: `{workspace_id}`')
    st.divider()
    
    if st.button('Sync & Reload Dashboard Data', use_container_width=True):
        st.cache_data.clear()
        st.success('Cached cleared.')

# Load data scoped to organization & workspace
st.session_state.memories = load_memories(None, org_id=org_id, workspace_id=workspace_id)
st.session_state.candidates = load_candidates(None, org_id=org_id, workspace_id=workspace_id)
st.session_state.conflicts = load_conflicts(None, org_id=org_id, workspace_id=workspace_id)
st.session_state.audit_log = load_audit_events(None, org_id=org_id, workspace_id=workspace_id)

def audit(action: str, object_type: str, object_id: str='', details: dict | None=None) -> AuditEvent:
    event = AuditEvent(
        org_id=org_id,
        workspace_id=workspace_id,
        action=action,
        object_type=object_type,
        object_id=object_id,
        details=details or {}
    )
    st.session_state.audit_log.insert(0, event)
    save_audit_events(None, [event])
    return event

def safe_df(items) -> pd.DataFrame:
    df = dataframe_from_models(items)
    return df if not df.empty else pd.DataFrame()

# Hero Header
st.markdown("""
<div class='hero'>
  <div class='hero-title'>MemoryOps AI</div>
  <div class='hero-subtitle'>
    Enterprise-grade memory governance layer for AI agents. Run multitenant database adapters, 
    secure connections with API Key headers, perform semantic vector searches, and manage memories 
    via human approval gates.
  </div>
</div>
""", unsafe_allow_html=True)

# Connection Status
server_online = check_server_status()
if server_online:
    st.markdown("""
    <div class="server-badge" style="margin-top: -10px;">
        <span class="status-dot dot-online"></span>
        <span style="color: #34d399; font-weight: bold;">REST API SERVER ONLINE (Port 8000)</span>
    </div>
    """, unsafe_allow_html=True)
else:
    st.markdown("""
    <div class="server-badge" style="margin-top: -10px;">
        <span class="status-dot dot-offline"></span>
        <span style="color: #ef4444; font-weight: bold;">REST API SERVER OFFLINE</span>
    </div>
    """, unsafe_allow_html=True)

# Metric Metrics
approved_count = len([m for m in st.session_state.memories if m.status in {'approved','pinned'}])
sensitive_count = len([m for m in st.session_state.memories if m.sensitivity in {'medium','high'}])
open_conflicts = len([c for c in st.session_state.conflicts if c.status == 'open'])

m1, m2, m3, m4, m5 = st.columns(5)
with m1: metric_card('Candidates', str(len(st.session_state.candidates)), 'Pending review')
with m2: metric_card('Approved memories', str(approved_count), 'Stored context')
with m3: metric_card('Sensitive', str(sensitive_count), 'Medium/high risk')
with m4: metric_card('Conflicts', str(open_conflicts), 'Open checks')
with m5: metric_card('Audit events', str(len(st.session_state.audit_log)), 'Tracked actions')

# Custom tab layout incorporating API Control Tab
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
        result = run_memory_graph(input_text, existing_memories=st.session_state.memories, source=source, default_project=workspace_id)
        st.session_state.candidates = result['candidates']
        st.session_state.conflicts = result['conflicts']
        st.session_state.trace = result['trace']
        
        # Inject org and workspace
        for cand in st.session_state.candidates:
            cand.org_id = org_id
            cand.workspace_id = workspace_id
            cand.project = workspace_id
        for conf in st.session_state.conflicts:
            conf.org_id = org_id
            conf.workspace_id = workspace_id
            
        save_candidates(None, st.session_state.candidates)
        save_conflicts(None, st.session_state.conflicts)
        audit('extract_candidates','memory_batch',details={'candidate_count':len(st.session_state.candidates),'conflict_count':len(st.session_state.conflicts),'source':source})
        st.success('Candidate memory extraction completed.')
        st.rerun()
        
    st.markdown('### Pipeline trace')
    if st.session_state.trace: st.dataframe(pd.DataFrame(st.session_state.trace), use_container_width=True, height=160)
    else: st.info('Run extraction to see the LangGraph trace.')
    st.markdown('### Candidate memories')
    if st.session_state.candidates:
        filter_action = st.selectbox('Filter by recommended action', ['All'] + sorted({c.recommended_action for c in st.session_state.candidates}))
        candidates = st.session_state.candidates if filter_action == 'All' else [c for c in st.session_state.candidates if c.recommended_action == filter_action]
        for i, cand in enumerate(candidates):
            risk_cls = 'pill-danger' if cand.sensitivity == 'high' else 'pill-warn' if cand.sensitivity in {'medium','low'} else 'pill-ok'
            with st.expander(f'{cand.memory_type} · {cand.subject} · {cand.recommended_action}', expanded=i < 5):
                st.markdown(pill(cand.memory_type,'pill-blue') + pill(f'importance {cand.importance:.2f}','pill-warn') + pill(f'confidence {cand.confidence:.2f}','pill-blue') + pill(f'sensitivity {cand.sensitivity}', risk_cls) + pill(f'conflict {cand.conflict_score:.2f}', 'pill-danger' if cand.conflict_score > 0 else '') + pill(f'duplicate {cand.duplicate_score:.2f}', 'pill-warn' if cand.duplicate_score > 0 else ''), unsafe_allow_html=True)
                st.markdown(f"<div class='memory-box'>{cand.text}</div>", unsafe_allow_html=True)
                st.caption(f'Reason: {cand.extraction_reason}')
                if cand.sensitivity_reasons: st.warning('Sensitivity reasons: ' + ', '.join(cand.sensitivity_reasons))
                note = st.text_input('Approval note', key=f'note_{cand.candidate_id}', placeholder='Optional reviewer note...')
                b1,b2,b3 = st.columns(3)
                with b1:
                    if st.button('Approve memory', key=f'approve_{cand.candidate_id}', use_container_width=True):
                        memory = candidate_to_memory(cand, notes=note)
                        save_memories(None, [memory])
                        delete_candidate(cand.candidate_id)
                        audit('approve_memory','memory',memory.memory_id,details={'candidate_id':cand.candidate_id,'text':cand.text})
                        st.success('Approved and stored.')
                        st.rerun()
                with b2:
                    if st.button('Reject candidate', key=f'reject_{cand.candidate_id}', use_container_width=True):
                        delete_candidate(cand.candidate_id)
                        audit('reject_candidate','candidate',cand.candidate_id,details={'text':cand.text})
                        st.warning('Candidate rejected.')
                        st.rerun()
                with b3:
                    payload = {'endpoint':'/memory/write','body':{'text':cand.text,'source':cand.source,'workspace_id':cand.workspace_id,'candidate_id':cand.candidate_id}}
                    st.download_button('API payload', data=json.dumps(payload, indent=2), file_name=f'{cand.candidate_id}_write_payload.json', mime='application/json', key=f'payload_{cand.candidate_id}', use_container_width=True)
    else:
        st.info('No candidate memories yet.')

# Tab 1: Memory Store
with tabs[1]:
    st.markdown('### Memory Store')
    memories = st.session_state.memories
    if memories:
        types = ['All'] + sorted({m.memory_type for m in memories})
        statuses = ['All'] + sorted({m.status for m in memories})
        f1,f2,f3 = st.columns(3)
        with f1: type_filter = st.selectbox('Memory type', types, key='store_type')
        with f2: status_filter = st.selectbox('Status', statuses, key='store_status')
        with f3: only_pinned = st.checkbox('Pinned only', value=False)
        filtered = memories
        if type_filter != 'All': filtered = [m for m in filtered if m.memory_type == type_filter]
        if status_filter != 'All': filtered = [m for m in filtered if m.status == status_filter]
        if only_pinned: filtered = [m for m in filtered if m.pinned]
        for i, mem in enumerate(filtered):
            with st.expander(f'{mem.workspace_id} · {mem.memory_type} · {mem.subject} · {mem.status}', expanded=i < 3):
                cls = 'pill-danger' if mem.sensitivity == 'high' else 'pill-warn' if mem.sensitivity in {'medium','low'} else 'pill-ok'
                st.markdown(pill(mem.status,'pill-ok' if mem.status in {'approved','pinned'} else 'pill-warn') + pill(mem.memory_type,'pill-blue') + pill(f'sensitivity {mem.sensitivity}',cls) + pill('pinned' if mem.pinned else 'not pinned','pill-warn' if mem.pinned else ''), unsafe_allow_html=True)
                edited_text = st.text_area('Memory text', value=mem.text, key=f'edit_text_{mem.memory_id}', height=120)
                e1,e2,e3,e4,e5 = st.columns(5)
                with e1:
                    if st.button('Save edit', key=f'save_{mem.memory_id}', use_container_width=True):
                        mem.text = edited_text
                        mem.version += 1
                        mem.status = 'approved'
                        mem.embedding = get_embedding(mem.text)
                        save_memories(None, [mem])
                        audit('edit_memory','memory',mem.memory_id,details={'version':mem.version})
                        st.success('Saved edit.')
                        st.rerun()
                with e2:
                    if st.button('Pin/unpin', key=f'pin_{mem.memory_id}', use_container_width=True):
                        mem.pinned = not mem.pinned; mem.status = 'pinned' if mem.pinned else 'approved'
                        save_memories(None, [mem]); audit('toggle_pin','memory',mem.memory_id,details={'pinned':mem.pinned}); st.success('Pin status updated.'); st.rerun()
                with e3:
                    if st.button('Mark stale', key=f'stale_{mem.memory_id}', use_container_width=True):
                        mem.status = 'stale'; save_memories(None, [mem]); audit('mark_stale','memory',mem.memory_id); st.warning('Marked stale.'); st.rerun()
                with e4:
                    if st.button('Expire', key=f'expire_{mem.memory_id}', use_container_width=True):
                        mem.status = 'expired'; save_memories(None, [mem]); audit('expire_memory','memory',mem.memory_id); st.warning('Expired.'); st.rerun()
                with e5:
                    if st.button('Forget', key=f'forget_{mem.memory_id}', use_container_width=True):
                        delete_memory(mem.memory_id)
                        audit('forget_memory','memory',mem.memory_id); st.error('Forgotten.'); st.rerun()
        st.markdown('### Memory table')
        st.dataframe(safe_df(filtered), use_container_width=True, height=360)
        if st.button('Apply stale policy to all non-pinned memories', use_container_width=True):
            st.session_state.memories = mark_stale_memories(st.session_state.memories, stale_after_days=60)
            save_memories(None, st.session_state.memories)
            audit('apply_stale_policy','memory_store',details={'stale_after_days':60})
            st.success('Stale policy applied.')
            st.rerun()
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
    query = st.text_input('Agent task/query', value='What database configuration and project deadlines should I know?')
    memories = st.session_state.memories
    types = ['All'] + sorted({m.memory_type for m in memories}) if memories else ['All']
    r1,r2 = st.columns(2)
    with r1: type_filter = st.selectbox('Type filter', types, key='retrieval_type')
    with r2: top_k = st.slider('Top K', min_value=1, max_value=20, value=8)
    if st.button('Retrieve relevant memories', use_container_width=True):
        results = retrieve_memories(query, st.session_state.memories, project=workspace_id, memory_type=type_filter, top_k=top_k)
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

# Tab 4: API Server Control Center
with tabs[4]:
    st.markdown('### API Server Control Center')
    
    # Check Server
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
        st.warning("To connect external AI agents, start the FastAPI REST API server:")
        st.code("uvicorn src.server:app --port 8000 --reload", language="bash")
        
    st.divider()
    
    # Split admin controls into two columns
    ac1, ac2 = st.columns(2)
    
    with ac1:
        st.markdown("### 🏢 Workspaces")
        st.markdown("Create and manage separate projects/workspaces for isolated agent memory databases.")
        
        # List Workspaces
        ws_df = pd.DataFrame(list_workspaces(org_id))
        if not ws_df.empty:
            st.dataframe(ws_df[['workspace_id', 'name', 'created_at']], use_container_width=True)
            
        with st.form("create_workspace_form", clear_on_submit=True):
            new_ws_name = st.text_input("New Workspace Name", placeholder="e.g. Project Helios")
            submitted = st.form_submit_button("Create Workspace", use_container_width=True)
            if submitted and new_ws_name:
                from src.models import Workspace as WorkspaceModel
                new_ws = WorkspaceModel(org_id=org_id, name=new_ws_name)
                save_workspace(new_ws)
                audit("create_workspace", "workspace", new_ws.workspace_id, details={"name": new_ws_name})
                st.success(f"Workspace '{new_ws_name}' created!")
                st.rerun()
                
    with ac2:
        st.markdown("### 🔑 API Tokens")
        st.markdown("Manage authorization headers to secure memory read/write requests.")
        
        # List Keys
        keys_list = list_api_keys(org_id)
        if keys_list:
            keys_df = pd.DataFrame(keys_list)
            st.dataframe(keys_df[['key_id', 'name', 'masked_key', 'workspace_id', 'status', 'created_at']], use_container_width=True)
        else:
            st.info("No API keys generated yet.")
            
        with st.form("create_key_form", clear_on_submit=True):
            key_name = st.text_input("Key Description / Name", placeholder="e.g. Helios Agent Token")
            scope_ws = st.selectbox("Workspace Scope", ["all"] + list(ws_map.keys()))
            ws_scope_id = "all" if scope_ws == "all" else ws_map[scope_ws]
            submitted = st.form_submit_button("Generate New API Key", use_container_width=True)
            if submitted and key_name:
                raw_key = f"mops_{secrets.token_urlsafe(24)}"
                hashed = hash_key(raw_key)
                masked = f"mops_{raw_key[5:9]}...{raw_key[-4:]}"
                
                key_rec = APIKeyRecord(
                    org_id=org_id,
                    workspace_id=ws_scope_id,
                    masked_key=masked,
                    hashed_key=hashed,
                    name=key_name
                )
                save_api_key(key_rec)
                audit("create_api_key", "api_key", key_rec.key_id, details={"name": key_name})
                st.success("API Key generated successfully!")
                st.code(raw_key, language="text")
                st.warning("⚠️ Copy this key now! For safety reasons, it will not be displayed again.")
                
    st.divider()
    
    st.markdown("### 🗜️ Memory Compaction & Consolidation")
    st.markdown("Analyze the database for duplicate or contradicting facts, and use an LLM (or fallback joiners) to merge them into consolidated fact records.")
    
    if st.button("Trigger Workspace Memory Consolidation", use_container_width=True):
        from src.consolidation import consolidate_workspace_memories
        with st.spinner("Consolidating workspace memories..."):
            res = consolidate_workspace_memories(org_id, workspace_id)
            if res.get("status") == "success":
                audit("consolidate_memories", "workspace", workspace_id, details=res)
                st.success(f"Successfully consolidated memories! Compacted {res['consolidated_count']} groups and archived {res['expired_records_count']} outdated records.")
                st.rerun()
            else:
                st.info(res.get("message", "No changes made during consolidation."))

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
        '/memory/write': {'text':'For Acme, remember that the client prefers CSV exports.','source':'conversation','workspace_id':workspace_id,'actor':'agent_or_user'},
        '/memory/retrieve': {'query':'What does Acme prefer for exports?','workspace_id':workspace_id,'memory_type':'preference','top_k':8},
        '/memory/forget': {'memory_id':'mem_xxxxx','reason':'User requested deletion or retention expired.'},
        '/memory/update': {'memory_id':'mem_xxxxx','updates':{'text':'Updated memory text','pinned':True}},
        '/memory/audit': {'memory_id':'optional','workspace_id':'optional'}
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
            graph_result = run_memory_graph(case['input'], existing_memories=st.session_state.memories, source='eval', default_project=workspace_id)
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

# Tab 8: Dashboard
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
