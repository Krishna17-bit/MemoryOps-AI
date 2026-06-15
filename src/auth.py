from __future__ import annotations
import hashlib
from fastapi import Security, HTTPException, status
from fastapi.security.api_key import APIKeyHeader
from pydantic import BaseModel
from src.models import Organization, Workspace, APIKeyRecord
from src.db_adapter import get_api_key_by_hash, save_api_key, save_org, save_workspace, list_orgs

# Header dependency configuration
API_KEY_HEADER = APIKeyHeader(name="X-API-Key", auto_error=False)

class APIKeyContext(BaseModel):
    org_id: str
    workspace_id: str
    key_name: str

def hash_key(key: str) -> str:
    """Generate SHA-256 hash of API key for secure storage."""
    return hashlib.sha256(key.encode('utf-8')).hexdigest()

def verify_api_key(api_key_header: str | None = Security(API_KEY_HEADER)) -> APIKeyContext:
    """
    Dependency to validate API Key header.
    Raises 401 Unauthorized if the key is missing, invalid, or revoked.
    """
    if not api_key_header:
        # Check if running locally in sandbox or local-first without key (fallback)
        # However, for API server access, we require a key. Let's enforce key verification.
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing API Key. Provide it in the 'X-API-Key' header."
        )
    
    hashed = hash_key(api_key_header.strip())
    key_record = get_api_key_by_hash(hashed)
    
    if not key_record or key_record.get('status') == 'revoked':
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or revoked API Key."
        )
        
    return APIKeyContext(
        org_id=key_record['org_id'],
        workspace_id=key_record['workspace_id'],
        key_name=key_record['name']
    )

def seed_default_auth() -> str:
    """
    Seeds a default organization, workspace, and developer API key
    if the database is currently empty.
    Returns the raw developer key so it can be displayed/logged.
    """
    existing_orgs = list_orgs()
    default_dev_key = "memoryops_dev_key_123456"
    
    if not existing_orgs:
        # Create default organization
        org = Organization(org_id="default_org", name="Default Organization")
        save_org(org)
        
        # Create default workspace
        ws = Workspace(workspace_id="default_workspace", org_id=org.org_id, name="Default Workspace")
        save_workspace(ws)
        
        # Create default active API key for local testing
        hashed = hash_key(default_dev_key)
        key_rec = APIKeyRecord(
            org_id=org.org_id,
            workspace_id="all", # Scoped to all workspaces
            masked_key="memoryops_dev_key_...456",
            hashed_key=hashed,
            name="Default Local Dev Key"
        )
        save_api_key(key_rec)
        
    return default_dev_key
