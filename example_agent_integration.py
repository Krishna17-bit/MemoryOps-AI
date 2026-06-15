from __future__ import annotations
import sys
from src.sdk import MemoryOpsClient

def run_demo():
    print("==================================================")
    print("MemoryOps AI Agent Integration & SDK Demonstration")
    print("==================================================\n")
    
    # 1. Initialize client with the default development API Key
    client = MemoryOpsClient("http://127.0.0.1:8000", api_key="memoryops_dev_key_123456")
    
    # Check if server is running
    try:
        health = client.check_health()
        print(f"[*] MemoryOps Server is ONLINE: {health}\n")
    except Exception as e:
        print(f"[!] MemoryOps Server is OFFLINE. Error: {e}")
        print("[!] Please run `uvicorn src.server:app --port 8000` first.")
        print("[*] Exiting demo early.")
        sys.exit(1)

    # 2. Extract memories from a chat conversation log
    chat_log = (
        "User: Hey agent! Let's kick off the new Helios project. "
        "The project deadline is October 15. The client email is contact@helios-corp.co. "
        "Also, we decided to use PostgreSQL for data storage. "
        "Remember, they strictly prefer a minimalist light theme UI, do not build a dark mode."
    )
    
    print("[1] Extracting candidates from raw conversation logs...")
    print(f"Log text: \"{chat_log}\"\n")
    
    extraction = client.extract_memories(chat_log, project="Helios", source="agent_chat_log")
    candidates = extraction.get("candidates", [])
    conflicts = extraction.get("conflicts", [])
    
    print(f"Found {len(candidates)} candidate memories:")
    for c in candidates:
        print(f" - [{c['memory_type']}] text: \"{c['text']}\"")
        print(f"   importance: {c['importance']:.2f} | sensitivity: {c['sensitivity']} | action: {c['recommended_action']}")
    print("")

    if conflicts:
        print(f"[!] Warning: Found {len(conflicts)} potential conflicts:")
        for conf in conflicts:
            print(f" - {conf['conflict_type']}: {conf['reason']}")
            print(f"   New candidate: \"{conf['candidate_text']}\"")
            print(f"   Existing fact: \"{conf['existing_text']}\"")
        print("")

    # 3. Simulate human-in-the-loop approval of one candidate
    pending = client.list_candidates("Helios")
    if pending:
        target_cand = pending[0]
        print(f"[2] Simulating human approval of candidate: {target_cand['candidate_id']}")
        approved = client.approve_candidate(target_cand['candidate_id'], notes="Approved via agent bootstrap script")
        print(f"Successfully approved! Stored Memory ID: {approved['memory_id']}\n")

    # 4. Directly write a core project fact (bypassing inbox stage if needed)
    print("[3] Directly writing a project fact memory record...")
    direct_mem = client.write_memory(
        text="Helios database configuration must use PostgreSQL in production.",
        project="Helios",
        memory_type="constraint",
        subject="database",
        importance=0.8,
        confidence=0.9,
        notes="Specified during initial onboarding call"
    )
    print(f"Stored Direct Memory: {direct_mem['memory_id']}\n")

    # 5. Trigger Memory Consolidation/Compaction
    print("[4] Triggering Memory Consolidation/Compaction for project 'Helios'...")
    consolidation_res = client.consolidate_memories("Helios")
    print(f"Compaction worker output: {consolidation_res}\n")

    # 6. Retrieve memory context for an agent query
    query = "What should I know about Helios project design constraints and databases?"
    print(f"[5] Simulating Agent Retrieval Playground...")
    print(f"Query: \"{query}\"\n")
    
    retrieved = client.retrieve_memories(query, project="Helios", top_k=5)
    print(f"Retrieved {len(retrieved)} relevant memories:")
    for i, r in enumerate(retrieved, 1):
        print(f" {i}. [{r['memory_type']}] {r['text']}")
        print(f"    relevance score: {r['score']:.3f} | reason: {r['reason']}")
    print("")

    # 7. Inject memories into system prompt context
    print("[6] Preparing context for LLM Chat Prompt injection:")
    context_lines = []
    for r in retrieved:
        context_lines.append(f"- [{r['memory_type'].upper()}] {r['text']}")
    
    injected_context = "\n".join(context_lines)
    
    system_prompt = f"""You are a helpful coding and engineering assistant.
Below are relevant memories, constraints, and project preferences associated with this workspace.
You MUST adhere to these facts and constraints:

=== RETRIEVED MEMORIES ===
{injected_context}
==========================

Respond to the user's request, ensuring you do not contradict any memories listed above."""

    print("-----------------------------------------------------------------")
    print("GENERATE SYSTEM PROMPT INJECTION:")
    print("-----------------------------------------------------------------")
    print(system_prompt)
    print("-----------------------------------------------------------------")
    print("\n[*] Demonstration complete.")

if __name__ == "__main__":
    run_demo()
