"""
providers/together_provider.py — Together AI API adapter.

Validation: GET /v1/models → 200 means valid
Models:     Parsed from /v1/models response
Usage:      Extracted from chat completion response

Together AI hosts open-source models with an OpenAI-compatible API.
"""

import time
import httpx
from .base import BaseProvider, ValidationResult, InferenceResult


class TogetherProvider(BaseProvider):
    name = "together"
    display_name = "Together AI"
    base_url = "https://api.together.xyz/v1"
    docs_url = "https://docs.together.ai"
    color = "#0f6fff"  # Together blue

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
                    models_list = data if isinstance(data, list) else data.get("data", data.get("models", []))
                    models = sorted([
                        m.get("id", m.get("name", ""))
                        for m in models_list
                        if m.get("type", "") in ["chat", "language", ""]
                    ])[:50]  # Limit to 50 to keep it manageable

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
                error="Request to Together AI timed out after 15s"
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
                data = resp.json()
                models_list = data if isinstance(data, list) else data.get("data", data.get("models", []))
                return sorted([m.get("id", m.get("name", "")) for m in models_list])[:50]
        return []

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
