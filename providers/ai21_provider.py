"""
providers/ai21_provider.py — AI21 Labs (Jamba) API adapter.

Validation: POST /v1/chat/completions (minimal call)
Models:     Hardcoded list of Jamba models
Usage:      Extracted from chat completion response

AI21 Labs provides the Jamba family of models with an OpenAI-compatible API.
"""

import time
import httpx
from .base import BaseProvider, ValidationResult, InferenceResult


AI21_MODELS = [
    "jamba-1.5-large",
    "jamba-1.5-mini",
    "jamba-instruct",
]


class AI21Provider(BaseProvider):
    name = "ai21"
    display_name = "AI21 Labs"
    base_url = "https://api.ai21.com/studio/v1"
    docs_url = "https://docs.ai21.com"
    color = "#9b59b6"  # AI21 purple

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
                        "model": "jamba-1.5-mini",
                        "messages": [{"role": "user", "content": "hi"}],
                        "max_tokens": 5
                    }
                )

                if resp.status_code == 200:
                    return ValidationResult(
                        is_valid=True,
                        message=f"Valid — {len(AI21_MODELS)} models available",
                        models=AI21_MODELS
                    )
                elif resp.status_code == 401:
                    return ValidationResult(
                        is_valid=False,
                        message="Invalid API key",
                        error="Authentication failed (401)"
                    )
                elif resp.status_code == 400:
                    # A 400 may still indicate a valid key (model issue)
                    error_text = resp.text[:200]
                    if "model" in error_text.lower():
                        return ValidationResult(
                            is_valid=True,
                            message=f"Valid (model access may vary) — {len(AI21_MODELS)} models listed",
                            models=AI21_MODELS
                        )
                    return ValidationResult(
                        is_valid=False,
                        message="Validation failed",
                        error=error_text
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
                error="Request to AI21 timed out after 20s"
            )
        except Exception as e:
            return ValidationResult(
                is_valid=False, message="Connection error", error=str(e)
            )

    async def list_models(self, api_key: str) -> list[str]:
        """Return hardcoded model list."""
        return AI21_MODELS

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
