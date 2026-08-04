"""
providers/openai_provider.py — OpenAI API adapter.

Validation: GET /v1/models → 200 means valid
Models:     Parsed from /v1/models response
Usage:      Extracted from chat completion response + rate-limit headers
"""

import time
import httpx
from .base import BaseProvider, ValidationResult, InferenceResult


class OpenAIProvider(BaseProvider):
    name = "openai"
    display_name = "OpenAI"
    base_url = "https://api.openai.com/v1"
    docs_url = "https://platform.openai.com/docs"
    color = "#10a37f"  # OpenAI green
    
    async def validate_key(self, api_key: str) -> ValidationResult:
        """Validate by calling GET /v1/models."""
        try:
            async with httpx.AsyncClient(timeout=15) as client:
                resp = await client.get(
                    f"{self.base_url}/models",
                    headers={"Authorization": f"Bearer {api_key}"}
                )
                
                if resp.status_code == 200:
                    data = resp.json()
                    models = sorted([
                        m["id"] for m in data.get("data", [])
                        if any(k in m["id"] for k in ["gpt", "o1", "o3", "o4", "dall-e", "whisper", "tts"])
                    ])
                    
                    # Extract rate limits from headers
                    rate_limits = {}
                    for header in ["x-ratelimit-limit-requests", "x-ratelimit-remaining-requests",
                                   "x-ratelimit-limit-tokens", "x-ratelimit-remaining-tokens"]:
                        if header in resp.headers:
                            rate_limits[header] = resp.headers[header]
                    
                    return ValidationResult(
                        is_valid=True,
                        message=f"Valid — {len(models)} models available",
                        models=models,
                        rate_limits=rate_limits
                    )
                elif resp.status_code == 401:
                    return ValidationResult(
                        is_valid=False,
                        message="Invalid API key",
                        error="Authentication failed (401)"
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
                error="Request to OpenAI timed out after 15s"
            )
        except Exception as e:
            return ValidationResult(
                is_valid=False,
                message="Connection error",
                error=str(e)
            )
    
    async def list_models(self, api_key: str) -> list[str]:
        """Fetch all available models."""
        async with httpx.AsyncClient(timeout=15) as client:
            resp = await client.get(
                f"{self.base_url}/models",
                headers={"Authorization": f"Bearer {api_key}"}
            )
            if resp.status_code == 200:
                data = resp.json()
                return sorted([m["id"] for m in data.get("data", [])])
        return []
    
    async def test_inference(
        self, api_key: str, model: str, prompt: str
    ) -> InferenceResult:
        """Send a chat completion request and track usage."""
        start = time.perf_counter()
        
        try:
            async with httpx.AsyncClient(timeout=30) as client:
                resp = await client.post(
                    f"{self.base_url}/chat/completions",
                    headers={
                        "Authorization": f"Bearer {api_key}",
                        "Content-Type": "application/json"
                    },
                    json={
                        "model": model,
                        "messages": [{"role": "user", "content": prompt}],
                        "max_tokens": 150
                    }
                )
                
                latency = (time.perf_counter() - start) * 1000
                
                if resp.status_code == 200:
                    data = resp.json()
                    usage = data.get("usage", {})
                    content = data["choices"][0]["message"]["content"]
                    
                    return InferenceResult(
                        success=True,
                        response_text=content,
                        model=model,
                        prompt_tokens=usage.get("prompt_tokens", 0),
                        completion_tokens=usage.get("completion_tokens", 0),
                        total_tokens=usage.get("total_tokens", 0),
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
