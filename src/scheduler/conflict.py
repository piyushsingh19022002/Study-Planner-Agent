"""
src/scheduler/conflict.py
==========================
Deterministic Schedule Conflict Detection and Intelligent Resolution Engine (Commit 16).

What this module does
---------------------
- Defines TimeSlot, ConflictDetail, ConflictResult, ResolutionOption, and ResolutionResult.
- Mathematically detects overlaps between proposed and existing schedule sessions.
- Generates and deterministically validates non-overlapping resolution options.
- Protects schedule atomicity: original schedule is preserved untouched if resolution fails.
- Respects task priorities and user preferences (e.g. preferred study time).
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import date, time
from typing import Any

from src.models.task import Priority


# ---------------------------------------------------------------------------
# Time parsing and calculation helpers
# ---------------------------------------------------------------------------

def parse_time(val: str | time) -> time:
    """
    Parse a string or time object into datetime.time.
    Supports "HH:MM", "H:MM", "HH:MM:SS", and 12-hour formats like "6:00 PM".
    """
    if isinstance(val, time):
        return val

    if not isinstance(val, str) or not val.strip():
        raise ValueError(f"Invalid time format: {val!r}")

    s = val.strip().upper()

    # 12-hour AM/PM format (e.g. "6:00 PM", "06:30 PM", "6 PM")
    if "AM" in s or "PM" in s:
        is_pm = "PM" in s
        clean = s.replace("AM", "").replace("PM", "").strip()
        parts = clean.split(":")
        hour = int(parts[0])
        minute = int(parts[1]) if len(parts) > 1 else 0
        if is_pm and hour != 12:
            hour += 12
        elif not is_pm and hour == 12:
            hour = 0
        return time(hour=hour, minute=minute)

    # 24-hour format (e.g. "18:00", "06:30")
    parts = s.split(":")
    hour = int(parts[0])
    minute = int(parts[1]) if len(parts) > 1 else 0
    return time(hour=hour, minute=minute)


def time_to_minutes(t: time) -> int:
    """Convert datetime.time to minutes from midnight."""
    return t.hour * 60 + t.minute


def minutes_to_time(m: int) -> time:
    """Convert minutes from midnight to datetime.time."""
    m = max(0, min(m, 23 * 60 + 59))
    return time(hour=m // 60, minute=m % 60)


def format_time_slot(start: time, end: time) -> str:
    """Format time range as readable 12-hour string (e.g. '6:00 PM – 7:00 PM')."""
    def _fmt(t: time) -> str:
        h = t.hour % 12 or 12
        ampm = "PM" if t.hour >= 12 else "AM"
        return f"{h}:{t.minute:02d} {ampm}"
    return f"{_fmt(start)} – {_fmt(end)}"


# ---------------------------------------------------------------------------
# Data Models
# ---------------------------------------------------------------------------

@dataclass
class TimeSlot:
    """
    Represents a discrete scheduled study block with specific start and end times.

    Fields
    ------
    start_time : Start time of the session
    end_time   : End time of the session
    date       : Calendar date of the session (optional, defaults to None)
    task_id    : Identifier of the task
    task_name  : Human-readable name of the task
    priority   : Priority level (LOW, MEDIUM, HIGH)
    is_fixed   : If True, this event cannot be automatically moved
    """
    start_time: time
    end_time: time
    date: date | None = None
    task_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    task_name: str = "Study Session"
    priority: Priority = Priority.MEDIUM
    is_fixed: bool = False

    def __post_init__(self) -> None:
        if isinstance(self.start_time, str):
            self.start_time = parse_time(self.start_time)
        if isinstance(self.end_time, str):
            self.end_time = parse_time(self.end_time)

        if time_to_minutes(self.end_time) <= time_to_minutes(self.start_time):
            raise ValueError(
                f"end_time ({self.end_time}) must be after start_time ({self.start_time})."
            )

    @property
    def duration_minutes(self) -> int:
        return time_to_minutes(self.end_time) - time_to_minutes(self.start_time)

    @property
    def duration_hours(self) -> float:
        return self.duration_minutes / 60.0

    def to_dict(self) -> dict[str, Any]:
        return {
            "task_id": self.task_id,
            "task_name": self.task_name,
            "date": self.date.isoformat() if self.date else None,
            "start_time": self.start_time.strftime("%H:%M"),
            "end_time": self.end_time.strftime("%H:%M"),
            "formatted_time": format_time_slot(self.start_time, self.end_time),
            "priority": self.priority.value,
            "is_fixed": self.is_fixed,
        }

    def __str__(self) -> str:
        d_str = f"{self.date} " if self.date else ""
        return f"{d_str}{format_time_slot(self.start_time, self.end_time)} | {self.task_name} ({self.priority.value.upper()})"


@dataclass
class ConflictDetail:
    """
    Structured representation of a single overlap between two tasks.
    """
    conflicting_task_id: str
    conflicting_task_name: str
    existing_start: str
    existing_end: str
    proposed_start: str
    proposed_end: str
    overlap_minutes: float
    existing_priority: Priority = Priority.MEDIUM
    proposed_priority: Priority = Priority.MEDIUM

    def to_dict(self) -> dict[str, Any]:
        return {
            "conflicting_task_id": self.conflicting_task_id,
            "conflicting_task_name": self.conflicting_task_name,
            "existing_start": self.existing_start,
            "existing_end": self.existing_end,
            "proposed_start": self.proposed_start,
            "proposed_end": self.proposed_end,
            "overlap_minutes": self.overlap_minutes,
            "existing_priority": self.existing_priority.value,
            "proposed_priority": self.proposed_priority.value,
        }


@dataclass
class ConflictResult:
    """
    Complete result of schedule conflict detection.
    """
    has_conflict: bool
    conflict_count: int
    conflicts: list[ConflictDetail] = field(default_factory=list)
    proposed_task_name: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "has_conflict": self.has_conflict,
            "conflict_count": self.conflict_count,
            "proposed_task_name": self.proposed_task_name,
            "conflicts": [c.to_dict() for c in self.conflicts],
        }


@dataclass
class ResolutionOption:
    """
    A single valid, verified candidate resolution option.
    """
    option_id: str
    strategy: str  # "shift_proposed", "shift_existing", "needs_user_decision", "reject"
    description: str
    adjusted_slots: list[TimeSlot] = field(default_factory=list)
    needs_user_decision: bool = False
    score: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return {
            "option_id": self.option_id,
            "strategy": self.strategy,
            "description": self.description,
            "needs_user_decision": self.needs_user_decision,
            "score": self.score,
            "adjusted_slots": [s.to_dict() for s in self.adjusted_slots],
        }


@dataclass
class ResolutionResult:
    """
    Final output of the conflict resolution engine.
    """
    success: bool
    status: str  # "no_conflict", "resolved", "needs_user_decision", "rejected"
    conflicts: list[ConflictDetail] = field(default_factory=list)
    applied_resolution: ResolutionOption | None = None
    available_options: list[ResolutionOption] = field(default_factory=list)
    original_schedule: list[TimeSlot] = field(default_factory=list)
    resolved_schedule: list[TimeSlot] = field(default_factory=list)
    message: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "success": self.success,
            "status": self.status,
            "message": self.message,
            "conflict_count": len(self.conflicts),
            "conflicts": [c.to_dict() for c in self.conflicts],
            "applied_resolution": self.applied_resolution.to_dict() if self.applied_resolution else None,
            "available_options": [o.to_dict() for o in self.available_options],
            "resolved_schedule": [s.to_dict() for s in self.resolved_schedule],
        }


# ---------------------------------------------------------------------------
# Deterministic Conflict Detection
# ---------------------------------------------------------------------------

def calculate_overlap_minutes(start_a: time, end_a: time, start_b: time, end_b: time) -> float:
    """
    Calculate the overlap in minutes between two time intervals.
    Back-to-back sessions (end_a == start_b) produce 0.0 overlap (NO conflict).
    """
    a_start = time_to_minutes(start_a)
    a_end = time_to_minutes(end_a)
    b_start = time_to_minutes(start_b)
    b_end = time_to_minutes(end_b)

    overlap_start = max(a_start, b_start)
    overlap_end = min(a_end, b_end)

    if overlap_end > overlap_start:
        return float(overlap_end - overlap_start)
    return 0.0


def detect_conflicts(proposed_slot: TimeSlot, existing_schedule: list[TimeSlot]) -> ConflictResult:
    """
    Detect all overlapping conflicts between proposed_slot and an existing schedule.

    Parameters
    ----------
    proposed_slot     : The new study session being placed
    existing_schedule : Currently scheduled sessions

    Returns
    -------
    ConflictResult : Structured summary of all detected conflicts
    """
    conflicts: list[ConflictDetail] = []

    for existing in existing_schedule:
        # Same date comparison if dates are specified
        if proposed_slot.date and existing.date and proposed_slot.date != existing.date:
            continue

        overlap = calculate_overlap_minutes(
            proposed_slot.start_time,
            proposed_slot.end_time,
            existing.start_time,
            existing.end_time,
        )

        if overlap > 0.0:
            conflicts.append(
                ConflictDetail(
                    conflicting_task_id=existing.task_id,
                    conflicting_task_name=existing.task_name,
                    existing_start=format_time_slot(existing.start_time, existing.end_time).split(" – ")[0],
                    existing_end=format_time_slot(existing.start_time, existing.end_time).split(" – ")[1],
                    proposed_start=format_time_slot(proposed_slot.start_time, proposed_slot.end_time).split(" – ")[0],
                    proposed_end=format_time_slot(proposed_slot.start_time, proposed_slot.end_time).split(" – ")[1],
                    overlap_minutes=overlap,
                    existing_priority=existing.priority,
                    proposed_priority=proposed_slot.priority,
                )
            )

    return ConflictResult(
        has_conflict=len(conflicts) > 0,
        conflict_count=len(conflicts),
        conflicts=conflicts,
        proposed_task_name=proposed_slot.task_name,
    )


# ---------------------------------------------------------------------------
# Resolution Options Generator
# ---------------------------------------------------------------------------

def generate_resolution_options(
    proposed_slot: TimeSlot,
    existing_schedule: list[TimeSlot],
    preferred_time_of_day: str | None = None,
) -> list[ResolutionOption]:
    """
    Deterministically generate valid non-overlapping resolution options.

    Strategies evaluated:
    1. Shift proposed task immediately after the latest conflicting task.
    2. Shift proposed task earlier before the earliest conflicting task (if space exists).
    3. Shift existing lower-priority task (if proposed task has higher priority).
    4. Flag ambiguous / multi-option cases for user decision.
    """
    options: list[ResolutionOption] = []
    conflict_res = detect_conflicts(proposed_slot, existing_schedule)

    if not conflict_res.has_conflict:
        return options

    duration_min = proposed_slot.duration_minutes

    # Strategy 1: Shift proposed task AFTER conflicting tasks
    latest_end_min = max(
        time_to_minutes(ex.end_time) for ex in existing_schedule
        if calculate_overlap_minutes(proposed_slot.start_time, proposed_slot.end_time, ex.start_time, ex.end_time) > 0
    )

    candidate_after_start = minutes_to_time(latest_end_min)
    if latest_end_min + duration_min <= 23 * 60 + 59:
        candidate_after_end = minutes_to_time(latest_end_min + duration_min)
        candidate_slot = TimeSlot(
            start_time=candidate_after_start,
            end_time=candidate_after_end,
            date=proposed_slot.date,
            task_id=proposed_slot.task_id,
            task_name=proposed_slot.task_name,
            priority=proposed_slot.priority,
        )

        # Validate that candidate slot doesn't create NEW conflicts
        if not detect_conflicts(candidate_slot, existing_schedule).has_conflict:
            # Score preference
            score = 10.0
            if preferred_time_of_day and "evening" in preferred_time_of_day.lower() and candidate_slot.start_time.hour >= 17:
                score += 5.0
            options.append(
                ResolutionOption(
                    option_id=f"opt_shift_after_{candidate_slot.start_time.strftime('%H%M')}",
                    strategy="shift_proposed",
                    description=f"Move '{proposed_slot.task_name}' to {format_time_slot(candidate_slot.start_time, candidate_slot.end_time)}",
                    adjusted_slots=[candidate_slot],
                    score=score,
                )
            )

    # Strategy 2: Shift proposed task BEFORE conflicting tasks (if gap permits)
    earliest_start_min = min(
        time_to_minutes(ex.start_time) for ex in existing_schedule
        if calculate_overlap_minutes(proposed_slot.start_time, proposed_slot.end_time, ex.start_time, ex.end_time) > 0
    )

    if earliest_start_min - duration_min >= 0:
        candidate_before_start = minutes_to_time(earliest_start_min - duration_min)
        candidate_before_end = minutes_to_time(earliest_start_min)
        candidate_before_slot = TimeSlot(
            start_time=candidate_before_start,
            end_time=candidate_before_end,
            date=proposed_slot.date,
            task_id=proposed_slot.task_id,
            task_name=proposed_slot.task_name,
            priority=proposed_slot.priority,
        )

        if not detect_conflicts(candidate_before_slot, existing_schedule).has_conflict:
            score = 8.0
            if preferred_time_of_day and "morning" in preferred_time_of_day.lower() and candidate_before_slot.start_time.hour < 12:
                score += 5.0
            options.append(
                ResolutionOption(
                    option_id=f"opt_shift_before_{candidate_before_slot.start_time.strftime('%H%M')}",
                    strategy="shift_proposed",
                    description=f"Move '{proposed_slot.task_name}' earlier to {format_time_slot(candidate_before_slot.start_time, candidate_before_slot.end_time)}",
                    adjusted_slots=[candidate_before_slot],
                    score=score,
                )
            )

    # Strategy 3: Priority-based resolution
    _PRIORITY_WEIGHTS = {Priority.HIGH: 3, Priority.MEDIUM: 2, Priority.LOW: 1}
    conflicting_tasks = [
        ex for ex in existing_schedule
        if calculate_overlap_minutes(proposed_slot.start_time, proposed_slot.end_time, ex.start_time, ex.end_time) > 0
    ]

    can_displace_all = all(
        _PRIORITY_WEIGHTS[proposed_slot.priority] > _PRIORITY_WEIGHTS[ex.priority] and not ex.is_fixed
        for ex in conflicting_tasks
    )

    if can_displace_all and conflicting_tasks:
        # Move lower priority tasks after proposed
        proposed_end_min = time_to_minutes(proposed_slot.end_time)
        displaced_slots: list[TimeSlot] = []
        curr_min = proposed_end_min

        feasible_displacement = True
        for ex in conflicting_tasks:
            ex_dur = ex.duration_minutes
            if curr_min + ex_dur > 23 * 60 + 59:
                feasible_displacement = False
                break
            displaced_slots.append(
                TimeSlot(
                    start_time=minutes_to_time(curr_min),
                    end_time=minutes_to_time(curr_min + ex_dur),
                    date=ex.date,
                    task_id=ex.task_id,
                    task_name=ex.task_name,
                    priority=ex.priority,
                )
            )
            curr_min += ex_dur

        if feasible_displacement:
            # Build temp schedule without conflicting tasks, with proposed + displaced
            other_existing = [ex for ex in existing_schedule if ex not in conflicting_tasks]
            test_schedule = other_existing + [proposed_slot] + displaced_slots
            # Validate whole schedule
            valid = True
            for i, slot_a in enumerate(test_schedule):
                for slot_b in test_schedule[i+1:]:
                    if calculate_overlap_minutes(slot_a.start_time, slot_a.end_time, slot_b.start_time, slot_b.end_time) > 0:
                        valid = False
                        break
            if valid:
                options.append(
                    ResolutionOption(
                        option_id="opt_priority_displacement",
                        strategy="shift_existing",
                        description=f"Keep high-priority '{proposed_slot.task_name}' at {format_time_slot(proposed_slot.start_time, proposed_slot.end_time)} and shift lower-priority tasks",
                        adjusted_slots=[proposed_slot] + displaced_slots,
                        score=12.0,
                    )
                )

    # Sort options by score descending
    options.sort(key=lambda o: o.score, reverse=True)

    # If multiple equally viable options or complex conflict, offer user decision option
    if len(options) > 1:
        options.append(
            ResolutionOption(
                option_id="opt_ask_user",
                strategy="needs_user_decision",
                description="Multiple valid alternatives found. User decision requested.",
                needs_user_decision=True,
                score=0.0,
            )
        )

    return options


# ---------------------------------------------------------------------------
# Full Conflict Resolution Engine (Atomic & Safe)
# ---------------------------------------------------------------------------

def resolve_schedule_conflict(
    proposed_slot: TimeSlot,
    existing_schedule: list[TimeSlot],
    preferred_time_of_day: str | None = None,
    auto_apply: bool = True,
) -> ResolutionResult:
    """
    Detects conflicts and determines an intelligent resolution.

    Guarantees:
    - Atomicity: If no resolution succeeds, original_schedule is preserved unchanged.
    - Zero Hallucination: Every resolution is validated with deterministic conflict checking.
    - Safety: Reject invalid proposals cleanly.

    Parameters
    ----------
    proposed_slot         : New study session to place
    existing_schedule     : Existing list of scheduled TimeSlots
    preferred_time_of_day : Stored user preference (e.g. "evening", "morning")
    auto_apply            : If True, applies the top-ranked valid resolution automatically

    Returns
    -------
    ResolutionResult
    """
    conflict_res = detect_conflicts(proposed_slot, existing_schedule)

    # Case 1: No conflict at all
    if not conflict_res.has_conflict:
        new_sched = list(existing_schedule) + [proposed_slot]
        new_sched.sort(key=lambda s: time_to_minutes(s.start_time))
        return ResolutionResult(
            success=True,
            status="no_conflict",
            original_schedule=list(existing_schedule),
            resolved_schedule=new_sched,
            message=f"No conflict detected. '{proposed_slot.task_name}' placed at {format_time_slot(proposed_slot.start_time, proposed_slot.end_time)}.",
        )

    # Case 2: Conflict detected -> Generate valid options
    options = generate_resolution_options(
        proposed_slot=proposed_slot,
        existing_schedule=existing_schedule,
        preferred_time_of_day=preferred_time_of_day,
    )

    if not options:
        # Rejection: No valid slot found
        return ResolutionResult(
            success=False,
            status="rejected",
            conflicts=conflict_res.conflicts,
            original_schedule=list(existing_schedule),
            resolved_schedule=list(existing_schedule),
            message=f"Conflict detected for '{proposed_slot.task_name}', and no valid non-overlapping time slot could be found.",
        )

    top_option = options[0]

    # If top option requires user decision
    if top_option.needs_user_decision or not auto_apply:
        return ResolutionResult(
            success=False,
            status="needs_user_decision",
            conflicts=conflict_res.conflicts,
            available_options=options,
            original_schedule=list(existing_schedule),
            resolved_schedule=list(existing_schedule),
            message=f"Conflict detected for '{proposed_slot.task_name}'. Multiple resolution options available.",
        )

    # Apply top option atomically & perform final deterministic validation
    if top_option.strategy == "shift_proposed":
        new_slot = top_option.adjusted_slots[0]
        # Validate that applying this slot produces 0 conflicts
        if detect_conflicts(new_slot, existing_schedule).has_conflict:
            return ResolutionResult(
                success=False,
                status="rejected",
                conflicts=conflict_res.conflicts,
                original_schedule=list(existing_schedule),
                resolved_schedule=list(existing_schedule),
                message="Resolution validation failed. Schedule preserved unchanged.",
            )
        resolved_sched = list(existing_schedule) + [new_slot]
        resolved_sched.sort(key=lambda s: time_to_minutes(s.start_time))
        return ResolutionResult(
            success=True,
            status="resolved",
            conflicts=conflict_res.conflicts,
            applied_resolution=top_option,
            available_options=options,
            original_schedule=list(existing_schedule),
            resolved_schedule=resolved_sched,
            message=f"Conflict resolved: {top_option.description}.",
        )

    elif top_option.strategy == "shift_existing":
        # Displaced existing tasks + proposed
        conflicting_ids = {c.conflicting_task_id for c in conflict_res.conflicts}
        remaining_existing = [s for s in existing_schedule if s.task_id not in conflicting_ids]
        resolved_sched = remaining_existing + top_option.adjusted_slots
        resolved_sched.sort(key=lambda s: time_to_minutes(s.start_time))

        # Final check across whole schedule
        valid = True
        for i, s1 in enumerate(resolved_sched):
            for s2 in resolved_sched[i+1:]:
                if calculate_overlap_minutes(s1.start_time, s1.end_time, s2.start_time, s2.end_time) > 0:
                    valid = False
                    break

        if not valid:
            return ResolutionResult(
                success=False,
                status="rejected",
                conflicts=conflict_res.conflicts,
                original_schedule=list(existing_schedule),
                resolved_schedule=list(existing_schedule),
                message="Displacement resolution validation failed. Schedule preserved unchanged.",
            )

        return ResolutionResult(
            success=True,
            status="resolved",
            conflicts=conflict_res.conflicts,
            applied_resolution=top_option,
            available_options=options,
            original_schedule=list(existing_schedule),
            resolved_schedule=resolved_sched,
            message=f"Conflict resolved: {top_option.description}.",
        )

    # Fallback rejection
    return ResolutionResult(
        success=False,
        status="rejected",
        conflicts=conflict_res.conflicts,
        original_schedule=list(existing_schedule),
        resolved_schedule=list(existing_schedule),
        message="Could not resolve scheduling conflict safely.",
    )
