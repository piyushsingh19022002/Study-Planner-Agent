"""
src/llm/ollama_provider.py
==========================
Ollama LLM provider — communicates with the local Ollama service.

All Ollama-specific code is isolated here.  The rest of the application
imports only LLMProvider from src.llm.base.

Ollama is a local LLM runtime.  It serves open-source models
(Llama 3, Phi-3, Gemma, Mistral, …) directly on the developer's machine
without requiring any API key or internet connection.

To install Ollama:  https://ollama.com/download
To pull a model:    ollama pull llama3.2

Configuration (via .env / environment):
    OLLAMA_BASE_URL  — optional: defaults to "http://localhost:11434"
    OLLAMA_MODEL     — required: model tag, e.g. "llama3.2"
"""

from __future__ import annotations

import httpx
import ollama

from src.llm.base import (
    LLMConfigurationError,
    LLMProvider,
    LLMProviderError,
    LLMProviderUnavailableError,
)
from src.config.settings import settings


class OllamaProvider(LLMProvider):
    """
    LLM provider that routes requests to a locally running Ollama server.

    No API key is required — Ollama runs entirely on the local machine.

    Usage
    -----
    >>> provider = OllamaProvider()
    >>> reply = provider.generate(
    ...     system_prompt="You are a study planner assistant.",
    ...     user_prompt="Summarize what recursion is in one sentence.",
    ... )
    """

    _DEFAULT_BASE_URL = "http://localhost:11434"

    def __init__(self) -> None:
        """
        Initialise the Ollama provider.

        Reads OLLAMA_BASE_URL and OLLAMA_MODEL from Settings.
        Creates an internal ollama.Client pointed at the configured URL.

        Raises
        ------
        LLMConfigurationError
            If OLLAMA_MODEL is not set.
        """
        model = settings.ollama_model
        if not model:
            raise LLMConfigurationError(
                "OLLAMA_MODEL is not set. "
                "Add it to your .env file:\n\n"
                "    OLLAMA_MODEL=llama3.2\n\n"
                "Then pull the model:  ollama pull llama3.2"
            )

        base_url = settings.ollama_base_url or self._DEFAULT_BASE_URL

        # ollama.Client wraps the HTTP connection — no network call here.
        self._client   = ollama.Client(host=base_url)
        self._model    = model
        self._base_url = base_url

    # ── LLMProvider interface ─────────────────────────────────────────────────

    @property
    def name(self) -> str:
        return "ollama"

    def generate(
        self,
        system_prompt: str,
        user_prompt:   str,
    ) -> str:
        """
        Send a message pair to Ollama and return the text reply.

        Parameters
        ----------
        system_prompt : str
            Role/behaviour instructions for the model.
        user_prompt : str
            The user's message.

        Returns
        -------
        str
            The plain-text reply, stripped of whitespace.

        Raises
        ------
        LLMProviderUnavailableError
            If the local Ollama server is not running or not reachable.
        LLMProviderError
            If Ollama returns an error (model not found, etc.).
        """
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user",   "content": user_prompt},
        ]

        try:
            response = self._client.chat(
                model=self._model,
                messages=messages,
            )
            reply: str = response.message.content or ""
            return reply.strip()

        except (httpx.ConnectError, httpx.ConnectTimeout) as exc:
            raise LLMProviderUnavailableError(
                f"Ollama: could not connect to {self._base_url}. "
                "Is the Ollama server running? Start it with: ollama serve"
            ) from exc

        except ollama.ResponseError as exc:
            # Model not found, invalid request, etc.
            raise LLMProviderError(
                f"Ollama response error: {exc}"
            ) from exc

        except ollama.RequestError as exc:
            raise LLMProviderUnavailableError(
                f"Ollama request error (server may be down): {exc}"
            ) from exc

    def __repr__(self) -> str:
        return f"OllamaProvider(model={self._model!r}, url={self._base_url!r})"
