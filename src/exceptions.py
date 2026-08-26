"""
src/exceptions.py
=================
Production-grade exception hierarchy, standard error codes, and sensitive data masking.

This module provides:
- Standard machine-readable ErrorCode constants
- Unified application exception hierarchy
- Sensitive data masking utility to prevent leaking credentials/API keys in error outputs
"""

from __future__ import annotations

import re
from typing import Any


class ErrorCode:
    """Standardized machine-readable error codes across the application."""
    # Agent execution errors
    AGENT_MAX_STEPS = "AGENT_MAX_STEPS"
    AGENT_NO_PROGRESS = "AGENT_NO_PROGRESS"
    AGENT_EXECUTION_ERROR = "AGENT_EXECUTION_ERROR"
    AGENT_UNRECOVERABLE_ERROR = "AGENT_UNRECOVERABLE_ERROR"

    # Tool errors
    TOOL_NOT_FOUND = "TOOL_NOT_FOUND"
    TOOL_VALIDATION_ERROR = "TOOL_VALIDATION_ERROR"
    TOOL_TYPE_ERROR = "TOOL_TYPE_ERROR"
    TOOL_MISSING_ARGUMENT = "TOOL_MISSING_ARGUMENT"
    TOOL_UNKNOWN_ARGUMENT = "TOOL_UNKNOWN_ARGUMENT"
    TOOL_EXECUTION_ERROR = "TOOL_EXECUTION_ERROR"

    # Provider / LLM errors
    PROVIDER_UNAVAILABLE = "PROVIDER_UNAVAILABLE"
    PROVIDER_TIMEOUT = "PROVIDER_TIMEOUT"
    PROVIDER_CONFIG_ERROR = "PROVIDER_CONFIG_ERROR"
    PROVIDER_RATE_LIMIT = "PROVIDER_RATE_LIMIT"
    PROVIDER_ERROR = "PROVIDER_ERROR"

    # Memory errors
    MEMORY_NOT_FOUND = "MEMORY_NOT_FOUND"
    MEMORY_STORE_ERROR = "MEMORY_STORE_ERROR"

    # Scheduling & Conflict errors
    SCHEDULE_INFEASIBLE = "SCHEDULE_INFEASIBLE"
    SCHEDULE_CONFLICT = "SCHEDULE_CONFLICT"
    SCHEDULE_INVALID_TIME = "SCHEDULE_INVALID_TIME"

    # Approval errors
    APPROVAL_NOT_FOUND = "APPROVAL_NOT_FOUND"
    APPROVAL_CONFLICT = "APPROVAL_CONFLICT"
    APPROVAL_INVALID_STATE = "APPROVAL_INVALID_STATE"

    # API / System errors
    NOT_FOUND = "NOT_FOUND"
    VALIDATION_ERROR = "VALIDATION_ERROR"
    INTERNAL_SERVER_ERROR = "INTERNAL_SERVER_ERROR"


# ---------------------------------------------------------------------------
# Sensitive data scrubbing
# ---------------------------------------------------------------------------

_SENSITIVE_PATTERNS = [
    # API keys / tokens (e.g. gsk_..., sk-..., Bearer ...)
    (re.compile(r"(gsk_[A-Za-z0-9_-]{10,})", re.IGNORECASE), "[REDACTED_API_KEY]"),
    (re.compile(r"(sk-[A-Za-z0-9_-]{10,})", re.IGNORECASE), "[REDACTED_API_KEY]"),
    (re.compile(r"(Bearer\s+)[A-Za-z0-9._~+/-]{10,}", re.IGNORECASE), r"\1[REDACTED_TOKEN]"),
    (re.compile(r"(['\"]?password['\"]?\s*[:=]\s*['\"])[^'\"]+(['\"])", re.IGNORECASE), r"\1[REDACTED_PASSWORD]\2"),
    (re.compile(r"(['\"]?api_key['\"]?\s*[:=]\s*['\"])[^'\"]+(['\"])", re.IGNORECASE), r"\1[REDACTED_API_KEY]\2"),
    (re.compile(r"(['\"]?secret['\"]?\s*[:=]\s*['\"])[^'\"]+(['\"])", re.IGNORECASE), r"\1[REDACTED_SECRET]\2"),
]


def mask_sensitive_data(text: Any) -> str:
    """
    Scrub API keys, authorization tokens, passwords, and sensitive credentials from text.

    Parameters
    ----------
    text : Input string or arbitrary object.

    Returns
    -------
    str : Sanitized string with sensitive patterns redacted.
    """
    if text is None:
        return ""

    s = str(text)
    for pattern, replacement in _SENSITIVE_PATTERNS:
        s = pattern.sub(replacement, s)
    return s


# ---------------------------------------------------------------------------
# Application Exception Hierarchy
# ---------------------------------------------------------------------------

class StudyPlannerError(Exception):
    """Base exception for all domain errors in Study Planner Agent."""

    def __init__(
        self,
        message: str,
        code: str = ErrorCode.INTERNAL_SERVER_ERROR,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(mask_sensitive_data(message))
        self.message = mask_sensitive_data(message)
        self.code = code
        self.details = details or {}

    def to_dict(self) -> dict[str, Any]:
        return {
            "code": self.code,
            "message": self.message,
            "details": self.details,
        }


class AgentExecutionError(StudyPlannerError):
    """Raised when the agent encounters an unrecoverable execution failure."""

    def __init__(self, message: str, details: dict[str, Any] | None = None) -> None:
        super().__init__(message, code=ErrorCode.AGENT_EXECUTION_ERROR, details=details)


class AgentMaxStepsError(AgentExecutionError):
    """Raised when agent execution halts due to reaching max_steps limit."""

    def __init__(self, max_steps: int, details: dict[str, Any] | None = None) -> None:
        msg = f"I couldn't complete the plan within the allowed execution steps ({max_steps}). Please try simplifying your request."
        super().__init__(msg, details={"max_steps": max_steps, **(details or {})})
        self.code = ErrorCode.AGENT_MAX_STEPS


class AgentNoProgressError(AgentExecutionError):
    """Raised when agent detects an infinite or repetitive loop with zero forward progress."""

    def __init__(self, details: dict[str, Any] | None = None) -> None:
        msg = "Execution stopped because no further progress could be made from the current state."
        super().__init__(msg, details=details)
        self.code = ErrorCode.AGENT_NO_PROGRESS


class ToolValidationError(StudyPlannerError):
    """Raised when tool arguments fail schema validation."""

    def __init__(self, message: str, tool_name: str, details: dict[str, Any] | None = None) -> None:
        super().__init__(message, code=ErrorCode.TOOL_VALIDATION_ERROR, details={"tool": tool_name, **(details or {})})


class ToolExecutionError(StudyPlannerError):
    """Raised when tool runtime execution throws an unhandled error."""

    def __init__(self, message: str, tool_name: str, details: dict[str, Any] | None = None) -> None:
        super().__init__(message, code=ErrorCode.TOOL_EXECUTION_ERROR, details={"tool": tool_name, **(details or {})})


class SchedulingInfeasibleError(StudyPlannerError):
    """Raised when tasks cannot fit into the available study window before deadlines."""

    def __init__(self, message: str, details: dict[str, Any] | None = None) -> None:
        super().__init__(message, code=ErrorCode.SCHEDULE_INFEASIBLE, details=details)


class ApprovalConflictError(StudyPlannerError):
    """Raised when an approval request cannot transition (e.g. already approved/rejected)."""

    def __init__(self, message: str, approval_id: str, details: dict[str, Any] | None = None) -> None:
        super().__init__(message, code=ErrorCode.APPROVAL_CONFLICT, details={"approval_id": approval_id, **(details or {})})
