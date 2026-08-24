"""
src/llm/groq_provider.py
========================
Groq LLM provider — wraps the official Groq Python SDK.

All Groq-specific code is isolated here.  The rest of the application
imports only LLMProvider from src.llm.base.

Configuration (via .env / environment):
    GROQ_API_KEY   — required: your Groq API key
    GROQ_MODEL     — required: model name, e.g. "llama-3.3-70b-versatile"

Useful Groq models (as of 2026):
    llama-3.3-70b-versatile   — recommended default
    llama-3.1-8b-instant      — fastest, smaller
    gemma2-9b-it              — Google Gemma 2 via Groq
    mixtral-8x7b-32768        — longer context window
"""

from __future__ import annotations

import groq

from src.llm.base import (
    LLMConfigurationError,
    LLMProvider,
    LLMProviderError,
    LLMProviderUnavailableError,
)
from src.config.settings import settings


class GroqProvider(LLMProvider):
    """
    LLM provider that routes requests to the Groq cloud API.

    Groq offers high-throughput inference for open-source models
    (Llama, Mixtral, Gemma, …) and provides an OpenAI-compatible
    chat completions API, making its SDK familiar.

    Usage
    -----
    >>> provider = GroqProvider()
    >>> reply = provider.generate(
    ...     system_prompt="You are a study planner assistant.",
    ...     user_prompt="Summarize what recursion is in one sentence.",
    ... )
    """

    def __init__(self) -> None:
        """
        Initialise the Groq provider.

        Reads GROQ_API_KEY and GROQ_MODEL from Settings.
        Creates an internal groq.Groq client.

        Raises
        ------
        LLMConfigurationError
            If GROQ_API_KEY or GROQ_MODEL is not set.
        """
        api_key = settings.groq_api_key
        if not api_key:
            raise LLMConfigurationError(
                "GROQ_API_KEY is not set. "
                "Add it to your .env file:\n\n"
                "    GROQ_API_KEY=gsk_...\n\n"
                "Get a free key at https://console.groq.com"
            )

        model = settings.groq_model
        if not model:
            raise LLMConfigurationError(
                "GROQ_MODEL is not set. "
                "Add it to your .env file:\n\n"
                "    GROQ_MODEL=llama-3.3-70b-versatile\n\n"
                "Other options: llama-3.1-8b-instant, gemma2-9b-it"
            )

        # The API key is passed to the SDK but never stored as a plain
        # attribute — it stays inside the groq.Groq internals so it
        # cannot be accidentally logged via repr(self) or str(self).
        self._client = groq.Groq(api_key=api_key)
        self._model  = model

    # ── LLMProvider interface ─────────────────────────────────────────────────

    @property
    def name(self) -> str:
        return "groq"

    def generate(
        self,
        system_prompt: str,
        user_prompt:   str,
    ) -> str:
        """
        Send a message pair to Groq and return the text reply.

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
            If the Groq service cannot be reached (network error,
            connection timeout, etc.).
        LLMProviderError
            If Groq returns an API-level error (auth failure, rate limit,
            model not found, etc.).
        """
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user",   "content": user_prompt},
        ]

        try:
            completion = self._client.chat.completions.create(
                model=self._model,
                messages=messages,
            )
            reply: str = completion.choices[0].message.content or ""
            return reply.strip()

        except groq.APIConnectionError as exc:
            raise LLMProviderUnavailableError(
                f"Groq: could not connect to the API. "
                f"Check your internet connection. Details: {exc}"
            ) from exc

        except groq.AuthenticationError as exc:
            # Not an availability error — the key is wrong.
            raise LLMProviderError(
                "Groq: authentication failed. "
                "Check that GROQ_API_KEY is correct (key value not shown)."
            ) from exc

        except groq.GroqError as exc:
            # Covers rate limits, bad requests, server errors, etc.
            raise LLMProviderError(
                f"Groq API error: {exc}"
            ) from exc

    def __repr__(self) -> str:
        return f"GroqProvider(model={self._model!r})"
