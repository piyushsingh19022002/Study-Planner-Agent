"""
src/tools/base.py
=================
Base classes and data structures for the Tool system.

This module provides a provider-independent abstraction for tools that can be
exposed to an LLM:

    ToolParameter - Schema definition for a single tool parameter
    ToolResult    - Structured result returned after executing a tool
    Tool          - Complete tool definition (name, description, parameters, python function)

What this module does
---------------------
- Defines a standard, provider-neutral representation of a tool.
- Converts tools into standard OpenAI/Groq/Ollama tool schemas via to_openai_tool().
- Provides structured execution (execute()) without using eval() or exec().
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any, Callable


@dataclass
class ToolParameter:
    """
    Definition for a single parameter expected by a tool.

    Fields
    ------
    name        : Parameter identifier (e.g. 'name', 'due', 'estimated_hours')
    type        : Data type ('string', 'number', 'integer', 'boolean', etc.)
    description : Explanation for the LLM describing what this parameter is
    required    : Whether this parameter must be supplied (default True)
    """
    name: str
    type: str
    description: str
    required: bool = True


class ToolErrorType:
    """Standard tool error classifications."""
    VALIDATION_ERROR = "VALIDATION_ERROR"
    TYPE_ERROR = "TYPE_ERROR"
    MISSING_ARGUMENT = "MISSING_ARGUMENT"
    UNKNOWN_ARGUMENT = "UNKNOWN_ARGUMENT"
    BUSINESS_LOGIC_ERROR = "BUSINESS_LOGIC_ERROR"
    TRANSIENT_ERROR = "TRANSIENT_ERROR"
    INTERNAL_ERROR = "INTERNAL_ERROR"


@dataclass
class ToolResult:
    """
    Structured result returned after executing a registered tool.

    Fields
    ------
    tool_name  : Name of the tool that executed (or failed)
    success    : True if execution succeeded, False if validation or execution failed
    result     : The return value of the tool when successful
    error      : Human-readable error message when success is False
    error_type : Classification of the error (from ToolErrorType)
    """
    tool_name: str
    success: bool
    result: Any = None
    error: str | None = None
    error_type: str | None = None

    def to_message_content(self) -> str:
        """
        Convert the result into a clean text string for passing back to the LLM.
        """
        if self.success:
            if isinstance(self.result, str):
                return self.result
            try:
                return str(self.result)
            except Exception:
                return json.dumps(self.result, default=str)
        else:
            type_prefix = f" [{self.error_type}]" if self.error_type else ""
            return f"Error executing tool '{self.tool_name}'{type_prefix}: {self.error}"


@dataclass
class Tool:
    """
    Provider-independent representation of an application tool.

    Fields
    ------
    name        : Unique tool name (e.g. 'add_task')
    description : Human-readable purpose of the tool
    parameters  : JSON Schema dictionary describing expected inputs
    func        : The actual Python function to execute
    """
    name: str
    description: str
    parameters: dict[str, Any]
    func: Callable

    @property
    def schema(self) -> dict[str, Any]:
        """Alias for parameters schema."""
        return self.parameters

    def to_openai_tool(self) -> dict[str, Any]:
        """
        Convert this tool to standard OpenAI/Groq/Ollama function tool schema format.
        """
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters,
            },
        }

    def execute(self, **kwargs) -> ToolResult:
        """
        Execute the tool function with the provided keyword arguments.

        SECURITY: Does NOT use eval() or exec(). Calls self.func(**kwargs) directly.
        All runtime exceptions are safely caught and converted into a failed ToolResult.
        """
        try:
            val = self.func(**kwargs)
            return ToolResult(tool_name=self.name, success=True, result=val)
        except (ValueError, TypeError, KeyError) as exc:
            return ToolResult(
                tool_name=self.name,
                success=False,
                error=f"Tool '{self.name}' raised a business logic error: {exc}",
                error_type=ToolErrorType.BUSINESS_LOGIC_ERROR,
            )
        except Exception as exc:
            return ToolResult(
                tool_name=self.name,
                success=False,
                error=f"Tool '{self.name}' raised an exception during execution: {exc}",
                error_type=ToolErrorType.INTERNAL_ERROR,
            )

