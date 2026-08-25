"""
src/api/routes/approval.py
==========================
Human Approval Workflow routes for reviewing, approving, and rejecting impactful actions.
"""

from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from src.api.dependencies import get_agent_service
from src.api.schemas.approval import (
    ApprovalActionRequest,
    ApprovalActionResponse,
    ApprovalDetail,
    ApprovalsListResponse,
)
from src.services.agent_service import AgentService

router = APIRouter(prefix="/approvals", tags=["Approvals"])


@router.get(
    "",
    response_model=ApprovalsListResponse,
    summary="List pending approvals",
    description="Retrieve all active approval requests awaiting human confirmation, optionally filtered by conversation_id.",
)
def list_pending_approvals(
    conversation_id: Optional[str] = Query(None, description="Optional conversation session ID filter"),
    service: AgentService = Depends(get_agent_service),
) -> ApprovalsListResponse:
    approvals = service.list_approvals(conversation_id=conversation_id)
    return ApprovalsListResponse(
        success=True,
        approvals=[ApprovalDetail(**a) for a in approvals],
        total=len(approvals),
    )


@router.post(
    "/{approval_id}/approve",
    response_model=ApprovalActionResponse,
    summary="Approve a pending action",
    description="Approve and execute the stored proposed action for the given approval ID.",
)
def approve_action(
    approval_id: str,
    service: AgentService = Depends(get_agent_service),
) -> ApprovalActionResponse:
    ok, msg, req_data = service.approve_action(approval_id=approval_id)
    if not ok:
        if "not found" in msg.lower():
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=msg)
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=msg)

    return ApprovalActionResponse(
        success=True,
        message=msg,
        approval=ApprovalDetail(**req_data) if req_data else None,
    )


@router.post(
    "/{approval_id}/reject",
    response_model=ApprovalActionResponse,
    summary="Reject a pending action",
    description="Reject the proposed change for the given approval ID, preserving the original schedule.",
)
def reject_action(
    approval_id: str,
    req: Optional[ApprovalActionRequest] = None,
    service: AgentService = Depends(get_agent_service),
) -> ApprovalActionResponse:
    reason = req.reason if req else None
    ok, msg, req_data = service.reject_action(approval_id=approval_id, reason=reason)
    if not ok:
        if "not found" in msg.lower():
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=msg)
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=msg)

    return ApprovalActionResponse(
        success=True,
        message=msg,
        approval=ApprovalDetail(**req_data) if req_data else None,
    )
