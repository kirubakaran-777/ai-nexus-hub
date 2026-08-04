"""
providers/ollama_provider.py — Ollama (Local) API adapter.

Validation: GET /api/tags → 200 means Ollama is running
Models:     Parsed from /api/tags response
Usage:      Extracted from /api/chat response

Ollama runs models locally — no API key needed!
The "key" field is used as the base URL (defaults to http://localhost:11434).
"""

import time
import httpx
from .base import BaseProvider, ValidationResult, InferenceResult


class OllamaProvider(BaseProvider):
    name = "ollama"
    display_name = "Ollama (Local)"
    base_url = "http://localhost:11434"
    docs_url = "https://ollama.com/docs"
    color = "#ffffff"  # Ollama white/neutral

    def _get_base_url(self, api_key: str) -> str:
        """
        For Ollama, the 'API key' field is used as the base URL.
        If empty or 'local', use the default localhost URL.
        """
        key = api_key.strip()
        if not key or key.lower() in ("local", "localhost", "default", "ollama"):
            return self.base_url
        # If it looks like a URL, use it directly
        if key.startswith("http"):
            return key.rstrip("/")
        return self.base_url

    async def validate_key(self, api_key: str) -> ValidationResult:
        """Validate by checking if Ollama is running (GET /api/tags)."""
        base = self._get_base_url(api_key)
        try:
            async with httpx.AsyncClient(timeout=10) as client:
                resp = await client.get(f"{base}/api/tags")

                if resp.status_code == 200:
                    data = resp.json()
                    models = sorted([
                        m["name"] for m in data.get("models", [])
                    ])

                    if models:
                        return ValidationResult(
                            is_valid=True,
                            message=f"Connected — {len(models)} models installed",
                            models=models
                        )
                    else:
                        return ValidationResult(
                            is_valid=True,
                            message="Connected — no models installed (run 'ollama pull' to add models)",
                            models=[]
                        )
                else:
                    return ValidationResult(
                        is_valid=False,
                        message=f"Unexpected response: {resp.status_code}",
                        error=resp.text[:200]
                    )
        except httpx.ConnectError:
            return ValidationResult(
                is_valid=False,
                message="Ollama not running",
                error=f"Cannot connect to {base}. Is Ollama running? Start with: ollama serve"
            )
        except httpx.TimeoutException:
            return ValidationResult(
                is_valid=False, message="Connection timed out",
                error=f"Request to {base} timed out after 10s"
            )
        except Exception as e:
            return ValidationResult(
                is_valid=False, message="Connection error", error=str(e)
            )

    async def list_models(self, api_key: str) -> list[str]:
        base = self._get_base_url(api_key)
        try:
            async with httpx.AsyncClient(timeout=10) as client:
                resp = await client.get(f"{base}/api/tags")
                if resp.status_code == 200:
                    return sorted([m["name"] for m in resp.json().get("models", [])])
        except Exception:
            pass
        return []

    async def test_inference(
        self, api_key: str, model: str, prompt: str
    ) -> InferenceResult:
        base = self._get_base_url(api_key)
        start = time.perf_counter()
        try:
            async with httpx.AsyncClient(timeout=120) as client:
                resp = await client.post(
                    f"{base}/api/chat",
                    json={
                        "model": model,
                        "messages": [{"role": "user", "content": prompt}],
                        "stream": False,
                        "options": {"num_predict": 150}
                    }
                )
                latency = (time.perf_counter() - start) * 1000

                if resp.status_code == 200:
                    data = resp.json()
                    content = data.get("message", {}).get("content", "")
                    
                    # Ollama provides token counts differently
                    prompt_tokens = data.get("prompt_eval_count", 0)
                    completion_tokens = data.get("eval_count", 0)
                    
                    return InferenceResult(
                        success=True, response_text=content, model=model,
                        prompt_tokens=prompt_tokens,
                        completion_tokens=completion_tokens,
                        total_tokens=prompt_tokens + completion_tokens,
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
