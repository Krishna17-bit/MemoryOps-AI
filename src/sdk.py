from __future__ import annotations
import httpx
from typing import Literal

class MemoryOpsClient:
    """
    Python client SDK for MemoryOps AI Server.
    Integrate this client directly into your AI agents' system loops to provide
    structured memory extraction, safety compliance, semantic search, and human-in-the-loop approvals.
    """
    def __init__(self, base_url: str = "http://127.0.0.1:8000", api_key: str | None = None):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        
    def _headers(self) -> dict:
        h = {"Content-Type": "application/json"}
        if self.api_key:
            h["X-API-Key"] = self.api_key
        return h

    def check_health(self) -> dict:
        """Check if the MemoryOps AI server is online."""
        resp = httpx.get(f"{self.base_url}/", headers=self._headers())
        resp.raise_for_status()
        return resp.json()

    def extract_memories(self, text: str, project: str = "default", source: str = "sdk") -> dict:
        """
        Submit a transcript/text log to extract candidate memories and check for conflicts.
        Candidates are added to the human approval queue.
        """
        resp = httpx.post(
            f"{self.base_url}/api/v1/extract",
            json={"text": text, "source": source, "project": project},
            headers=self._headers(),
            timeout=30.0
        )
        resp.raise_for_status()
        return resp.json()

    def list_candidates(self, project: str = "all") -> list[dict]:
        """List all candidate memories currently in the human approval inbox."""
        resp = httpx.get(f"{self.base_url}/api/v1/candidates", params={"workspace_id": project}, headers=self._headers())
        resp.raise_for_status()
        return resp.json()

    def approve_candidate(self, candidate_id: str, notes: str = "") -> dict:
        """Approve a candidate memory, storing it permanently for retrieval."""
        resp = httpx.post(
            f"{self.base_url}/api/v1/candidates/{candidate_id}/approve",
            params={"notes": notes},
            headers=self._headers()
        )
        resp.raise_for_status()
        return resp.json()

    def reject_candidate(self, candidate_id: str) -> dict:
        """Reject and delete a candidate memory from the inbox."""
        resp = httpx.post(f"{self.base_url}/api/v1/candidates/{candidate_id}/reject", headers=self._headers())
        resp.raise_for_status()
        return resp.json()

    def write_memory(
        self,
        text: str,
        project: str = "default",
        memory_type: Literal['preference','project_fact','decision','constraint','deadline','task','contact','sensitive_warning','tool_event','unknown'] = "unknown",
        subject: str = "general",
        importance: float = 0.5,
        confidence: float = 0.5,
        sensitivity: Literal['none','low','medium','high'] = "none",
        notes: str = ""
    ) -> dict:
        """Directly write an approved memory bypass candidate staging."""
        payload = {
            "text": text,
            "workspace_id": project,
            "memory_type": memory_type,
            "subject": subject,
            "importance": importance,
            "confidence": confidence,
            "sensitivity": sensitivity,
            "notes": notes
        }
        resp = httpx.post(f"{self.base_url}/api/v1/memories/write", json=payload, headers=self._headers())
        resp.raise_for_status()
        return resp.json()

    def retrieve_memories(self, query: str, project: str = "All", memory_type: str = "All", top_k: int = 8) -> list[dict]:
        """
        Query approved memories using semantic search and metadata ranking.
        Returns relevant context for prompts.
        """
        payload = {
            "query": query,
            "workspace_id": project,
            "memory_type": memory_type,
            "top_k": top_k
        }
        resp = httpx.post(f"{self.base_url}/api/v1/memories/retrieve", json=payload, headers=self._headers())
        resp.raise_for_status()
        return resp.json()

    def consolidate_memories(self, project: str) -> dict:
        """Trigger a memory consolidation run in a specific workspace."""
        resp = httpx.post(
            f"{self.base_url}/api/v1/memories/consolidate",
            json={"workspace_id": project},
            headers=self._headers()
        )
        resp.raise_for_status()
        return resp.json()

    def update_memory(
        self,
        memory_id: str,
        text: str | None = None,
        pinned: bool | None = None,
        status: str | None = None,
        notes: str | None = None
    ) -> dict:
        """Update an existing memory's text, pinned state, or classification."""
        payload = {}
        if text is not None: payload["text"] = text
        if pinned is not None: payload["pinned"] = pinned
        if status is not None: payload["status"] = status
        if notes is not None: payload["notes"] = notes
        
        resp = httpx.patch(f"{self.base_url}/api/v1/memories/{memory_id}", json=payload, headers=self._headers())
        resp.raise_for_status()
        return resp.json()

    def forget_memory(self, memory_id: str, soft_delete: bool = True) -> dict:
        """Forget (delete) a memory record."""
        resp = httpx.delete(f"{self.base_url}/api/v1/memories/{memory_id}", params={"soft_delete": soft_delete}, headers=self._headers())
        resp.raise_for_status()
        return resp.json()

    def get_audit_trail(self) -> list[dict]:
        """Fetch all recorded memory governance audits."""
        resp = httpx.get(f"{self.base_url}/api/v1/audit", headers=self._headers())
        resp.raise_for_status()
        return resp.json()
