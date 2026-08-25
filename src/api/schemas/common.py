"""
src/api/schemas/common.py
=========================
Common response schemas, error models, and health probe schemas.
"""

from __future__ import annotations

from typing import Any, Optional
from pydantic import BaseModel, Field


class ErrorDetail(BaseModel):
    code: str = Field(..., description="Machine-readable error code (e.g. INVALID_REQUEST, NOT_FOUND)")
    message: str = Field(..., description="Human-readable error explanation")
    details: Optional[dict[str, Any]] = Field(None, description="Optional diagnostic details")


class ErrorResponse(BaseModel):
    success: bool = Field(False, description="Always false for error responses")
    error: ErrorDetail = Field(..., description="Error descriptor object")


class HealthResponse(BaseModel):
    status: str = Field("ok", description="Health status of the API service")
    service: str = Field("study-planner-agent", description="Service identifier name")
