"""
src/models/task.py
==================
Data model for a single Study Task.

A Task represents one unit of academic work the student needs to complete —
an exam, assignment, lab, project, or any other study obligation.

This module defines:
  - Priority  : how important a task is (LOW / MEDIUM / HIGH)
  - Status    : the current state of a task (PENDING / IN_PROGRESS / COMPLETED)
  - Task      : the task itself, with all relevant fields

What this module does NOT do:
  - It does not store tasks anywhere (that is the memory module's job).
  - It does not calculate schedules (that is the scheduler's job).
  - It does not call any LLM or external API.
  - It does not implement add_task() or build_schedule().
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import date
from enum import Enum


# ---------------------------------------------------------------------------
# Priority
# ---------------------------------------------------------------------------

class Priority(Enum):
    """
    Represents how important a study task is relative to others.

    Used by the scheduler to break ties when two tasks have similar deadlines.

    Values
    ------
    LOW    : Nice-to-have work — can be pushed back if time is tight.
    MEDIUM : Standard coursework — should be completed on time.
    HIGH   : Critical work — exam, major project, or heavily weighted task.
    """

    LOW    = "low"
    MEDIUM = "medium"
    HIGH   = "high"


# ---------------------------------------------------------------------------
# Status
# ---------------------------------------------------------------------------

class Status(Enum):
    """
    Represents the current completion state of a task.

    The scheduler uses this to skip COMPLETED tasks and to adjust estimated
    study hours for IN_PROGRESS tasks (only remaining hours need scheduling).

    Values
    ------
    PENDING     : Task has not been started yet.
    IN_PROGRESS : Task has been started but is not finished.
    COMPLETED   : Task is done — the scheduler ignores it.
    """

    PENDING     = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED   = "completed"


# ---------------------------------------------------------------------------
# Task
# ---------------------------------------------------------------------------

@dataclass
class Task:
    """
    Represents a single study task the student needs to prepare for.

    Fields
    ------
    name             : Human-readable description of the task.
    due              : The deadline — the date by which it must be done.
    estimated_hours  : How many total hours the student expects to need.
    priority         : Importance level (LOW / MEDIUM / HIGH).
    status           : Current state (PENDING / IN_PROGRESS / COMPLETED).
    id               : Unique identifier — auto-generated, usually not set manually.

    Example
    -------
    >>> from datetime import date
    >>> task = Task(
    ...     name="DBMS Exam revision",
    ...     due=date(2026, 8, 28),
    ...     estimated_hours=6.0,
    ...     priority=Priority.HIGH,
    ... )
    >>> task.status
    <Status.PENDING: 'pending'>
    """

    # ── Required fields (must be provided) ───────────────────────────────────

    name: str
    """Short, human-readable description of the task. Must not be empty."""

    due: date
    """
    The deadline for this task.
    Use datetime.date — no time component needed at this stage.
    Example: date(2026, 8, 25)
    """

    estimated_hours: float
    """
    Total number of study hours the student estimates they need.
    Must be a positive number. Example: 4.5 means "four and a half hours".
    """

    # ── Optional fields (have defaults) ──────────────────────────────────────

    priority: Priority = Priority.MEDIUM
    """
    How important this task is. Defaults to MEDIUM.
    The scheduler uses this to break ties between tasks with similar deadlines.
    """

    status: Status = Status.PENDING
    """
    Current state of the task. Defaults to PENDING.
    The scheduler skips COMPLETED tasks entirely.
    """

    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    """
    Unique identifier for this task. Auto-generated as a UUID string.
    Callers should not normally set this manually.
    Example: "f47ac10b-58cc-4372-a567-0e02b2c3d479"
    """

    # ── Post-init validation ──────────────────────────────────────────────────

    def __post_init__(self) -> None:
        """
        Runs automatically after __init__. Validates field values.

        Raises
        ------
        ValueError
            If name is empty or whitespace-only.
            If estimated_hours is zero or negative.
        TypeError
            If due is not a datetime.date instance.
            If priority is not a Priority enum member.
            If status is not a Status enum member.
        """
        # -- name must not be blank --
        if not self.name or not self.name.strip():
            raise ValueError(
                "Task name must not be empty. "
                "Provide a meaningful name like 'DBMS Exam revision'."
            )
        self.name = self.name.strip()   # remove accidental leading/trailing spaces

        # -- due must be a date --
        if not isinstance(self.due, date):
            raise TypeError(
                f"'due' must be a datetime.date object, got {type(self.due).__name__}. "
                "Example: date(2026, 8, 25)"
            )

        # -- estimated_hours must be positive --
        if self.estimated_hours <= 0:
            raise ValueError(
                f"'estimated_hours' must be greater than 0, got {self.estimated_hours}. "
                "Even a 15-minute task should be represented as 0.25."
            )

        # -- priority must be a Priority enum member --
        if not isinstance(self.priority, Priority):
            raise TypeError(
                f"'priority' must be a Priority enum member (Priority.LOW, "
                f"Priority.MEDIUM, Priority.HIGH), got {self.priority!r}."
            )

        # -- status must be a Status enum member --
        if not isinstance(self.status, Status):
            raise TypeError(
                f"'status' must be a Status enum member (Status.PENDING, "
                f"Status.IN_PROGRESS, Status.COMPLETED), got {self.status!r}."
            )

    # ── Convenience properties ────────────────────────────────────────────────

    @property
    def is_completed(self) -> bool:
        """Returns True if this task is marked as COMPLETED."""
        return self.status == Status.COMPLETED

    @property
    def is_pending(self) -> bool:
        """Returns True if this task has not been started yet."""
        return self.status == Status.PENDING

    # ── Human-readable representation ─────────────────────────────────────────

    def __str__(self) -> str:
        """
        Short, readable summary of the task. Useful for debugging and logs.

        Example output:
            [HIGH | PENDING] DBMS Exam revision — due 2026-08-28 (6.0 hrs)
        """
        return (
            f"[{self.priority.value.upper()} | {self.status.value.upper()}] "
            f"{self.name} — due {self.due} ({self.estimated_hours} hrs)"
        )
