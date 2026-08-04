"""
providers/huggingface_provider.py — Hugging Face Inference API adapter.

Validation: GET /api/whoami → checks token validity
Models:     Hardcoded popular text-generation models
Usage:      Extracted from inference API response

Hugging Face provides community-hosted inference endpoints.
"""

import time
import httpx
from .base import BaseProvider, ValidationResult, InferenceResult


HF_POPULAR_MODELS = [
    "meta-llama/Meta-Llama-3-8B-Instruct",
    "meta-llama/Meta-Llama-3-70B-Instruct",
    "mistralai/Mistral-7B-Instruct-v0.3",
    "mistralai/Mixtral-8x7B-Instruct-v0.1",
    "microsoft/Phi-3-mini-4k-instruct",
    "google/gemma-2-9b-it",
    "Qwen/Qwen2-7B-Instruct",
]


class HuggingFaceProvider(BaseProvider):
    name = "huggingface"
    display_name = "Hugging Face"
    base_url = "https://api-inference.huggingface.co"
    docs_url = "https://huggingface.co/docs/api-inference"
    color = "#ffcc00"  # Hugging Face yellow

    async def validate_key(self, api_key: str) -> ValidationResult:
        """Validate by calling /api/whoami."""
        try:
            async with httpx.AsyncClient(timeout=15) as client:
                resp = await client.get(
                    "https://huggingface.co/api/whoami",
                    headers={"Authorization": f"Bearer {api_key}"}
                )

                if resp.status_code == 200:
                    data = resp.json()
                    username = data.get("name", "unknown")
                    return ValidationResult(
                        is_valid=True,
                        message=f"Valid — logged in as {username}",
                        models=HF_POPULAR_MODELS
                    )
                elif resp.status_code == 401:
                    return ValidationResult(
                        is_valid=False,
                        message="Invalid API token",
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
                error="Request to Hugging Face timed out after 15s"
            )
        except Exception as e:
            return ValidationResult(
                is_valid=False, message="Connection error", error=str(e)
            )

    async def list_models(self, api_key: str) -> list[str]:
        """Return popular text-generation models."""
        return HF_POPULAR_MODELS

    async def test_inference(
        self, api_key: str, model: str, prompt: str
    ) -> InferenceResult:
        """Send inference request to HF Inference API."""
        start = time.perf_counter()
        try:
            async with httpx.AsyncClient(timeout=60) as client:
                resp = await client.post(
                    f"{self.base_url}/models/{model}",
                    headers={
                        "Authorization": f"Bearer {api_key}",
                        "Content-Type": "application/json"
                    },
                    json={
                        "inputs": prompt,
                        "parameters": {
                            "max_new_tokens": 150,
                            "return_full_text": False
                        }
                    }
                )
                latency = (time.perf_counter() - start) * 1000

                if resp.status_code == 200:
                    data = resp.json()
                    # Response can be a list or dict
                    if isinstance(data, list) and len(data) > 0:
                        content = data[0].get("generated_text", "")
                    elif isinstance(data, dict):
                        content = data.get("generated_text", str(data))
                    else:
                        content = str(data)

                    return InferenceResult(
                        success=True,
                        response_text=content[:500],
                        model=model,
                        latency_ms=round(latency, 1)
                    )
                elif resp.status_code == 503:
                    return InferenceResult(
                        success=False, model=model,
                        latency_ms=round(latency, 1),
                        error="Model is loading. Please try again in a few seconds."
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
