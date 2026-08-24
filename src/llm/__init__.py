# src/llm/__init__.py
# Exposes the public LLM API at the package level.
#
# The rest of the application should import from here, not from submodules:
#
#   from src.llm import LLMClient
#   from src.llm import LLMConfigurationError, LLMProviderError
#   from src.llm import LLMAllProvidersFailedError

from src.llm.base import (          # noqa: F401
    LLMAllProvidersFailedError,
    LLMConfigurationError,
    LLMError,
    LLMProvider,
    LLMProviderError,
    LLMProviderUnavailableError,
)
from src.llm.client          import LLMClient           # noqa: F401
from src.llm.groq_provider   import GroqProvider        # noqa: F401
from src.llm.ollama_provider import OllamaProvider      # noqa: F401

__all__ = [
    # Client
    "LLMClient",
    # Providers
    "GroqProvider",
    "OllamaProvider",
    # Base / interface
    "LLMProvider",
    # Errors
    "LLMError",
    "LLMConfigurationError",
    "LLMProviderError",
    "LLMProviderUnavailableError",
    "LLMAllProvidersFailedError",
]
