"""
src/api/schemas/schedule.py
===========================
Schemas for Study Schedule queries.
"""

from __future__ import annotations

from typing import Optional
from pydantic import BaseModel, Field


class SessionDetail(BaseModel):
    task_id: str = Field(..., description="ID of the study task")
    task_name: str = Field(..., description="Name of the study task")
    date: str = Field(..., description="Scheduled date in YYYY-MM-DD format")
    hours: float = Field(..., description="Allocated study duration in hours")
    priority: str = Field(..., description="Task priority (high, medium, low)")


class ScheduleResponse(BaseModel):
    success: bool = Field(True, description="True if the schedule query succeeded")
    date: Optional[str] = Field(None, description="Start date of the schedule in YYYY-MM-DD format")
    feasible: bool = Field(True, description="True if all tasks fit within deadlines and study constraints")
    sessions: list[SessionDetail] = Field(default_factory=list, description="List of scheduled study sessions")
    warnings: list[str] = Field(default_factory=list, description="Any scheduling or deadline warnings")
