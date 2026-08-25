"""
src/tools/approval_tools.py
===========================
Approval tools exposing human confirmation capabilities to the LLM and Agent loop.

Exposes:
  - create_approval_tools(approval_manager) -> list[Tool]
"""

from __future__ import annotations

from typing import Any

from src.approval.manager import ApprovalManager
from src.approval.models import ApprovalActionType
from src.tools.base import Tool


def create_approval_tools(approval_manager: ApprovalManager) -> list[Tool]:
    """
    Factory creating Tool instances bound to the provided ApprovalManager.
    """

    def _request_approval(
        action_type: str,
        reason: str,
        proposed_action: dict[str, Any],
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        req = approval_manager.create_approval(
            action_type=action_type,
            reason=reason,
            proposed_action=proposed_action,
            metadata=metadata,
        )
        return req.to_dict()

    def _approve_action(approval_id: str) -> dict[str, Any]:
        success, msg, req = approval_manager.approve(approval_id)
        return {
            "success": success,
            "message": msg,
            "approval": req.to_dict() if req else None,
        }

    def _reject_action(approval_id: str, reason: str | None = None) -> dict[str, Any]:
        success, msg, req = approval_manager.reject(approval_id, reason=reason)
        return {
            "success": success,
            "message": msg,
            "approval": req.to_dict() if req else None,
        }

    def _get_pending_approvals(conversation_id: str | None = None) -> list[dict[str, Any]]:
        pending = approval_manager.get_pending_approvals(conversation_id=conversation_id)
        return [p.to_dict() for p in pending]

    return [
        Tool(
            name="request_approval",
            description=(
                "Create a pending human approval request for an impactful schedule change. "
                "Required arguments: action_type (str), reason (str), proposed_action (object). "
                "Optional argument: metadata (object)."
            ),
            parameters={
                "type": "object",
                "properties": {
                    "action_type": {
                        "type": "string",
                        "description": "Type of action e.g. 'reschedule_session', 'cancel_session', 'adaptive_reschedule'",
                    },
                    "reason": {
                        "type": "string",
                        "description": "Explanation why this change is proposed and requires confirmation",
                    },
                    "proposed_action": {
                        "type": "object",
                        "description": "Dictionary containing the exact proposed parameters and schedule modification",
                    },
                    "metadata": {
                        "type": "object",
                        "description": "Optional extra context metadata",
                    },
                },
                "required": ["action_type", "reason", "proposed_action"],
            },
            func=_request_approval,
        ),
        Tool(
            name="approve_action",
            description=(
                "Explicitly approve a pending human approval request by its approval_id. "
                "Required argument: approval_id (str)."
            ),
            parameters={
                "type": "object",
                "properties": {
                    "approval_id": {
                        "type": "string",
                        "description": "The unique UUID of the pending approval request",
                    },
                },
                "required": ["approval_id"],
            },
            func=_approve_action,
        ),
        Tool(
            name="reject_action",
            description=(
                "Explicitly reject a pending human approval request by its approval_id. "
                "Required argument: approval_id (str). Optional argument: reason (str)."
            ),
            parameters={
                "type": "object",
                "properties": {
                    "approval_id": {
                        "type": "string",
                        "description": "The unique UUID of the pending approval request to reject",
                    },
                    "reason": {
                        "type": "string",
                        "description": "Optional explanation for rejecting the proposed change",
                    },
                },
                "required": ["approval_id"],
            },
            func=_reject_action,
        ),
        Tool(
            name="get_pending_approvals",
            description=(
                "List all active approval requests currently awaiting human confirmation. "
                "Optional argument: conversation_id (str)."
            ),
            parameters={
                "type": "object",
                "properties": {
                    "conversation_id": {
                        "type": "string",
                        "description": "Optional conversation identifier filter",
                    },
                },
                "required": [],
            },
            func=_get_pending_approvals,
        ),
    ]
