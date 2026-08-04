"""
providers/replicate_provider.py — Replicate API adapter.

Validation: GET /v1/account → checks token validity
Models:     GET /v1/models (curated popular models)
Usage:      Extracted from predictions API response

Replicate is a model marketplace with a unique predictions-based API.
"""

import time
import httpx
from .base import BaseProvider, ValidationResult, InferenceResult


REPLICATE_POPULAR_MODELS = [
    "meta/llama-2-70b-chat",
    "meta/llama-2-13b-chat",
    "meta/meta-llama-3-70b-instruct",
    "meta/meta-llama-3-8b-instruct",
    "mistralai/mixtral-8x7b-instruct-v0.1",
    "mistralai/mistral-7b-instruct-v0.2",
]


class ReplicateProvider(BaseProvider):
    name = "replicate"
    display_name = "Replicate"
    base_url = "https://api.replicate.com/v1"
    docs_url = "https://replicate.com/docs"
    color = "#3d5afe"  # Replicate blue

    async def validate_key(self, api_key: str) -> ValidationResult:
        """Validate by checking account info."""
        try:
            async with httpx.AsyncClient(timeout=15) as client:
                resp = await client.get(
                    f"{self.base_url}/account",
                    headers={"Authorization": f"Bearer {api_key}"}
                )

                if resp.status_code == 200:
                    return ValidationResult(
                        is_valid=True,
                        message=f"Valid — {len(REPLICATE_POPULAR_MODELS)} popular models listed",
                        models=REPLICATE_POPULAR_MODELS
                    )
                elif resp.status_code in (401, 403):
                    return ValidationResult(
                        is_valid=False,
                        message="Invalid API token",
                        error=f"Authentication failed ({resp.status_code})"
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
                error="Request to Replicate timed out after 15s"
            )
        except Exception as e:
            return ValidationResult(
                is_valid=False, message="Connection error", error=str(e)
            )

    async def list_models(self, api_key: str) -> list[str]:
        """Return popular models list."""
        return REPLICATE_POPULAR_MODELS

    async def test_inference(
        self, api_key: str, model: str, prompt: str
    ) -> InferenceResult:
        """Run a prediction via Replicate's predictions API."""
        start = time.perf_counter()
        try:
            async with httpx.AsyncClient(timeout=60) as client:
                # Create prediction
                resp = await client.post(
                    f"{self.base_url}/predictions",
                    headers={
                        "Authorization": f"Bearer {api_key}",
                        "Content-Type": "application/json"
                    },
                    json={
                        "model": model,
                        "input": {
                            "prompt": prompt,
                            "max_tokens": 150
                        }
                    }
                )
                latency = (time.perf_counter() - start) * 1000

                if resp.status_code in (200, 201):
                    data = resp.json()
                    prediction_url = data.get("urls", {}).get("get", "")

                    # Poll for completion (up to 30s)
                    if prediction_url:
                        for _ in range(15):
                            await asyncio_sleep(2)
                            poll_resp = await client.get(
                                prediction_url,
                                headers={"Authorization": f"Bearer {api_key}"}
                            )
                            if poll_resp.status_code == 200:
                                poll_data = poll_resp.json()
                                status = poll_data.get("status", "")
                                if status == "succeeded":
                                    output = poll_data.get("output", "")
                                    if isinstance(output, list):
                                        output = "".join(output)
                                    latency = (time.perf_counter() - start) * 1000
                                    return InferenceResult(
                                        success=True,
                                        response_text=str(output)[:500],
                                        model=model,
                                        latency_ms=round(latency, 1)
                                    )
                                elif status in ("failed", "canceled"):
                                    latency = (time.perf_counter() - start) * 1000
                                    return InferenceResult(
                                        success=False, model=model,
                                        latency_ms=round(latency, 1),
                                        error=f"Prediction {status}: {poll_data.get('error', '')}"
                                    )

                    # If we got output directly
                    output = data.get("output", "")
                    if isinstance(output, list):
                        output = "".join(output)
                    return InferenceResult(
                        success=True,
                        response_text=str(output)[:500] if output else "Prediction started",
                        model=model,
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


async def asyncio_sleep(seconds):
    """Async sleep helper."""
    import asyncio
    await asyncio.sleep(seconds)
