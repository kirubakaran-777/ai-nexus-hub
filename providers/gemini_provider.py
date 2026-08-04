"""
providers/gemini_provider.py — Google Gemini API adapter.

Validation: GET /v1beta/models?key=KEY → 200 means valid
Models:     Parsed from /v1beta/models response
Usage:      Extracted from generateContent response usageMetadata

Note: Gemini uses query-param auth (?key=) instead of Bearer tokens.
"""

import time
import httpx
from .base import BaseProvider, ValidationResult, InferenceResult


class GeminiProvider(BaseProvider):
    name = "gemini"
    display_name = "Google Gemini"
    base_url = "https://generativelanguage.googleapis.com/v1beta"
    docs_url = "https://ai.google.dev/docs"
    color = "#4285f4"  # Google blue
    
    async def validate_key(self, api_key: str) -> ValidationResult:
        """Validate by listing models with the API key."""
        try:
            async with httpx.AsyncClient(timeout=15) as client:
                resp = await client.get(
                    f"{self.base_url}/models",
                    params={"key": api_key}
                )
                
                if resp.status_code == 200:
                    data = resp.json()
                    models = sorted([
                        m["name"].replace("models/", "")
                        for m in data.get("models", [])
                        if "generateContent" in str(m.get("supportedGenerationMethods", []))
                    ])
                    
                    return ValidationResult(
                        is_valid=True,
                        message=f"Valid — {len(models)} models available",
                        models=models
                    )
                elif resp.status_code == 400:
                    error_msg = resp.json().get("error", {}).get("message", "")
                    return ValidationResult(
                        is_valid=False,
                        message="Invalid API key",
                        error=f"Bad request: {error_msg[:200]}"
                    )
                elif resp.status_code == 403:
                    return ValidationResult(
                        is_valid=False,
                        message="API key not authorized",
                        error="API key lacks required permissions (403)"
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
                error="Request to Gemini timed out after 15s"
            )
        except Exception as e:
            return ValidationResult(
                is_valid=False,
                message="Connection error",
                error=str(e)
            )
    
    async def list_models(self, api_key: str) -> list[str]:
        """Fetch all available generative models."""
        async with httpx.AsyncClient(timeout=15) as client:
            resp = await client.get(
                f"{self.base_url}/models",
                params={"key": api_key}
            )
            if resp.status_code == 200:
                data = resp.json()
                return sorted([
                    m["name"].replace("models/", "")
                    for m in data.get("models", [])
                    if "generateContent" in str(m.get("supportedGenerationMethods", []))
                ])
        return []
    
    async def test_inference(
        self, api_key: str, model: str, prompt: str
    ) -> InferenceResult:
        """Send a generateContent request and track usage."""
        start = time.perf_counter()
        
        try:
            async with httpx.AsyncClient(timeout=30) as client:
                resp = await client.post(
                    f"{self.base_url}/models/{model}:generateContent",
                    params={"key": api_key},
                    headers={"Content-Type": "application/json"},
                    json={
                        "contents": [
                            {"parts": [{"text": prompt}]}
                        ],
                        "generationConfig": {
                            "maxOutputTokens": 150
                        }
                    }
                )
                
                latency = (time.perf_counter() - start) * 1000
                
                if resp.status_code == 200:
                    data = resp.json()
                    usage = data.get("usageMetadata", {})
                    
                    # Extract text from response
                    candidates = data.get("candidates", [])
                    content = ""
                    if candidates:
                        parts = candidates[0].get("content", {}).get("parts", [])
                        content = parts[0].get("text", "") if parts else ""
                    
                    prompt_tokens = usage.get("promptTokenCount", 0)
                    completion_tokens = usage.get("candidatesTokenCount", 0)
                    
                    return InferenceResult(
                        success=True,
                        response_text=content,
                        model=model,
                        prompt_tokens=prompt_tokens,
                        completion_tokens=completion_tokens,
                        total_tokens=prompt_tokens + completion_tokens,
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
