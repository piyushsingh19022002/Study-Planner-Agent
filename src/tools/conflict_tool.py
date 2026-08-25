"""
src/tools/conflict_tool.py
===========================
Agent tool for detecting and resolving schedule conflicts (Commit 16).

Exposes:
    resolve_conflict_tool(task_name, start_time, end_time, priority, existing_slots, preferred_time_of_day) -> dict
"""

from __future__ import annotations

from typing import Any

from src.models.task import Priority
from src.scheduler.conflict import (
    TimeSlot,
    format_time_slot,
    parse_time,
    resolve_schedule_conflict,
)


def resolve_conflict_tool(
    task_name: str,
    start_time: str,
    end_time: str,
    priority: str = "MEDIUM",
    existing_slots: list[dict[str, Any]] | None = None,
    preferred_time_of_day: str | None = None,
) -> dict[str, Any]:
    """
    Detects whether a proposed study task conflicts with existing scheduled slots
    and generates an intelligent, deterministic resolution.

    Parameters
    ----------
    task_name             : Name of the proposed task (e.g. "DBMS Revision")
    start_time            : Proposed start time (e.g. "18:30" or "6:30 PM")
    end_time              : Proposed end time (e.g. "19:30" or "7:30 PM")
    priority              : Priority string ("LOW", "MEDIUM", "HIGH")
    existing_slots        : List of dicts describing already scheduled sessions
    preferred_time_of_day : Stored user preference (e.g. "evening")

    Returns
    -------
    dict
        Structured result containing status, conflicts, applied_resolution, and resolved_schedule.
    """
    if not isinstance(task_name, str) or not task_name.strip():
        raise ValueError("task_name must be a non-empty string.")

    st = parse_time(start_time)
    et = parse_time(end_time)

    # Parse priority
    p_norm = priority.strip().lower() if isinstance(priority, str) else "medium"
    p_enum = Priority.MEDIUM
    for p in Priority:
        if p.value == p_norm or p.name.lower() == p_norm:
            p_enum = p
            break

    proposed_slot = TimeSlot(
        start_time=st,
        end_time=et,
        task_name=task_name.strip(),
        priority=p_enum,
    )

    existing_time_slots: list[TimeSlot] = []
    if existing_slots and isinstance(existing_slots, list):
        for s in existing_slots:
            if isinstance(s, dict) and "start_time" in s and "end_time" in s:
                s_name = str(s.get("task_name", "Existing Task"))
                s_st = parse_time(s["start_time"])
                s_et = parse_time(s["end_time"])
                s_p = Priority.MEDIUM
                raw_sp = str(s.get("priority", "MEDIUM")).lower()
                for p in Priority:
                    if p.value == raw_sp or p.name.lower() == raw_sp:
                        s_p = p
                        break
                existing_time_slots.append(
                    TimeSlot(
                        start_time=s_st,
                        end_time=s_et,
                        task_name=s_name,
                        priority=s_p,
                        is_fixed=bool(s.get("is_fixed", False)),
                    )
                )

    result = resolve_schedule_conflict(
        proposed_slot=proposed_slot,
        existing_schedule=existing_time_slots,
        preferred_time_of_day=preferred_time_of_day,
        auto_apply=True,
    )

    return result.to_dict()
