"""
providers/base.py — Abstract base class for all AI provider adapters.

Every provider adapter must implement:
  - validate_key(): Check if an API key is valid
  - list_models(): Get available models for the key
  - test_inference(): Send a test prompt and return usage data

The adapter pattern allows us to support any AI provider with a
consistent interface — the routes layer doesn't need to know
provider-specific details.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class ValidationResult:
    """Result of validating an API key."""
    is_valid: bool
    message: str = ""
    models: list[str] = field(default_factory=list)
    rate_limits: dict = field(default_factory=dict)
    error: Optional[str] = None


@dataclass
class InferenceResult:
    """Result of a test inference call."""
    success: bool
    response_text: str = ""
    model: str = ""
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    latency_ms: float = 0
    error: Optional[str] = None


class BaseProvider(ABC):
    """
    Abstract base class for AI provider adapters.
    
    Each provider implements its own validation, model listing,
    and inference logic based on the provider's API.
    """
    
    # Provider metadata — override in subclasses
    name: str = "base"
    display_name: str = "Base Provider"
    base_url: str = ""
    docs_url: str = ""
    color: str = "#666666"  # Accent color for UI
    
    @abstractmethod
    async def validate_key(self, api_key: str) -> ValidationResult:
        """
        Validate an API key by making a lightweight API call.
        
        Most providers don't have a dedicated validation endpoint,
        so we use listing models or a minimal inference call.
        
        Args:
            api_key: The raw API key to validate
            
        Returns:
            ValidationResult with is_valid, models list, and any errors
        """
        pass
    
    @abstractmethod
    async def list_models(self, api_key: str) -> list[str]:
        """
        Fetch available models for the given API key.
        
        Args:
            api_key: The raw API key
            
        Returns:
            List of model ID strings
        """
        pass
    
    @abstractmethod
    async def test_inference(
        self, api_key: str, model: str, prompt: str
    ) -> InferenceResult:
        """
        Send a test inference request and return usage metrics.
        
        Args:
            api_key: The raw API key
            model: The model ID to use
            prompt: The test prompt to send
            
        Returns:
            InferenceResult with response text, token counts, and latency
        """
        pass
    
    def get_info(self) -> dict:
        """Return provider metadata for the frontend."""
        return {
            "name": self.name,
            "display_name": self.display_name,
            "base_url": self.base_url,
            "docs_url": self.docs_url,
            "color": self.color
        }
