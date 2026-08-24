"""
src/llm/base.py
===============
Abstract base class that every LLM provider must implement.

This is the common interface contract.  The rest of the application
depends ONLY on this class — never on GroqProvider or OllamaProvider
directly.

Why an abstract base class?
---------------------------
Without a shared interface, the application would need to know which
provider it is talking to and call different methods.  With this base
class:

    provider: LLMProvider = GroqProvider(...)   # or OllamaProvider(...)
    reply = provider.generate(system, user)      # same call, always

Swapping providers requires zero changes to the calling code.
"""

from __future__ import annotations

from abc import ABC, abstractmethod


class LLMProvider(ABC):
    """
    Abstract interface for a language model provider.

    Every concrete provider (Groq, Ollama, …) must subclass this and
    implement the generate() method.  The rest of the application
    interacts with LLMProvider — never with the concrete subclasses
    directly.
    """

    @abstractmethod
    def generate(
        self,
        system_prompt: str,
        user_prompt:   str,
    ) -> str:
        """
        Send a message pair to the LLM and return the text reply.

        Parameters
        ----------
        system_prompt : str
            Instructions that define the assistant's role/behaviour.
        user_prompt : str
            The user's message or question.

        Returns
        -------
        str
            The plain-text reply, stripped of leading/trailing whitespace.

        Raises
        ------
        LLMProviderError
            If the provider cannot fulfill the request (network error,
            API error, model not found, etc.).
        """

    @property
    @abstractmethod
    def name(self) -> str:
        """Human-readable provider name (e.g. 'groq', 'ollama')."""

    def __repr__(self) -> str:
        return f"{type(self).__name__}()"


# ---------------------------------------------------------------------------
# Application-level exception hierarchy
# ---------------------------------------------------------------------------

class LLMError(RuntimeError):
    """Base class for all LLM-related errors in this application."""


class LLMConfigurationError(LLMError):
    """
    Raised when required configuration (API key, model name, URL) is missing
    or invalid.  Detected at provider initialisation time so problems are
    surfaced as early as possible.
    """


class LLMProviderError(LLMError):
    """
    Raised when a provider fails during a generate() call.
    The original exception is preserved as __cause__.
    Secret values (API keys) are never included in the message.
    """


class LLMProviderUnavailableError(LLMProviderError):
    """
    Raised when a provider is reachable in principle (e.g. the SDK is
    present and configured) but the backend service is not running or
    cannot be reached.

    In auto mode this error triggers fallback to the next provider.
    In explicit provider mode this error is reported as-is.
    """


class LLMAllProvidersFailedError(LLMError):
    """
    Raised by the client in auto mode when every provider has been tried
    and none could fulfill the request.
    """
