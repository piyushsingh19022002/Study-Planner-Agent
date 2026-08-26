"""
src/tools/reschedule_tool.py
=============================
Agent tool for adaptive schedule rescheduling (Commit 17).

Exposes:
    adaptive_reschedule_tool(event_name, start_time, end_time, is_fixed, priority, existing_slots, preferred_time_of_day) -> dict
"""

from __future__ import annotations

from typing import Any

from src.models.task import Priority
from src.scheduler.adaptive import adaptive_reschedule
from src.scheduler.conflict import TimeSlot, parse_time


def adaptive_reschedule_tool(
    event_name: str,
    start_time: str,
    end_time: str,
    is_fixed: bool = False,
    priority: str = "MEDIUM",
    existing_slots: list[dict[str, Any]] | None = None,
    preferred_time_of_day: str | None = None,
) -> dict[str, Any]:
    """
    Adaptively inserts a new event or task into the study schedule, moving
    affected flexible tasks to valid non-overlapping slots.

    Parameters
    ----------
    event_name            : Name of the event or task (e.g. "College Class", "DSA Revision")
    start_time            : Start time string (e.g. "18:30" or "6:30 PM")
    end_time              : End time string (e.g. "19:30" or "7:30 PM")
    is_fixed              : Whether this event is rigid and cannot be moved (default False)
    priority              : Priority string ("LOW", "MEDIUM", "HIGH")
    existing_slots        : List of currently scheduled session dicts
    preferred_time_of_day : Stored user preference (e.g. "evening")

    Returns
    -------
    dict
        Structured result containing status, new_event, moved_tasks, unchanged_tasks, and resolved_schedule.
    """
    if not isinstance(event_name, str) or not event_name.strip():
        raise ValueError("event_name must be a non-empty string.")

    st = parse_time(start_time)
    et = parse_time(end_time)

    # Parse priority
    p_norm = priority.strip().lower() if isinstance(priority, str) else "medium"
    p_enum = Priority.MEDIUM
    for p in Priority:
        if p.value == p_norm or p.name.lower() == p_norm:
            p_enum = p
            break

    new_slot = TimeSlot(
        start_time=st,
        end_time=et,
        task_name=event_name.strip(),
        priority=p_enum,
        is_fixed=bool(is_fixed),
    )

    import json

    existing_time_slots: list[TimeSlot] = []

    # Handle stringified JSON array if LLM passes existing_slots as a JSON string
    if isinstance(existing_slots, str):
        try:
            parsed = json.loads(existing_slots.strip())
            if isinstance(parsed, list):
                existing_slots = parsed
        except Exception:
            existing_slots = []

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

    plan = adaptive_reschedule(
        new_event=new_slot,
        existing_schedule=existing_time_slots,
        preferred_time_of_day=preferred_time_of_day,
    )

    return plan.to_dict()
