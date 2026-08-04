"""
providers/perplexity_provider.py — Perplexity AI API adapter.

Validation: GET /chat/completions (minimal call)
Models:     Hardcoded list (no public models endpoint)
Usage:      Extracted from chat completion response

Perplexity is OpenAI-compatible with search-augmented models.
"""

import time
import httpx
from .base import BaseProvider, ValidationResult, InferenceResult


PERPLEXITY_MODELS = [
    "llama-3.1-sonar-small-128k-online",
    "llama-3.1-sonar-large-128k-online",
    "llama-3.1-sonar-huge-128k-online",
    "llama-3.1-sonar-small-128k-chat",
    "llama-3.1-sonar-large-128k-chat",
]


class PerplexityProvider(BaseProvider):
    name = "perplexity"
    display_name = "Perplexity AI"
    base_url = "https://api.perplexity.ai"
    docs_url = "https://docs.perplexity.ai"
    color = "#20b2aa"  # Perplexity teal

    async def validate_key(self, api_key: str) -> ValidationResult:
        """Validate by making a minimal chat completion call."""
        try:
            async with httpx.AsyncClient(timeout=20) as client:
                resp = await client.post(
                    f"{self.base_url}/chat/completions",
                    headers={
                        "Authorization": f"Bearer {api_key}",
                        "Content-Type": "application/json"
                    },
                    json={
                        "model": "llama-3.1-sonar-small-128k-chat",
                        "messages": [{"role": "user", "content": "hi"}],
                        "max_tokens": 5
                    }
                )

                if resp.status_code == 200:
                    return ValidationResult(
                        is_valid=True,
                        message=f"Valid — {len(PERPLEXITY_MODELS)} models available",
                        models=PERPLEXITY_MODELS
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
                error="Request to Perplexity timed out after 20s"
            )
        except Exception as e:
            return ValidationResult(
                is_valid=False, message="Connection error", error=str(e)
            )

    async def list_models(self, api_key: str) -> list[str]:
        """Return hardcoded model list (no public models endpoint)."""
        return PERPLEXITY_MODELS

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
