"""
src/api/schemas/agent.py
========================
Schemas for Agent chat interactions.
"""

from __future__ import annotations

from typing import Any, Optional
from pydantic import BaseModel, Field


class AgentChatRequest(BaseModel):
    message: str = Field(..., min_length=1, description="User prompt or instruction for the Study Planner Agent")
    conversation_id: Optional[str] = Field(None, description="Optional conversation session ID for multi-turn continuity")


class AgentChatResponse(BaseModel):
    success: bool = Field(True, description="True if the request completed without uncaught errors")
    response: str = Field(..., description="Final natural language response produced by the Agent")
    status: str = Field(..., description="Execution status: 'completed', 'waiting_for_approval', 'no_progress', 'error'")
    conversation_id: str = Field(..., description="Active conversation session identifier")
    trace_id: Optional[str] = Field(None, description="Unique trace identifier for this execution turn")
    pending_approval: Optional[dict[str, Any]] = Field(None, description="Pending approval details if status is waiting_for_approval")
