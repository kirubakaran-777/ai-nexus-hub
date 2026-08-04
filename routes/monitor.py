"""
routes/monitor.py — Monitoring, testing, and usage routes.

Endpoints:
  GET    /api/monitor/dashboard    → Aggregated stats
  POST   /api/monitor/test         → Test inference with a provider
  GET    /api/monitor/usage        → Usage logs
  GET    /api/monitor/providers    → All provider info
"""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from typing import Optional

from database import (
    get_key_by_id, get_decrypted_key, get_dashboard_stats,
    get_usage_logs, log_usage
)
from providers import get_provider, get_all_providers

router = APIRouter(prefix="/api/monitor", tags=["Monitoring"])


# ─── Request Models ───────────────────────────────────────────────────────────

class TestInferenceRequest(BaseModel):
    key_id: int = Field(..., description="ID of the API key to use")
    model: str = Field(..., description="Model ID to test with")
    prompt: str = Field("Hello! Please respond with a brief greeting.", description="Test prompt")


# ─── Routes ───────────────────────────────────────────────────────────────────

@router.get("/dashboard")
async def get_dashboard():
    """
    Get aggregated dashboard statistics.
    
    Returns:
    - Total keys, valid/invalid/pending counts
    - Total unique models across all providers
    - Total API requests made and tokens consumed
    - Per-provider breakdown
    """
    stats = await get_dashboard_stats()
    providers_info = get_all_providers()
    
    # Merge provider info with stats
    for name, info in providers_info.items():
        if name in stats["providers"]:
            stats["providers"][name].update(info)
        else:
            stats["providers"][name] = {**info, "total_keys": 0, "valid_keys": 0}
    
    return stats


@router.post("/test")
async def test_inference(req: TestInferenceRequest):
    """
    Send a test inference request to a provider.
    
    Backend process:
    1. Look up the key record and decrypt the API key
    2. Get the provider adapter
    3. Call test_inference() with the model and prompt
    4. Log the usage (tokens, latency) to the database
    5. Return the response + usage metrics
    
    This lets you verify that a key works for actual inference,
    not just authentication. It also creates usage log entries
    that appear on the dashboard.
    """
    # Step 1: Get key and decrypt
    key_record = await get_key_by_id(req.key_id)
    if not key_record:
        raise HTTPException(status_code=404, detail="Key not found")
    
    raw_key = await get_decrypted_key(req.key_id)
    if not raw_key:
        raise HTTPException(status_code=500, detail="Failed to decrypt key")
    
    # Step 2: Get provider
    provider = get_provider(key_record["provider"])
    if not provider:
        raise HTTPException(status_code=400, detail="Unknown provider")
    
    print(f"[Monitor] Testing inference: {key_record['provider']} / {req.model}")
    print(f"[Monitor] Prompt: {req.prompt[:80]}...")
    
    # Step 3: Run inference
    result = await provider.test_inference(raw_key, req.model, req.prompt)
    
    # Step 4: Log usage
    await log_usage(
        key_id=req.key_id,
        provider=key_record["provider"],
        model=req.model,
        prompt_tokens=result.prompt_tokens,
        completion_tokens=result.completion_tokens,
        total_tokens=result.total_tokens,
        latency_ms=result.latency_ms,
        status="success" if result.success else "error"
    )
    
    print(f"[Monitor] Result: {'✅ Success' if result.success else '❌ Failed'}")
    print(f"[Monitor] Tokens: {result.prompt_tokens} in / {result.completion_tokens} out / {result.total_tokens} total")
    print(f"[Monitor] Latency: {result.latency_ms}ms")
    
    # Step 5: Return result
    return {
        "success": result.success,
        "provider": key_record["provider"],
        "model": result.model,
        "response_text": result.response_text,
        "usage": {
            "prompt_tokens": result.prompt_tokens,
            "completion_tokens": result.completion_tokens,
            "total_tokens": result.total_tokens,
        },
        "latency_ms": result.latency_ms,
        "error": result.error
    }


@router.get("/usage")
async def get_usage(limit: int = 50, provider: Optional[str] = None):
    """
    Retrieve usage logs (recent API calls with token counts).
    
    Optionally filter by provider name.
    Each log entry shows: provider, model, tokens used, latency, timestamp.
    """
    logs = await get_usage_logs(limit=limit, provider=provider)
    
    # Calculate aggregates
    total_tokens = sum(log["total_tokens"] for log in logs)
    total_requests = len(logs)
    avg_latency = (
        sum(log["latency_ms"] for log in logs) / total_requests
        if total_requests > 0 else 0
    )
    
    return {
        "logs": logs,
        "summary": {
            "total_requests": total_requests,
            "total_tokens": total_tokens,
            "avg_latency_ms": round(avg_latency, 1)
        }
    }


@router.get("/providers")
async def list_all_providers():
    """Get info about all supported providers (name, URL, color, docs)."""
    return {"providers": get_all_providers()}
