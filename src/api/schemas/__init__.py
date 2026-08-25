"""
src/api/schemas/__init__.py
===========================
Exports all Pydantic request/response schemas for the Study Planner Agent API.
"""

from src.api.schemas.agent import AgentChatRequest, AgentChatResponse
from src.api.schemas.approval import (
    ApprovalActionRequest,
    ApprovalActionResponse,
    ApprovalDetail,
    ApprovalsListResponse,
)
from src.api.schemas.common import ErrorDetail, ErrorResponse, HealthResponse
from src.api.schemas.memory import MemoryItem, MemoryListResponse
from src.api.schemas.schedule import ScheduleResponse, SessionDetail
from src.api.schemas.task import TaskCreateRequest, TaskDetail, TasksListResponse
from src.api.schemas.trace import TraceEventDetail, TraceResponse

__all__ = [
    "AgentChatRequest",
    "AgentChatResponse",
    "ApprovalActionRequest",
    "ApprovalActionResponse",
    "ApprovalDetail",
    "ApprovalsListResponse",
    "ErrorDetail",
    "ErrorResponse",
    "HealthResponse",
    "MemoryItem",
    "MemoryListResponse",
    "ScheduleResponse",
    "SessionDetail",
    "TaskCreateRequest",
    "TaskDetail",
    "TasksListResponse",
    "TraceEventDetail",
    "TraceResponse",
]
