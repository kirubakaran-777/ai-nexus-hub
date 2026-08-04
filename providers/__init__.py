"""
providers/__init__.py — Provider registry.

This module creates a mapping of provider names to their adapter instances.
The routes layer uses get_provider(name) to get the right adapter
without knowing provider-specific implementation details.

Supports 20 AI providers.
"""

from .openai_provider import OpenAIProvider
from .anthropic_provider import AnthropicProvider
from .gemini_provider import GeminiProvider
from .mistral_provider import MistralProvider
from .cohere_provider import CohereProvider
from .groq_provider import GroqProvider
from .perplexity_provider import PerplexityProvider
from .together_provider import TogetherProvider
from .fireworks_provider import FireworksProvider
from .deepseek_provider import DeepSeekProvider
from .ai21_provider import AI21Provider
from .replicate_provider import ReplicateProvider
from .huggingface_provider import HuggingFaceProvider
from .xai_provider import XAIProvider
from .bedrock_provider import BedrockProvider
from .cerebras_provider import CerebrasProvider
from .sambanova_provider import SambaNovaProvider
from .lepton_provider import LeptonProvider
from .deepinfra_provider import DeepinfraProvider
from .ollama_provider import OllamaProvider


# Registry: provider name → adapter instance
PROVIDERS = {
    "openai": OpenAIProvider(),
    "anthropic": AnthropicProvider(),
    "gemini": GeminiProvider(),
    "mistral": MistralProvider(),
    "cohere": CohereProvider(),
    "groq": GroqProvider(),
    "perplexity": PerplexityProvider(),
    "together": TogetherProvider(),
    "fireworks": FireworksProvider(),
    "deepseek": DeepSeekProvider(),
    "ai21": AI21Provider(),
    "replicate": ReplicateProvider(),
    "huggingface": HuggingFaceProvider(),
    "xai": XAIProvider(),
    "bedrock": BedrockProvider(),
    "cerebras": CerebrasProvider(),
    "sambanova": SambaNovaProvider(),
    "lepton": LeptonProvider(),
    "deepinfra": DeepinfraProvider(),
    "ollama": OllamaProvider(),
}


def get_provider(name: str):
    """
    Get a provider adapter by name.
    
    Args:
        name: Provider name (e.g., "openai", "anthropic", "gemini")
        
    Returns:
        BaseProvider instance or None if not found
    """
    return PROVIDERS.get(name.lower())


def get_all_providers() -> dict:
    """Get metadata for all supported providers."""
    return {
        name: provider.get_info()
        for name, provider in PROVIDERS.items()
    }


def get_provider_names() -> list[str]:
    """Get list of all supported provider names."""
    return list(PROVIDERS.keys())
