"""
src/llm/ollama_provider.py
==========================
Ollama LLM provider — communicates with local Ollama service.

Supports generation and function tool calling (for supported Ollama models).
Raises LLMToolCallingNotSupportedError if the configured model/service does not support tool calling.
"""

from __future__ import annotations

import json
from typing import Any

import httpx
import ollama

from src.config.settings import settings
from src.llm.base import (
    LLMConfigurationError,
    LLMProvider,
    LLMProviderError,
    LLMProviderUnavailableError,
    LLMResponse,
    LLMToolCall,
    LLMToolCallingNotSupportedError,
)


class OllamaProvider(LLMProvider):
    """
    LLM provider routing requests to local Ollama server.
    """

    _DEFAULT_BASE_URL = "http://localhost:11434"

    def __init__(self) -> None:
        model = settings.ollama_model
        if not model:
            raise LLMConfigurationError(
                "OLLAMA_MODEL is not set. Add it to your .env file:\n\n"
                "    OLLAMA_MODEL=llama3.2"
            )

        base_url = settings.ollama_base_url or self._DEFAULT_BASE_URL
        self._client = ollama.Client(host=base_url)
        self._model = model
        self._base_url = base_url

    @property
    def name(self) -> str:
        return "ollama"

    def generate(
        self,
        system_prompt: str,
        user_prompt: str,
        tools: list[dict[str, Any]] | None = None,
    ) -> LLMResponse:
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ]

        kwargs: dict[str, Any] = {
            "model": self._model,
            "messages": messages,
        }
        if tools:
            kwargs["tools"] = tools

        try:
            response = self._client.chat(**kwargs)
            message = response.message
            content: str = message.content or ""

            parsed_tool_calls: list[LLMToolCall] = []
            raw_tool_calls = getattr(message, "tool_calls", None)
            if raw_tool_calls:
                for call in raw_tool_calls:
                    fn_name = call.function.name
                    raw_args = call.function.arguments
                    if isinstance(raw_args, str):
                        try:
                            args_dict = json.loads(raw_args)
                        except json.JSONDecodeError:
                            args_dict = {}
                    elif isinstance(raw_args, dict):
                        args_dict = raw_args
                    else:
                        args_dict = {}

                    parsed_tool_calls.append(
                        LLMToolCall(
                            id="",
                            name=fn_name,
                            arguments=args_dict,
                        )
                    )

            return LLMResponse(content=content.strip(), tool_calls=parsed_tool_calls)

        except (httpx.ConnectError, httpx.ConnectTimeout) as exc:
            raise LLMProviderUnavailableError(
                f"Ollama: could not connect to {self._base_url}. Start with: ollama serve"
            ) from exc

        except ollama.ResponseError as exc:
            err_str = str(exc).lower()
            if tools and any(k in err_str for k in ("tool", "support", "not implemented", "unknown")):
                raise LLMToolCallingNotSupportedError(
                    f"Ollama model '{self._model}' does not support tool calling. Details: {exc}"
                ) from exc
            raise LLMProviderError(f"Ollama response error: {exc}") from exc

        except ollama.RequestError as exc:
            raise LLMProviderUnavailableError(f"Ollama request error: {exc}") from exc

    def __repr__(self) -> str:
        return f"OllamaProvider(model={self._model!r}, url={self._base_url!r})"
