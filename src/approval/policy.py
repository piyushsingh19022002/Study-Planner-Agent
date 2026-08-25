"""
src/approval/policy.py
======================
Deterministic Approval Policy Engine (Commit 18).

Categorises agent actions into:
  - Low-risk / normal actions  -> Execute without approval (reading state, memory, creating new non-overlapping tasks)
  - Impactful actions           -> Require explicit human confirmation before execution
                                  (moving existing sessions, canceling sessions, conflict displacements)
"""

from __future__ import annotations

from typing import Any

from src.approval.models import ApprovalActionType


def is_approval_required(
    tool_name: str,
    arguments: dict[str, Any],
    context: dict[str, Any] | None = None,
) -> tuple[bool, str, ApprovalActionType]:
    """
    Deterministically evaluates whether an intended tool action requires human confirmation.

    Parameters
    ----------
    tool_name : Name of the tool to be executed
    arguments : Keyword arguments proposed for the tool call
    context   : Optional context including existing schedule, tasks, or user intent

    Returns
    -------
    tuple[bool, str, ApprovalActionType]
        (requires_approval, reason, action_type)
    """
    context = context or {}

    # 1. Direct explicit approval requests
    if tool_name == "request_approval":
        action_type_str = str(arguments.get("action_type", "custom"))
        reason = str(arguments.get("reason", "This action requires human approval."))
        for a_type in ApprovalActionType:
            if a_type.value == action_type_str or a_type.name.lower() == action_type_str.lower():
                return True, reason, a_type
        return True, reason, ApprovalActionType.CUSTOM

    # 2. Adaptive Reschedule: requires approval if existing sessions will be modified
    if tool_name == "adaptive_reschedule":
        existing_slots = arguments.get("existing_slots")
        if existing_slots and isinstance(existing_slots, list) and len(existing_slots) > 0:
            return (
                True,
                f"Adaptive rescheduling may move or adjust existing sessions in your schedule.",
                ApprovalActionType.ADAPTIVE_RESCHEDULE,
            )

    # 3. Schedule Conflict Resolution that moves existing sessions
    if tool_name == "resolve_schedule_conflict":
        existing_slots = arguments.get("existing_slots")
        if existing_slots and isinstance(existing_slots, list) and len(existing_slots) > 0:
            return (
                True,
                "Resolving this schedule conflict involves moving existing study sessions.",
                ApprovalActionType.MOVE_CONFLICT_SESSION,
            )

    # 4. Modifying existing tasks or sessions
    if tool_name in ("move_session", "reschedule_session", "cancel_session", "delete_task"):
        task_name = arguments.get("task_name") or arguments.get("name") or "study session"
        if tool_name in ("cancel_session", "delete_task"):
            return (
                True,
                f"Canceling or deleting '{task_name}' modifies your existing study plan.",
                ApprovalActionType.CANCEL_SESSION,
            )
        return (
            True,
            f"Moving '{task_name}' modifies your existing scheduled time slot.",
            ApprovalActionType.RESCHEDULE_SESSION,
        )

    # 5. Low-risk operations do not require approval
    # - add_task (fresh tasks)
    # - schedule_tasks (normal day-by-day generation from pending tasks)
    # - get_current_schedule, list_tasks, get_memory, list_memories, save_memory
    return False, "Action does not require human approval.", ApprovalActionType.CUSTOM
