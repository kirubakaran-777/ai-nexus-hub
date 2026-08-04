"""
providers/bedrock_provider.py — Amazon Bedrock API adapter.

Validation: Simplified check using AWS credentials
Models:     Hardcoded popular Bedrock models
Usage:      Extracted from invoke response

Amazon Bedrock requires AWS credentials (Access Key ID + Secret Access Key).
For simplicity, users input them as: ACCESS_KEY_ID:SECRET_ACCESS_KEY
The region defaults to us-east-1.
"""

import time
import hashlib
import hmac
import json
from datetime import datetime, timezone
import httpx
from .base import BaseProvider, ValidationResult, InferenceResult


BEDROCK_MODELS = [
    "amazon.titan-text-express-v1",
    "amazon.titan-text-lite-v1",
    "anthropic.claude-3-sonnet-20240229-v1:0",
    "anthropic.claude-3-haiku-20240307-v1:0",
    "meta.llama3-8b-instruct-v1:0",
    "meta.llama3-70b-instruct-v1:0",
    "mistral.mistral-7b-instruct-v0:2",
    "mistral.mixtral-8x7b-instruct-v0:1",
    "cohere.command-r-plus-v1:0",
]


def _parse_aws_key(api_key: str) -> tuple[str, str, str]:
    """Parse ACCESS_KEY_ID:SECRET_ACCESS_KEY[:REGION] format."""
    parts = api_key.split(":")
    if len(parts) >= 2:
        access_key = parts[0].strip()
        secret_key = parts[1].strip()
        region = parts[2].strip() if len(parts) > 2 else "us-east-1"
        return access_key, secret_key, region
    raise ValueError("Expected format: ACCESS_KEY_ID:SECRET_ACCESS_KEY[:REGION]")


def _sign_aws_request(method, url, headers, body, access_key, secret_key, region, service="bedrock"):
    """Create AWS Signature V4 for the request (simplified)."""
    now = datetime.now(timezone.utc)
    date_stamp = now.strftime("%Y%m%d")
    amz_date = now.strftime("%Y%m%dT%H%M%SZ")
    
    headers["x-amz-date"] = amz_date
    
    # This is a simplified signer — for production, use botocore
    credential_scope = f"{date_stamp}/{region}/{service}/aws4_request"
    
    from urllib.parse import urlparse
    parsed = urlparse(url)
    canonical_uri = parsed.path or "/"
    canonical_querystring = parsed.query or ""
    
    # Sorted headers
    signed_headers_list = sorted(headers.keys())
    signed_headers = ";".join(h.lower() for h in signed_headers_list)
    canonical_headers = "".join(
        f"{h.lower()}:{headers[h].strip()}\n" for h in signed_headers_list
    )
    
    payload_hash = hashlib.sha256(body.encode() if isinstance(body, str) else body).hexdigest()
    headers["x-amz-content-sha256"] = payload_hash
    
    # Recalculate with new headers
    signed_headers_list = sorted(headers.keys())
    signed_headers = ";".join(h.lower() for h in signed_headers_list)
    canonical_headers = "".join(
        f"{h.lower()}:{headers[h].strip()}\n" for h in signed_headers_list
    )
    
    canonical_request = f"{method}\n{canonical_uri}\n{canonical_querystring}\n{canonical_headers}\n{signed_headers}\n{payload_hash}"
    
    string_to_sign = f"AWS4-HMAC-SHA256\n{amz_date}\n{credential_scope}\n{hashlib.sha256(canonical_request.encode()).hexdigest()}"
    
    def _sign(key, msg):
        return hmac.new(key, msg.encode(), hashlib.sha256).digest()
    
    signing_key = _sign(
        _sign(
            _sign(
                _sign(f"AWS4{secret_key}".encode(), date_stamp),
                region
            ),
            service
        ),
        "aws4_request"
    )
    
    signature = hmac.new(signing_key, string_to_sign.encode(), hashlib.sha256).hexdigest()
    
    headers["Authorization"] = (
        f"AWS4-HMAC-SHA256 Credential={access_key}/{credential_scope}, "
        f"SignedHeaders={signed_headers}, Signature={signature}"
    )
    
    return headers


class BedrockProvider(BaseProvider):
    name = "bedrock"
    display_name = "Amazon Bedrock"
    base_url = "https://bedrock-runtime.us-east-1.amazonaws.com"
    docs_url = "https://docs.aws.amazon.com/bedrock"
    color = "#ff9900"  # AWS orange

    async def validate_key(self, api_key: str) -> ValidationResult:
        """Validate AWS credentials by calling ListFoundationModels."""
        try:
            access_key, secret_key, region = _parse_aws_key(api_key)
            
            url = f"https://bedrock.{region}.amazonaws.com/foundation-models"
            headers = {
                "Host": f"bedrock.{region}.amazonaws.com",
                "Content-Type": "application/json",
            }
            
            headers = _sign_aws_request(
                "GET", url, headers, "", access_key, secret_key, region, "bedrock"
            )
            
            async with httpx.AsyncClient(timeout=15) as client:
                resp = await client.get(url, headers=headers)
                
                if resp.status_code == 200:
                    return ValidationResult(
                        is_valid=True,
                        message=f"Valid — {len(BEDROCK_MODELS)} popular models listed",
                        models=BEDROCK_MODELS
                    )
                elif resp.status_code in (401, 403):
                    return ValidationResult(
                        is_valid=False,
                        message="Invalid AWS credentials",
                        error=f"AWS auth failed ({resp.status_code})"
                    )
                else:
                    return ValidationResult(
                        is_valid=False,
                        message=f"Unexpected response: {resp.status_code}",
                        error=resp.text[:200]
                    )
        except ValueError as e:
            return ValidationResult(
                is_valid=False,
                message="Invalid credential format",
                error=str(e)
            )
        except httpx.TimeoutException:
            return ValidationResult(
                is_valid=False, message="Connection timed out",
                error="Request to AWS Bedrock timed out after 15s"
            )
        except Exception as e:
            return ValidationResult(
                is_valid=False, message="Connection error", error=str(e)
            )

    async def list_models(self, api_key: str) -> list[str]:
        """Return hardcoded popular Bedrock models."""
        return BEDROCK_MODELS

    async def test_inference(
        self, api_key: str, model: str, prompt: str
    ) -> InferenceResult:
        """Invoke a model via Bedrock Runtime API."""
        start = time.perf_counter()
        try:
            access_key, secret_key, region = _parse_aws_key(api_key)
            
            url = f"https://bedrock-runtime.{region}.amazonaws.com/model/{model}/invoke"
            
            # Different models have different payload formats
            if "anthropic" in model:
                body = json.dumps({
                    "anthropic_version": "bedrock-2023-05-31",
                    "max_tokens": 150,
                    "messages": [{"role": "user", "content": prompt}]
                })
            elif "meta" in model:
                body = json.dumps({
                    "prompt": prompt,
                    "max_gen_len": 150
                })
            else:
                body = json.dumps({
                    "inputText": prompt,
                    "textGenerationConfig": {"maxTokenCount": 150}
                })
            
            headers = {
                "Host": f"bedrock-runtime.{region}.amazonaws.com",
                "Content-Type": "application/json",
            }
            
            headers = _sign_aws_request(
                "POST", url, headers, body, access_key, secret_key, region, "bedrock"
            )
            
            async with httpx.AsyncClient(timeout=30) as client:
                resp = await client.post(url, headers=headers, content=body)
                latency = (time.perf_counter() - start) * 1000
                
                if resp.status_code == 200:
                    data = resp.json()
                    # Extract text based on model type
                    if "anthropic" in model:
                        content = data.get("content", [{}])[0].get("text", "")
                    elif "meta" in model:
                        content = data.get("generation", "")
                    else:
                        results = data.get("results", [{}])
                        content = results[0].get("outputText", "") if results else ""
                    
                    return InferenceResult(
                        success=True, response_text=content, model=model,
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
