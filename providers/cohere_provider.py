"""
providers/cohere_provider.py — Cohere API adapter.

Validation: POST /v1/check-api-key → dedicated validation endpoint!
Models:     GET /v1/models
Usage:      Extracted from generate/chat response
"""

import time
import httpx
from .base import BaseProvider, ValidationResult, InferenceResult


class CohereProvider(BaseProvider):
    name = "cohere"
    display_name = "Cohere"
    base_url = "https://api.cohere.com/v1"
    docs_url = "https://docs.cohere.com"
    color = "#39594d"  # Cohere dark green
    
    async def validate_key(self, api_key: str) -> ValidationResult:
        """
        Cohere is the ONLY provider with a dedicated validation endpoint!
        POST /v1/check-api-key returns {"valid": true, ...}
        """
        try:
            async with httpx.AsyncClient(timeout=15) as client:
                # Step 1: Check key validity
                resp = await client.post(
                    f"{self.base_url}/check-api-key",
                    headers={"Authorization": f"Bearer {api_key}"}
                )
                
                if resp.status_code == 200:
                    data = resp.json()
                    if data.get("valid"):
                        # Step 2: Fetch models
                        models = await self.list_models(api_key)
                        return ValidationResult(
                            is_valid=True,
                            message=f"Valid — {len(models)} models available",
                            models=models
                        )
                
                return ValidationResult(
                    is_valid=False,
                    message="Invalid API key",
                    error=f"Key check returned: {resp.text[:200]}"
                )
        except httpx.TimeoutException:
            return ValidationResult(
                is_valid=False, message="Connection timed out",
                error="Request to Cohere timed out after 15s"
            )
        except Exception as e:
            return ValidationResult(
                is_valid=False, message="Connection error", error=str(e)
            )
    
    async def list_models(self, api_key: str) -> list[str]:
        try:
            async with httpx.AsyncClient(timeout=15) as client:
                resp = await client.get(
                    f"{self.base_url}/models",
                    headers={"Authorization": f"Bearer {api_key}"}
                )
                if resp.status_code == 200:
                    data = resp.json()
                    return sorted([
                        m["name"] for m in data.get("models", [])
                    ])
        except Exception:
            pass
        return []
    
    async def test_inference(
        self, api_key: str, model: str, prompt: str
    ) -> InferenceResult:
        start = time.perf_counter()
        try:
            async with httpx.AsyncClient(timeout=30) as client:
                resp = await client.post(
                    f"{self.base_url}/chat",
                    headers={
                        "Authorization": f"Bearer {api_key}",
                        "Content-Type": "application/json"
                    },
                    json={
                        "model": model,
                        "message": prompt,
                        "max_tokens": 150
                    }
                )
                latency = (time.perf_counter() - start) * 1000
                
                if resp.status_code == 200:
                    data = resp.json()
                    content = data.get("text", "")
                    meta = data.get("meta", {})
                    tokens = meta.get("tokens", {})
                    input_tokens = tokens.get("input_tokens", 0)
                    output_tokens = tokens.get("output_tokens", 0)
                    
                    return InferenceResult(
                        success=True, response_text=content, model=model,
                        prompt_tokens=input_tokens,
                        completion_tokens=output_tokens,
                        total_tokens=input_tokens + output_tokens,
                        latency_ms=round(latency, 1)
                    )
                else:
                    return InferenceResult(
                        success=False, model=model,
                        latency_ms=round(latency, 1),
                        error=f"API error {resp.status_code}: {resp.text[:200]}"
                    )
        except Exception as e:
            latency = (time.perf_counter() - start) * 1000
            return InferenceResult(
                success=False, model=model,
                latency_ms=round(latency, 1), error=str(e)
            )
