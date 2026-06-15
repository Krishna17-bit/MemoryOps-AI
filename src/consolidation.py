from __future__ import annotations
import os
from datetime import datetime, timezone
from src.models import MemoryRecord, AuditEvent
from src.memory_engine import get_embedding
from src.db_adapter import load_memories, save_memories, save_audit_events

def consolidate_workspace_memories(org_id: str, workspace_id: str) -> dict:
    """
    Groups overlapping memories by subject and consolidates them into a single up-to-date fact.
    Outdated source records are marked as 'expired'.
    """
    memories = load_memories(None, org_id=org_id, workspace_id=workspace_id)
    
    # Filter to active approved memories
    active_mems = [m for m in memories if m.status in {'approved', 'pinned'}]
    if len(active_mems) < 2:
        return {"status": "skipped", "message": "Fewer than 2 active memories in workspace. No consolidation needed."}

    # Group by subject
    groups: dict[str, list[MemoryRecord]] = {}
    for m in active_mems:
        groups.setdefault(m.subject, []).append(m)
        
    consolidated_count = 0
    expired_ids = []
    new_memories = []
    
    openai_key = os.getenv("OPENAI_API_KEY")
    gemini_key = os.getenv("GEMINI_API_KEY")
    anthropic_key = os.getenv("ANTHROPIC_API_KEY")
    
    for subject, group in groups.items():
        if len(group) < 2:
            continue
            
        # Perform consolidation
        consolidated_text = ""
        source_texts = "\n".join([f"- {m.text}" for m in group])
        
        system_prompt = (
            "You are an AI memory consolidation service. Your job is to merge a list of overlapping, "
            "similar, or potentially contradictory memories into a single, cohesive, up-to-date memory statement.\n"
            "Ensure you preserve the latest deadlines, correct budgets, preferences, and critical constraints.\n"
            "Ignore superseded or redundant details. Return ONLY the consolidated memory text, no explanations."
        )
        
        user_content = f"Subject area: {subject}\nMemories to consolidate:\n{source_texts}"
        
        # 1. LLM Consolidation path if configured
        if openai_key or gemini_key or anthropic_key:
            try:
                if openai_key:
                    from openai import OpenAI
                    client = OpenAI(api_key=openai_key)
                    resp = client.chat.completions.create(
                        model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
                        messages=[
                            {"role": "system", "content": system_prompt},
                            {"role": "user", "content": user_content}
                        ],
                        temperature=0.0
                    )
                    consolidated_text = resp.choices[0].message.content.strip()
                elif gemini_key:
                    import google.generativeai as genai
                    genai.configure(api_key=gemini_key)
                    model = genai.GenerativeModel(
                        model_name=os.getenv("GEMINI_MODEL", "gemini-1.5-flash"),
                        system_instruction=system_prompt
                    )
                    resp = model.generate_content(user_content)
                    consolidated_text = resp.text.strip()
                elif anthropic_key:
                    import anthropic
                    client = anthropic.Anthropic(api_key=anthropic_key)
                    resp = client.messages.create(
                        model=os.getenv("ANTHROPIC_MODEL", "claude-3-5-sonnet-20241022"),
                        max_tokens=1000,
                        system=system_prompt,
                        messages=[{"role": "user", "content": user_content}],
                        temperature=0.0
                    )
                    consolidated_text = resp.content[0].text.strip()
            except Exception as e:
                print(f"Error in LLM memory consolidation: {e}")
                
        # 2. Local fallback: combine lines cleanly
        if not consolidated_text:
            consolidated_text = f"Consolidated {subject} facts: " + "; ".join([m.text.strip('.') for m in group]) + "."
            
        # Mark source memories as expired
        for m in group:
            m.status = "expired"
            m.updated_at = datetime.now(timezone.utc).isoformat()
            expired_ids.append(m.memory_id)
            
        save_memories(None, group)
        
        # Create new consolidated memory record
        emb = get_embedding(consolidated_text)
        new_record = MemoryRecord(
            org_id=org_id,
            workspace_id=workspace_id,
            text=consolidated_text,
            project=workspace_id,
            subject=subject,
            memory_type=group[0].memory_type,
            status="approved",
            importance=max([m.importance for m in group]),
            confidence=max([m.confidence for m in group]),
            source="consolidation_engine",
            notes=f"Consolidated from memories: {', '.join([m.memory_id for m in group])}",
            embedding=emb
        )
        new_memories.append(new_record)
        consolidated_count += 1
        
    if new_memories:
        save_memories(None, new_memories)
        
        # Log audit log
        audit_event = AuditEvent(
            org_id=org_id,
            workspace_id=workspace_id,
            action="consolidate_memories",
            object_type="workspace",
            object_id=workspace_id,
            details={
                "consolidated_into_count": len(new_memories),
                "expired_records_count": len(expired_ids),
                "expired_ids": expired_ids
            }
        )
        save_audit_events(None, [audit_event])
        
    return {
        "status": "success" if consolidated_count > 0 else "skipped",
        "consolidated_count": consolidated_count,
        "expired_records_count": len(expired_ids),
        "expired_ids": expired_ids
    }
