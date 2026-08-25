"""
src/api/schemas/trace.py
========================
Schemas for structured execution trace queries.
"""

from __future__ import annotations

from typing import Any, Optional
from pydantic import BaseModel, Field


class TraceEventDetail(BaseModel):
    event: str = Field(..., description="Trace event type (e.g. 'tool_call', 'tool_result', 'approval_required')")
    step: int = Field(0, description="Step iteration number (1-indexed, 0 for init)")
    timestamp: str = Field(..., description="ISO UTC timestamp of the event")
    tool: Optional[str] = Field(None, description="Tool name if event involves a tool call")
    arguments: Optional[dict[str, Any]] = Field(None, description="Tool keyword arguments")
    result: Optional[Any] = Field(None, description="Result output from tool")
    error: Optional[str] = Field(None, description="Error message if tool execution or validation failed")
    response: Optional[str] = Field(None, description="Response text produced at this step")
    status: Optional[str] = Field(None, description="Execution status")
    reason: Optional[str] = Field(None, description="Reason code")
    details: Optional[dict[str, Any]] = Field(None, description="Additional structured event details")


class TraceResponse(BaseModel):
    success: bool = Field(True, description="True if trace exists and was retrieved")
    trace_id: str = Field(..., description="Unique trace identifier")
    execution_id: str = Field(..., description="Execution identifier")
    conversation_id: Optional[str] = Field(None, description="Associated conversation identifier")
    user_input: str = Field(..., description="Original user prompt")
    status: str = Field(..., description="Execution outcome status")
    total_steps: int = Field(0, description="Total reasoning/tool steps taken")
    start_time: str = Field(..., description="Execution start timestamp")
    end_time: Optional[str] = Field(None, description="Execution completion timestamp")
    events: list[TraceEventDetail] = Field(default_factory=list, description="Ordered list of structured execution events")
