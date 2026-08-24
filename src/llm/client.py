"""
src/llm/client.py
=================
LLM Client — provider-independent entry point for language model calls.

This is the ONLY LLM-related class the rest of the application should
use.  It reads the configured provider mode and delegates to the
appropriate concrete provider (GroqProvider or OllamaProvider).

The caller does not need to know which provider is active:

    client = LLMClient()
    reply  = client.generate(system_prompt="...", user_prompt="...")

Provider modes (controlled by LLM_PROVIDER in .env):
    "auto"   — try Groq first; if unavailable fall back to Ollama
    "groq"   — use Groq only; report errors directly, no fallback
    "ollama" — use Ollama only; report errors directly, no fallback

Architecture:
    LLMClient
        ↓
    _build_provider()  or  _auto_select()
        ↓
    ┌──────────┬──────────┐
    GroqProvider   OllamaProvider
        ↓               ↓
    Groq API      Ollama server

What this module does NOT do:
- It does not contain any model-specific logic.
- It does not implement Agent reasoning or tool calling.
- It does not store conversation history.
"""

from __future__ import annotations

from src.config.settings import settings
from src.llm.base import (
    LLMAllProvidersFailedError,
    LLMConfigurationError,
    LLMProvider,
    LLMProviderUnavailableError,
)
from src.llm.groq_provider   import GroqProvider
from src.llm.ollama_provider import OllamaProvider


# ---------------------------------------------------------------------------
# Supported provider names
# ---------------------------------------------------------------------------

_SUPPORTED_PROVIDERS = {"groq", "ollama", "auto"}


# ---------------------------------------------------------------------------
# LLMClient
# ---------------------------------------------------------------------------

class LLMClient:
    """
    Provider-independent LLM client.

    Reads LLM_PROVIDER from configuration and routes generate() calls
    to the appropriate backend provider.

    Usage
    -----
    >>> client = LLMClient()
    >>> reply = client.generate(
    ...     system_prompt="You are a study planner assistant.",
    ...     user_prompt="What study technique helps with memorisation?",
    ... )
    >>> isinstance(reply, str)
    True

    Configuration
    -------------
    Set these in your .env file:

        # Provider selection
        LLM_PROVIDER=auto          # or: groq | ollama

        # Groq (cloud)
        GROQ_API_KEY=gsk_...
        GROQ_MODEL=llama-3.3-70b-versatile

        # Ollama (local)
        OLLAMA_BASE_URL=http://localhost:11434
        OLLAMA_MODEL=llama3.2
    """

    def __init__(self) -> None:
        """
        Initialise the client by selecting and preparing the active provider.

        In "auto" mode, providers are tried in order (Groq first, then
        Ollama) at generate() time, not here.  The client stores a list
        of factory functions instead of a single resolved provider so that
        the fallback ordering is clear and configurable.

        In explicit mode ("groq" or "ollama"), the provider is
        instantiated immediately so configuration errors are caught early.

        Raises
        ------
        LLMConfigurationError
            If LLM_PROVIDER is set to an unrecognised value.
            If an explicit provider is selected but its config is missing.
        """
        mode = settings.llm_provider

        if mode not in _SUPPORTED_PROVIDERS:
            raise LLMConfigurationError(
                f"Unsupported LLM_PROVIDER: {mode!r}. "
                f"Supported values: {sorted(_SUPPORTED_PROVIDERS)}\n"
                "Set it in your .env file:  LLM_PROVIDER=auto"
            )

        self._mode = mode

        if mode == "groq":
            # Instantiate immediately — surface config errors at startup.
            self._provider: LLMProvider | None = GroqProvider()

        elif mode == "ollama":
            # Instantiate immediately — surface config errors at startup.
            self._provider = OllamaProvider()

        else:
            # auto mode: provider resolved lazily in generate()
            self._provider = None

    # ── Public interface ──────────────────────────────────────────────────────

    @property
    def mode(self) -> str:
        """The active provider mode: 'auto', 'groq', or 'ollama'."""
        return self._mode

    @property
    def active_provider(self) -> LLMProvider | None:
        """
        The resolved provider instance, or None in auto mode before first call.
        """
        return self._provider

    def generate(
        self,
        system_prompt: str,
        user_prompt:   str,
    ) -> str:
        """
        Generate a reply from the configured LLM provider.

        In explicit mode the configured provider is used directly.
        In auto mode, Groq is tried first; if it is unavailable
        (LLMProviderUnavailableError), Ollama is tried next.

        Parameters
        ----------
        system_prompt : str
            Role/behaviour instructions for the model.
        user_prompt : str
            The user's message or question.

        Returns
        -------
        str
            The plain-text reply from the active provider.

        Raises
        ------
        LLMAllProvidersFailedError
            (auto mode only) When no provider could fulfill the request.
        LLMProviderError / LLMProviderUnavailableError
            (explicit mode) When the single configured provider fails.
        """
        if self._mode in ("groq", "ollama"):
            # Explicit mode — use the pre-built provider, no fallback.
            assert self._provider is not None
            return self._provider.generate(system_prompt, user_prompt)

        # ── auto mode ─────────────────────────────────────────────────────
        return self._auto_generate(system_prompt, user_prompt)

    # ── Private helpers ───────────────────────────────────────────────────────

    def _auto_generate(self, system_prompt: str, user_prompt: str) -> str:
        """
        Try providers in order: Groq → Ollama.

        Only LLMProviderUnavailableError triggers a fallback.
        Other errors (auth, bad request, programming errors) propagate
        immediately — we don't blindly swallow bugs.
        """
        failures: list[str] = []

        # ── Try Groq ──────────────────────────────────────────────────────
        try:
            groq_provider = GroqProvider()
            reply = groq_provider.generate(system_prompt, user_prompt)
            # Cache the winner for informational access.
            self._provider = groq_provider
            return reply

        except LLMConfigurationError:
            # Groq is simply not configured — not an error worth logging.
            failures.append("groq: not configured (GROQ_API_KEY or GROQ_MODEL missing)")

        except LLMProviderUnavailableError as exc:
            failures.append(f"groq: unavailable — {exc}")

        # ── Try Ollama ────────────────────────────────────────────────────
        try:
            ollama_provider = OllamaProvider()
            reply = ollama_provider.generate(system_prompt, user_prompt)
            self._provider = ollama_provider
            return reply

        except LLMConfigurationError:
            failures.append("ollama: not configured (OLLAMA_MODEL missing)")

        except LLMProviderUnavailableError as exc:
            failures.append(f"ollama: unavailable — {exc}")

        # ── All providers failed ───────────────────────────────────────────
        failure_detail = "\n  ".join(failures)
        raise LLMAllProvidersFailedError(
            "No LLM provider could be reached.\n\n"
            "Attempted providers:\n"
            f"  {failure_detail}\n\n"
            "To fix:\n"
            "  • For Groq: set GROQ_API_KEY and GROQ_MODEL in .env\n"
            "  • For Ollama: run 'ollama serve' and set OLLAMA_MODEL in .env\n"
            "  • Or set LLM_PROVIDER=groq or LLM_PROVIDER=ollama explicitly."
        )

    def __repr__(self) -> str:
        provider_repr = repr(self._provider) if self._provider else "not yet resolved"
        return f"LLMClient(mode={self._mode!r}, provider={provider_repr})"
