"""
routes/keys.py — API key management routes.

Endpoints:
  POST   /api/keys              → Add a new API key
  GET    /api/keys              → List all keys (masked)
  DELETE /api/keys/{id}         → Delete a key
  POST   /api/keys/{id}/validate → Validate a specific key
  POST   /api/keys/validate-all  → Validate all keys at once
"""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from typing import Optional

from database import (
    add_api_key, get_all_keys, get_key_by_id,
    get_decrypted_key, update_key_status, delete_api_key
)
from providers import get_provider, get_provider_names, get_all_providers

router = APIRouter(prefix="/api/keys", tags=["API Keys"])


# ─── Request/Response Models ──────────────────────────────────────────────────

class AddKeyRequest(BaseModel):
    provider: str = Field(..., description="Provider name (openai, anthropic, gemini, mistral, cohere, groq)")
    label: str = Field(..., description="Friendly label for this key")
    api_key: str = Field(..., description="The raw API key")
    auto_validate: bool = Field(True, description="Validate immediately after adding")


class KeyResponse(BaseModel):
    id: int
    provider: str
    label: str
    key_masked: str
    status: str
    status_message: str
    models: list
    rate_limits: dict
    last_validated: Optional[str]
    created_at: str


# ─── Routes ───────────────────────────────────────────────────────────────────

@router.get("/providers")
async def list_providers():
    """
    List all supported AI providers with their metadata.
    Frontend uses this to populate the provider selector.
    """
    return {
        "providers": get_all_providers(),
        "provider_names": get_provider_names()
    }


@router.post("", response_model=KeyResponse)
async def add_key(req: AddKeyRequest):
    """
    Add a new API key to the vault.
    
    Backend process:
    1. Validate provider name exists in our registry
    2. Encrypt the API key using Fernet
    3. Store encrypted key + metadata in SQLite
    4. Optionally validate the key immediately
    
    The raw key is NEVER stored — only the encrypted version.
    """
    # Step 1: Check provider exists
    provider = get_provider(req.provider)
    if not provider:
        raise HTTPException(
            status_code=400,
            detail=f"Unknown provider '{req.provider}'. Supported: {get_provider_names()}"
        )
    
    # Step 2 & 3: Encrypt and store
    key_record = await add_api_key(req.provider, req.label, req.api_key)
    print(f"[Keys] Added key #{key_record['id']} for {req.provider} ({req.label})")
    
    # Step 4: Auto-validate if requested
    if req.auto_validate:
        print(f"[Keys] Auto-validating key #{key_record['id']}...")
        result = await provider.validate_key(req.api_key)
        
        status = "valid" if result.is_valid else "invalid"
        await update_key_status(
            key_record["id"],
            status=status,
            status_message=result.message,
            models=result.models,
            rate_limits=result.rate_limits
        )
        
        key_record["status"] = status
        key_record["status_message"] = result.message
        key_record["models"] = result.models
        key_record["rate_limits"] = result.rate_limits
        
        print(f"[Keys] Validation result: {status} — {result.message}")
    
    return key_record


@router.get("")
async def list_keys():
    """
    List all stored API keys (masked, never the raw key).
    
    Returns keys grouped by provider for the dashboard.
    """
    keys = await get_all_keys()
    return {"keys": keys, "count": len(keys)}


@router.delete("/{key_id}")
async def remove_key(key_id: int):
    """
    Delete an API key and all its associated usage logs.
    The encrypted key is permanently removed from the database.
    """
    deleted = await delete_api_key(key_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Key not found")
    
    print(f"[Keys] Deleted key #{key_id}")
    return {"deleted": True, "id": key_id}


@router.post("/{key_id}/validate")
async def validate_key(key_id: int):
    """
    Re-validate a specific API key.
    
    Backend process:
    1. Look up the key record
    2. Decrypt the stored API key
    3. Call the provider's validate_key() method
    4. Update the key's status in the database
    
    This is useful for checking if a key has expired or been revoked.
    """
    # Step 1: Get key record
    key_record = await get_key_by_id(key_id)
    if not key_record:
        raise HTTPException(status_code=404, detail="Key not found")
    
    # Step 2: Decrypt
    raw_key = await get_decrypted_key(key_id)
    
    # Step 3: Get provider and validate
    provider = get_provider(key_record["provider"])
    if not provider:
        raise HTTPException(status_code=400, detail="Unknown provider")
    
    print(f"[Keys] Validating key #{key_id} ({key_record['provider']})...")
    result = await provider.validate_key(raw_key)
    
    # Step 4: Update status
    status = "valid" if result.is_valid else "invalid"
    await update_key_status(
        key_id,
        status=status,
        status_message=result.message,
        models=result.models,
        rate_limits=result.rate_limits
    )
    
    print(f"[Keys] Validation result: {status} — {result.message}")
    
    return {
        "id": key_id,
        "status": status,
        "message": result.message,
        "models": result.models,
        "rate_limits": result.rate_limits,
        "error": result.error
    }


@router.post("/validate-all")
async def validate_all_keys():
    """
    Validate ALL stored API keys at once.
    
    Iterates through every key, decrypts it, calls the provider's
    validation method, and updates the status. Returns a summary.
    """
    keys = await get_all_keys()
    results = []
    
    print(f"[Keys] Validating all {len(keys)} keys...")
    
    for key_record in keys:
        raw_key = await get_decrypted_key(key_record["id"])
        provider = get_provider(key_record["provider"])
        
        if not provider or not raw_key:
            results.append({
                "id": key_record["id"],
                "provider": key_record["provider"],
                "status": "error",
                "message": "Provider not found or key decryption failed"
            })
            continue
        
        result = await provider.validate_key(raw_key)
        status = "valid" if result.is_valid else "invalid"
        
        await update_key_status(
            key_record["id"],
            status=status,
            status_message=result.message,
            models=result.models,
            rate_limits=result.rate_limits
        )
        
        results.append({
            "id": key_record["id"],
            "provider": key_record["provider"],
            "label": key_record["label"],
            "status": status,
            "message": result.message
        })
        
        print(f"  [{key_record['provider']}] {key_record['label']}: {status}")
    
    valid_count = sum(1 for r in results if r["status"] == "valid")
    print(f"[Keys] Validation complete: {valid_count}/{len(results)} valid")
    
    return {
        "results": results,
        "total": len(results),
        "valid": valid_count,
        "invalid": len(results) - valid_count
    }
