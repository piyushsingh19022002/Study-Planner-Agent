"""
src/approval/models.py
======================
Data models for the Human Approval Workflow (Commit 18).

Defines:
  - ApprovalStatus     : Lifecycle state of an approval request (PENDING, APPROVED, REJECTED, EXPIRED, EXECUTED, FAILED)
  - ApprovalActionType : Identifier for the category of action requiring approval
  - ApprovalRequest    : Structured container capturing the proposed action, rationale, metadata, and expiration
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any


class ApprovalStatus(Enum):
    """
    Lifecycle status of a human approval request.
    """
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    EXPIRED = "expired"
    EXECUTED = "executed"
    FAILED = "failed"


class ApprovalActionType(Enum):
    """
    Categorisation of impactful actions requiring human approval.
    """
    RESCHEDULE_SESSION = "reschedule_session"
    CANCEL_SESSION = "cancel_session"
    MOVE_CONFLICT_SESSION = "move_conflict_session"
    MODIFY_APPROVED_SCHEDULE = "modify_approved_schedule"
    ADAPTIVE_RESCHEDULE = "adaptive_reschedule"
    CUSTOM = "custom"


@dataclass
class ApprovalRequest:
    """
    Represents an action paused pending explicit human confirmation.

    Fields
    ------
    approval_id     : Unique identifier (UUID string)
    action_type     : Category of action (from ApprovalActionType or string)
    reason          : Rationale explaining why approval is required
    proposed_action : Complete structured payload needed to execute the action upon approval
    status          : Current state (default: ApprovalStatus.PENDING)
    created_at      : ISO-8601 UTC timestamp of creation
    expires_at      : Optional ISO-8601 UTC timestamp after which the approval cannot be executed
    requested_by    : Agent or actor that initiated the approval request (default: "agent")
    metadata        : Additional contextual information (e.g. conversation_id, task_id, old_time, new_time)
    """

    action_type: str
    reason: str
    proposed_action: dict[str, Any]
    approval_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    status: ApprovalStatus = ApprovalStatus.PENDING
    created_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
    expires_at: str | None = None
    requested_by: str = "agent"
    metadata: dict[str, Any] = field(default_factory=dict)

    @property
    def is_pending(self) -> bool:
        """Return True if the request is still awaiting decision and not expired."""
        if self.status != ApprovalStatus.PENDING:
            return False
        return not self.is_expired

    @property
    def is_expired(self) -> bool:
        """Return True if an expiration timestamp is set and has elapsed."""
        if not self.expires_at:
            return False
        try:
            exp_dt = datetime.fromisoformat(self.expires_at)
            now_dt = datetime.now(timezone.utc)
            # Ensure both are offset-aware UTC
            if exp_dt.tzinfo is None:
                exp_dt = exp_dt.replace(tzinfo=timezone.utc)
            return now_dt > exp_dt
        except Exception:
            return False

    def to_dict(self) -> dict[str, Any]:
        """Convert ApprovalRequest to a JSON-serializable dictionary."""
        return {
            "approval_id": self.approval_id,
            "action_type": (
                self.action_type.value
                if isinstance(self.action_type, ApprovalActionType)
                else str(self.action_type)
            ),
            "status": self.status.value,
            "reason": self.reason,
            "proposed_action": self.proposed_action,
            "created_at": self.created_at,
            "expires_at": self.expires_at,
            "requested_by": self.requested_by,
            "metadata": self.metadata,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ApprovalRequest:
        """Reconstruct an ApprovalRequest from a dictionary."""
        status_val = data.get("status", "pending")
        status_enum = ApprovalStatus.PENDING
        for s in ApprovalStatus:
            if s.value == status_val:
                status_enum = s
                break

        return cls(
            approval_id=data.get("approval_id", str(uuid.uuid4())),
            action_type=data.get("action_type", "custom"),
            status=status_enum,
            reason=data.get("reason", ""),
            proposed_action=data.get("proposed_action", {}),
            created_at=data.get("created_at", datetime.now(timezone.utc).isoformat()),
            expires_at=data.get("expires_at"),
            requested_by=data.get("requested_by", "agent"),
            metadata=data.get("metadata", {}),
        )
