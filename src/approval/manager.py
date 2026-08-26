"""
src/approval/manager.py
=======================
ApprovalManager — Manages human approval requests, lifecycle transitions,
duplicate prevention, and persistence.
"""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from src.approval.models import ApprovalActionType, ApprovalRequest, ApprovalStatus


class ApprovalManager:
    """
    Manages pending and historical approval requests for the Study Planner Agent.

    Features:
    ---------
    - In-memory storage with optional file-based persistence (compatible with TaskMemory/AgentMemoryStore).
    - Duplicate Prevention: Returns existing PENDING request if identical action is requested again.
    - Expiration Validation: Automatically invalidates expired requests.
    - State Transitions: PENDING -> APPROVED / REJECTED -> EXECUTED / FAILED.
    """

    def __init__(self, file_path: str | Path | None = None) -> None:
        self.file_path = Path(file_path) if file_path else None
        self._approvals: dict[str, ApprovalRequest] = {}
        if self.file_path and self.file_path.exists():
            self._load_from_file()

    def create_approval(
        self,
        action_type: str | ApprovalActionType,
        reason: str,
        proposed_action: dict[str, Any],
        metadata: dict[str, Any] | None = None,
        expires_in_seconds: int | None = None,
        requested_by: str = "agent",
    ) -> ApprovalRequest:
        """
        Create a new approval request, or return an existing PENDING request
        if an identical proposed action is already pending.
        """
        act_str = (
            action_type.value
            if isinstance(action_type, ApprovalActionType)
            else str(action_type)
        )
        meta = dict(metadata or {})

        # 1. Duplicate Prevention: check if identical pending action exists
        prop_key = json.dumps(proposed_action, sort_keys=True, default=str)
        for req in self.get_pending_approvals():
            req_prop_key = json.dumps(req.proposed_action, sort_keys=True, default=str)
            req_act_str = (
                req.action_type.value
                if isinstance(req.action_type, ApprovalActionType)
                else str(req.action_type)
            )
            if req_act_str == act_str and req_prop_key == prop_key:
                # Return the existing pending approval to prevent duplicates
                return req

        # 2. Expiration calculation
        expires_at = None
        if expires_in_seconds and expires_in_seconds > 0:
            exp_dt = datetime.now(timezone.utc) + timedelta(seconds=expires_in_seconds)
            expires_at = exp_dt.isoformat()

        # 3. Create fresh approval request
        approval = ApprovalRequest(
            action_type=act_str,
            reason=reason,
            proposed_action=proposed_action,
            expires_at=expires_at,
            requested_by=requested_by,
            metadata=meta,
        )
        self._approvals[approval.approval_id] = approval
        self._save_to_file()
        return approval

    def get_approval(self, approval_id: str) -> ApprovalRequest | None:
        """
        Retrieve an approval request by ID, automatically checking expiration.
        """
        req = self._approvals.get(approval_id)
        if req and req.status == ApprovalStatus.PENDING and req.is_expired:
            req.status = ApprovalStatus.EXPIRED
            self._save_to_file()
        return req

    def get_pending_approvals(self, conversation_id: str | None = None) -> list[ApprovalRequest]:
        """
        Return all active, non-expired pending approval requests.
        """
        pending: list[ApprovalRequest] = []
        for req in self._approvals.values():
            if req.status == ApprovalStatus.PENDING:
                if req.is_expired:
                    req.status = ApprovalStatus.EXPIRED
                else:
                    if conversation_id is None or req.metadata.get("conversation_id") == conversation_id:
                        pending.append(req)
        return pending

    def approve(self, approval_id: str) -> tuple[bool, str, ApprovalRequest | None]:
        """
        Mark an approval request as APPROVED.
        """
        req = self.get_approval(approval_id)
        if not req:
            return False, f"Approval request '{approval_id}' not found.", None

        if req.status == ApprovalStatus.EXPIRED or req.is_expired:
            req.status = ApprovalStatus.EXPIRED
            self._save_to_file()
            return False, f"Approval request '{approval_id}' has expired.", req

        if req.status == ApprovalStatus.EXECUTED:
            return False, f"Approval request '{approval_id}' has already been executed.", req

        if req.status == ApprovalStatus.APPROVED:
            return False, f"Approval request '{approval_id}' has already been approved.", req

        if req.status == ApprovalStatus.REJECTED:
            return False, f"Approval request '{approval_id}' was previously rejected.", req

        req.status = ApprovalStatus.APPROVED
        self._save_to_file()
        return True, f"Approval request '{approval_id}' approved successfully.", req

    def reject(
        self, approval_id: str, reason: str | None = None
    ) -> tuple[bool, str, ApprovalRequest | None]:
        """
        Mark an approval request as REJECTED.
        """
        req = self.get_approval(approval_id)
        if not req:
            return False, f"Approval request '{approval_id}' not found.", None

        if req.status == ApprovalStatus.EXECUTED:
            return False, f"Approval request '{approval_id}' has already been executed and cannot be rejected.", req

        if req.status == ApprovalStatus.REJECTED:
            return False, f"Approval request '{approval_id}' was already rejected.", req

        req.status = ApprovalStatus.REJECTED
        if reason:
            req.metadata["rejection_reason"] = reason
        self._save_to_file()
        return True, f"Approval request '{approval_id}' rejected.", req

    def mark_executed(self, approval_id: str) -> tuple[bool, str, ApprovalRequest | None]:
        """
        Mark an approved/pending request as EXECUTED.
        """
        req = self.get_approval(approval_id)
        if not req:
            return False, f"Approval request '{approval_id}' not found.", None

        if req.status == ApprovalStatus.REJECTED:
            return False, f"Cannot execute rejected approval request '{approval_id}'.", req

        if req.status == ApprovalStatus.EXPIRED:
            return False, f"Cannot execute expired approval request '{approval_id}'.", req

        req.status = ApprovalStatus.EXECUTED
        self._save_to_file()
        return True, f"Approval request '{approval_id}' marked as executed.", req

    def mark_failed(
        self, approval_id: str, error_message: str | None = None
    ) -> tuple[bool, str, ApprovalRequest | None]:
        """
        Mark an approval request as FAILED.
        """
        req = self.get_approval(approval_id)
        if not req:
            return False, f"Approval request '{approval_id}' not found.", None

        req.status = ApprovalStatus.FAILED
        if error_message:
            req.metadata["failure_error"] = error_message
        self._save_to_file()
        return True, f"Approval request '{approval_id}' marked as failed.", req

    def clear(self) -> None:
        """Clear all stored approvals."""
        self._approvals.clear()
        self._save_to_file()

    def count(self) -> int:
        """Return total number of approvals stored."""
        return len(self._approvals)

    def _save_to_file(self) -> None:
        if not self.file_path:
            return
        try:
            self.file_path.parent.mkdir(parents=True, exist_ok=True)
            data = [req.to_dict() for req in self._approvals.values()]
            with open(self.file_path, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, default=str)
        except Exception:
            pass

    def _load_from_file(self) -> None:
        if not self.file_path or not self.file_path.exists():
            return
        try:
            with open(self.file_path, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, list):
                    for item in data:
                        req = ApprovalRequest.from_dict(item)
                        self._approvals[req.approval_id] = req
        except Exception:
            pass
