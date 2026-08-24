"""
src/llm/client.py
=================
LLM Client — provider-independent entry point for language model calls.

Provides generate() for text generation (and tool selection) and
generate_with_tools() for executing a controlled tool-calling flow.
"""

from __future__ import annotations

import json
from typing import Any

from src.config.settings import settings
from src.llm.base import (
    LLMAllProvidersFailedError,
    LLMConfigurationError,
    LLMProvider,
    LLMProviderUnavailableError,
    LLMResponse,
)
from src.llm.groq_provider import GroqProvider
from src.llm.ollama_provider import OllamaProvider
from src.tools.registry import ToolRegistry


_SUPPORTED_PROVIDERS = {"groq", "ollama", "auto"}


class LLMClient:
    """
    Provider-independent LLM client with tool execution support.
    """

    def __init__(self) -> None:
        mode = settings.llm_provider
        if mode not in _SUPPORTED_PROVIDERS:
            raise LLMConfigurationError(
                f"Unsupported LLM_PROVIDER: {mode!r}. Supported values: {sorted(_SUPPORTED_PROVIDERS)}"
            )

        self._mode = mode
        if mode == "groq":
            self._provider: LLMProvider | None = GroqProvider()
        elif mode == "ollama":
            self._provider = OllamaProvider()
        else:
            self._provider = None

    @property
    def mode(self) -> str:
        return self._mode

    @property
    def active_provider(self) -> LLMProvider | None:
        return self._provider

    def generate(
        self,
        system_prompt: str,
        user_prompt: str,
        tools: list[dict[str, Any]] | None = None,
    ) -> LLMResponse:
        """
        Generate a reply from the active LLM provider.
        """
        if self._mode in ("groq", "ollama"):
            assert self._provider is not None
            return self._provider.generate(system_prompt, user_prompt, tools=tools)

        return self._auto_generate(system_prompt, user_prompt, tools=tools)

    def generate_with_tools(
        self,
        system_prompt: str,
        user_prompt: str,
        registry: ToolRegistry,
    ) -> LLMResponse:
        """
        Execute a controlled single tool-call foundation:
        1. Send request to LLM with tool definitions from `registry`.
        2. If LLM requests a tool call:
           a. Parse tool call.
           b. Safely validate & execute Python tool via `ToolRegistry`.
           c. Send tool result back to LLM for final natural-language response.
        3. Return final LLMResponse.
        """
        tool_schemas = registry.get_schemas() if registry.list_tools() else None

        # 1. Initial request to LLM with tool definitions
        initial_response = self.generate(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            tools=tool_schemas,
        )

        if not initial_response.has_tool_calls:
            return initial_response

        # 2. Process tool calls
        results_summary: list[str] = []
        for tool_call in initial_response.tool_calls:
            tool_name = tool_call.name
            args = tool_call.arguments
            tool_res = registry.execute_tool(tool_name, args)
            results_summary.append(
                f"[Tool Executed: {tool_name}]\n"
                f"[Arguments: {json.dumps(args)}]\n"
                f"[Result: {tool_res.to_message_content()}]"
            )

        combined_tool_results = "\n\n".join(results_summary)
        followup_user_prompt = (
            f"{user_prompt}\n\n"
            f"--- Tool Execution Results ---\n"
            f"{combined_tool_results}\n\n"
            f"Please provide a final natural language response to the user based on these tool results."
        )

        # 3. Final call with tool execution results
        final_response = self.generate(
            system_prompt=system_prompt,
            user_prompt=followup_user_prompt,
        )

        return final_response

    def _auto_generate(
        self,
        system_prompt: str,
        user_prompt: str,
        tools: list[dict[str, Any]] | None = None,
    ) -> LLMResponse:
        failures: list[str] = []

        # Try Groq
        try:
            groq_provider = GroqProvider()
            reply = groq_provider.generate(system_prompt, user_prompt, tools=tools)
            self._provider = groq_provider
            return reply
        except LLMConfigurationError:
            failures.append("groq: not configured")
        except LLMProviderUnavailableError as exc:
            failures.append(f"groq: unavailable — {exc}")

        # Try Ollama
        try:
            ollama_provider = OllamaProvider()
            reply = ollama_provider.generate(system_prompt, user_prompt, tools=tools)
            self._provider = ollama_provider
            return reply
        except LLMConfigurationError:
            failures.append("ollama: not configured")
        except LLMProviderUnavailableError as exc:
            failures.append(f"ollama: unavailable — {exc}")

        failure_detail = "\n  ".join(failures)
        raise LLMAllProvidersFailedError(
            f"No LLM provider could be reached.\nAttempted providers:\n  {failure_detail}"
        )

    def __repr__(self) -> str:
        provider_repr = repr(self._provider) if self._provider else "not yet resolved"
        return f"LLMClient(mode={self._mode!r}, provider={provider_repr})"
