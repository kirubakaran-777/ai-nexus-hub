"""
providers/anthropic_provider.py — Anthropic (Claude) API adapter.

Validation: Minimal POST /v1/messages call
Models:     Hardcoded list (no public models endpoint)
Usage:      Extracted from messages response
"""

import time
import httpx
from .base import BaseProvider, ValidationResult, InferenceResult


# Anthropic doesn't have a public models listing endpoint,
# so we maintain a curated list of their latest models.
ANTHROPIC_MODELS = [
    "claude-sonnet-4-20250514",
    "claude-3-5-haiku-20241022",
    "claude-3-5-sonnet-20241022",
    "claude-3-opus-20240229",
    "claude-3-haiku-20240307",
]


class AnthropicProvider(BaseProvider):
    name = "anthropic"
    display_name = "Anthropic (Claude)"
    base_url = "https://api.anthropic.com/v1"
    docs_url = "https://docs.anthropic.com"
    color = "#d97757"  # Anthropic orange/terracotta
    
    async def validate_key(self, api_key: str) -> ValidationResult:
        """Validate by making a minimal messages API call."""
        try:
            async with httpx.AsyncClient(timeout=20) as client:
                resp = await client.post(
                    f"{self.base_url}/messages",
                    headers={
                        "x-api-key": api_key,
                        "anthropic-version": "2023-06-01",
                        "Content-Type": "application/json"
                    },
                    json={
                        "model": "claude-3-haiku-20240307",
                        "max_tokens": 5,
                        "messages": [{"role": "user", "content": "hi"}]
                    }
                )
                
                if resp.status_code == 200:
                    return ValidationResult(
                        is_valid=True,
                        message=f"Valid — {len(ANTHROPIC_MODELS)} models available",
                        models=ANTHROPIC_MODELS
                    )
                elif resp.status_code == 401:
                    return ValidationResult(
                        is_valid=False,
                        message="Invalid API key",
                        error="Authentication failed (401)"
                    )
                elif resp.status_code == 400:
                    # Some 400 errors still mean the key is valid
                    # (e.g., model not available on this plan)
                    error_data = resp.json()
                    error_type = error_data.get("error", {}).get("type", "")
                    if error_type in ["invalid_request_error"]:
                        return ValidationResult(
                            is_valid=True,
                            message=f"Valid (limited plan) — {len(ANTHROPIC_MODELS)} models listed",
                            models=ANTHROPIC_MODELS
                        )
                    return ValidationResult(
                        is_valid=False,
                        message="Validation failed",
                        error=resp.text[:200]
                    )
                else:
                    return ValidationResult(
                        is_valid=False,
                        message=f"Unexpected response: {resp.status_code}",
                        error=resp.text[:200]
                    )
        except httpx.TimeoutException:
            return ValidationResult(
                is_valid=False,
                message="Connection timed out",
                error="Request to Anthropic timed out after 20s"
            )
        except Exception as e:
            return ValidationResult(
                is_valid=False,
                message="Connection error",
                error=str(e)
            )
    
    async def list_models(self, api_key: str) -> list[str]:
        """Return hardcoded model list (no public endpoint)."""
        return ANTHROPIC_MODELS
    
    async def test_inference(
        self, api_key: str, model: str, prompt: str
    ) -> InferenceResult:
        """Send a messages API request and track usage."""
        start = time.perf_counter()
        
        try:
            async with httpx.AsyncClient(timeout=30) as client:
                resp = await client.post(
                    f"{self.base_url}/messages",
                    headers={
                        "x-api-key": api_key,
                        "anthropic-version": "2023-06-01",
                        "Content-Type": "application/json"
                    },
                    json={
                        "model": model,
                        "max_tokens": 150,
                        "messages": [{"role": "user", "content": prompt}]
                    }
                )
                
                latency = (time.perf_counter() - start) * 1000
                
                if resp.status_code == 200:
                    data = resp.json()
                    usage = data.get("usage", {})
                    content = data.get("content", [{}])[0].get("text", "")
                    
                    return InferenceResult(
                        success=True,
                        response_text=content,
                        model=model,
                        prompt_tokens=usage.get("input_tokens", 0),
                        completion_tokens=usage.get("output_tokens", 0),
                        total_tokens=usage.get("input_tokens", 0) + usage.get("output_tokens", 0),
                        latency_ms=round(latency, 1)
                    )
                else:
                    return InferenceResult(
                        success=False,
                        model=model,
                        latency_ms=round(latency, 1),
                        error=f"API error {resp.status_code}: {resp.text[:200]}"
                    )
        except Exception as e:
            latency = (time.perf_counter() - start) * 1000
            return InferenceResult(
                success=False,
                model=model,
                latency_ms=round(latency, 1),
                error=str(e)
            )
