"""
src/llm/base.py
===============
Abstract base class and data structures that every LLM provider must implement.

This is the common interface contract.  The rest of the application
depends ONLY on this module — never on GroqProvider or OllamaProvider
directly.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any


@dataclass
class LLMToolCall:
    """
    Provider-independent representation of a tool call requested by an LLM.

    Fields
    ------
    id        : Tool call identifier (if provided by API)
    name      : Name of the tool requested (e.g. 'add_task')
    arguments : Parsed keyword arguments dictionary for the tool
    """
    id: str
    name: str
    arguments: dict[str, Any]


class LLMResponse(str):
    """
    Application-level response from an LLM.

    Inherits from str for 100% backward compatibility with code/tests expecting
    a simple string return value. Also carries structured tool calling metadata:
      - content        : str | None (the natural language text reply)
      - tool_calls     : list[LLMToolCall] (any tool calls requested by the LLM)
      - has_tool_calls : bool (True if tool_calls is non-empty)
    """

    def __new__(
        cls,
        content: str = "",
        tool_calls: list[LLMToolCall] | None = None,
    ):
        text = content or ""
        obj = super().__new__(cls, text)
        obj.content = content
        obj.tool_calls = tool_calls or []
        return obj

    @property
    def has_tool_calls(self) -> bool:
        """Return True if the LLM requested one or more tool calls."""
        return len(self.tool_calls) > 0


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
        tools: list[dict[str, Any]] | None = None,
    ) -> LLMResponse:
        """
        Send a message pair (and optional tool definitions) to the LLM and
        return an LLMResponse.

        Parameters
        ----------
        system_prompt : Instructions that define the assistant's role/behaviour.
        user_prompt   : The user's message or question.
        tools         : Optional list of OpenAI-compatible tool schemas.

        Returns
        -------
        LLMResponse
            Object containing plain-text reply and any requested tool calls.

        Raises
        ------
        LLMProviderError / LLMToolCallingNotSupportedError
            If the provider fails or does not support tool calling.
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
    Raised when required configuration (API key, model name, URL) is missing.
    """


class LLMProviderError(LLMError):
    """
    Raised when a provider fails during a generate() call.
    The original exception is preserved as __cause__.
    """


class LLMProviderUnavailableError(LLMProviderError):
    """
    Raised when a provider is reachable in principle but backend service is down.
    In auto mode this error triggers fallback.
    """


class LLMToolCallingNotSupportedError(LLMProviderError):
    """
    Raised when the selected LLM provider or model does not support tool calling.
    """


class LLMAllProvidersFailedError(LLMError):
    """
    Raised in auto mode when every provider has been tried and none succeeded.
    """
