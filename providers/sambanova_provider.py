"""
providers/sambanova_provider.py — SambaNova API adapter.

Validation: GET /v1/models → 200 means valid
Models:     Parsed from /v1/models response
Usage:      Extracted from chat completion response

SambaNova provides enterprise AI on custom hardware.
OpenAI-compatible API.
"""

import time
import httpx
from .base import BaseProvider, ValidationResult, InferenceResult


SAMBANOVA_MODELS = [
    "Meta-Llama-3-70B-Instruct",
    "Meta-Llama-3-8B-Instruct",
    "Meta-Llama-3.1-405B-Instruct",
    "Meta-Llama-3.1-70B-Instruct",
    "Meta-Llama-3.1-8B-Instruct",
]


class SambaNovaProvider(BaseProvider):
    name = "sambanova"
    display_name = "SambaNova"
    base_url = "https://api.sambanova.ai/v1"
    docs_url = "https://docs.sambanova.ai"
    color = "#00c853"  # SambaNova green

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
                    models = sorted([m["id"] for m in data.get("data", [])])
                    if not models:
                        models = SAMBANOVA_MODELS

                    return ValidationResult(
                        is_valid=True,
                        message=f"Valid — {len(models)} models available",
                        models=models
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
                is_valid=False, message="Connection timed out",
                error="Request to SambaNova timed out after 15s"
            )
        except Exception as e:
            return ValidationResult(
                is_valid=False, message="Connection error", error=str(e)
            )

    async def list_models(self, api_key: str) -> list[str]:
        async with httpx.AsyncClient(timeout=15) as client:
            resp = await client.get(
                f"{self.base_url}/models",
                headers={"Authorization": f"Bearer {api_key}"}
            )
            if resp.status_code == 200:
                models = sorted([m["id"] for m in resp.json().get("data", [])])
                return models if models else SAMBANOVA_MODELS
        return SAMBANOVA_MODELS

    async def test_inference(
        self, api_key: str, model: str, prompt: str
    ) -> InferenceResult:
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
                        success=True, response_text=content, model=model,
                        prompt_tokens=usage.get("prompt_tokens", 0),
                        completion_tokens=usage.get("completion_tokens", 0),
                        total_tokens=usage.get("total_tokens", 0),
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
