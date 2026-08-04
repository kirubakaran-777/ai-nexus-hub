"""
providers/lepton_provider.py — Lepton AI API adapter.

Validation: Minimal chat completion call
Models:     Hardcoded popular models
Usage:      Extracted from chat completion response

Lepton AI provides developer-friendly inference with an OpenAI-compatible API.
"""

import time
import httpx
from .base import BaseProvider, ValidationResult, InferenceResult


LEPTON_MODELS = [
    "llama3-8b",
    "llama3-70b",
    "mixtral-8x7b",
    "mistral-7b",
    "qwen2-72b",
]


class LeptonProvider(BaseProvider):
    name = "lepton"
    display_name = "Lepton AI"
    base_url = "https://api.lepton.ai/v1"
    docs_url = "https://www.lepton.ai/docs"
    color = "#7c3aed"  # Lepton purple

    async def validate_key(self, api_key: str) -> ValidationResult:
        """Validate by making a minimal chat completion."""
        try:
            async with httpx.AsyncClient(timeout=20) as client:
                # Try listing models first
                resp = await client.get(
                    f"{self.base_url}/models",
                    headers={"Authorization": f"Bearer {api_key}"}
                )

                if resp.status_code == 200:
                    data = resp.json()
                    models = sorted([m["id"] for m in data.get("data", [])])
                    if not models:
                        models = LEPTON_MODELS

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
                    # Fallback: try a minimal inference
                    resp2 = await client.post(
                        f"{self.base_url}/chat/completions",
                        headers={
                            "Authorization": f"Bearer {api_key}",
                            "Content-Type": "application/json"
                        },
                        json={
                            "model": "llama3-8b",
                            "messages": [{"role": "user", "content": "hi"}],
                            "max_tokens": 5
                        }
                    )
                    if resp2.status_code == 200:
                        return ValidationResult(
                            is_valid=True,
                            message=f"Valid — {len(LEPTON_MODELS)} models available",
                            models=LEPTON_MODELS
                        )
                    return ValidationResult(
                        is_valid=False,
                        message=f"Unexpected response: {resp.status_code}",
                        error=resp.text[:200]
                    )
        except httpx.TimeoutException:
            return ValidationResult(
                is_valid=False, message="Connection timed out",
                error="Request to Lepton AI timed out after 20s"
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
                    models = sorted([m["id"] for m in resp.json().get("data", [])])
                    return models if models else LEPTON_MODELS
        except Exception:
            pass
        return LEPTON_MODELS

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
