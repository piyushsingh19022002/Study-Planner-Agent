"""
src/api/schemas/task.py
=======================
Schemas for Study Task creation and retrieval.
"""

from __future__ import annotations

from typing import Optional
from pydantic import BaseModel, Field


class TaskCreateRequest(BaseModel):
    name: str = Field(..., min_length=1, description="Descriptive task name (e.g. 'DSA Exam Revision')")
    due: str = Field(..., pattern=r"^\d{4}-\d{2}-\d{2}$", description="Task deadline in YYYY-MM-DD format")
    estimated_hours: float = Field(..., gt=0, description="Estimated total hours needed to complete the task")
    priority: Optional[str] = Field("medium", description="Priority level ('high', 'medium', 'low')")


class TaskDetail(BaseModel):
    id: str = Field(..., description="Unique task identifier")
    name: str = Field(..., description="Task name")
    due: str = Field(..., description="Task deadline (YYYY-MM-DD)")
    estimated_hours: float = Field(..., description="Estimated hours")
    priority: str = Field(..., description="Priority level")
    status: str = Field(..., description="Task status (pending, in_progress, completed)")


class TasksListResponse(BaseModel):
    success: bool = Field(True, description="True if task retrieval succeeded")
    tasks: list[TaskDetail] = Field(default_factory=list, description="List of study tasks stored in planner memory")
    total: int = Field(0, description="Total number of tasks")
