"""
src/llm/groq_provider.py
========================
Groq LLM provider — wraps the official Groq Python SDK.

Supports basic generation as well as function tool calling via Groq's OpenAI-compatible API.
"""

from __future__ import annotations

import json
from typing import Any

import groq

from src.config.settings import settings
from src.llm.base import (
    LLMConfigurationError,
    LLMProvider,
    LLMProviderError,
    LLMProviderUnavailableError,
    LLMResponse,
    LLMToolCall,
)


class GroqProvider(LLMProvider):
    """
    LLM provider routing requests to Groq cloud API.
    """

    def __init__(self) -> None:
        api_key = settings.groq_api_key
        if not api_key:
            raise LLMConfigurationError(
                "GROQ_API_KEY is not set. Add it to your .env file:\n\n"
                "    GROQ_API_KEY=gsk_..."
            )

        model = settings.groq_model
        if not model:
            raise LLMConfigurationError(
                "GROQ_MODEL is not set. Add it to your .env file:\n\n"
                "    GROQ_MODEL=llama-3.3-70b-versatile"
            )

        self._client = groq.Groq(api_key=api_key)
        self._model = model

    @property
    def name(self) -> str:
        return "groq"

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
            completion = self._client.chat.completions.create(**kwargs)
            choice = completion.choices[0]
            message = choice.message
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
                            id=getattr(call, "id", "") or "",
                            name=fn_name,
                            arguments=args_dict,
                        )
                    )

            return LLMResponse(content=content.strip(), tool_calls=parsed_tool_calls)

        except groq.APIConnectionError as exc:
            raise LLMProviderUnavailableError(
                f"Groq: could not connect to API. Details: {exc}"
            ) from exc

        except groq.AuthenticationError as exc:
            raise LLMProviderError(
                "Groq: authentication failed. Check GROQ_API_KEY."
            ) from exc

        except groq.GroqError as exc:
            raise LLMProviderError(f"Groq API error: {exc}") from exc

    def __repr__(self) -> str:
        return f"GroqProvider(model={self._model!r})"
