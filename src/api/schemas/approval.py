"""
src/api/schemas/approval.py
===========================
Schemas for Human Approval Workflow API endpoints.
"""

from __future__ import annotations

from typing import Any, Optional
from pydantic import BaseModel, Field


class ApprovalDetail(BaseModel):
    approval_id: str = Field(..., description="Unique UUID identifier for this approval request")
    action_type: str = Field(..., description="Action category (e.g. 'reschedule_session', 'cancel_session')")
    status: str = Field(..., description="Status ('pending', 'approved', 'rejected', 'expired', 'executed', 'failed')")
    reason: str = Field(..., description="Explanation why approval is required")
    proposed_action: dict[str, Any] = Field(default_factory=dict, description="Stored action payload to execute upon approval")
    created_at: str = Field(..., description="Creation ISO UTC timestamp")
    expires_at: Optional[str] = Field(None, description="Optional expiration timestamp")
    requested_by: str = Field("agent", description="Actor requesting approval")
    metadata: dict[str, Any] = Field(default_factory=dict, description="Contextual metadata (e.g. conversation_id)")


class ApprovalsListResponse(BaseModel):
    success: bool = Field(True, description="True if retrieval succeeded")
    approvals: list[ApprovalDetail] = Field(default_factory=list, description="List of pending approval requests")
    total: int = Field(0, description="Count of pending approvals")


class ApprovalActionRequest(BaseModel):
    reason: Optional[str] = Field(None, description="Optional explanation for approving or rejecting")


class ApprovalActionResponse(BaseModel):
    success: bool = Field(True, description="True if action completed successfully")
    message: str = Field(..., description="Human-readable result summary")
    approval: Optional[ApprovalDetail] = Field(None, description="Updated approval record")
