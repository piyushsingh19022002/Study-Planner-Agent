"""
src/scheduler/scheduler.py
==========================
Deterministic study schedule generator.

This module reads pending tasks from TaskMemory and produces a day-by-day
study plan by distributing each task's estimated hours across the available
calendar days before its deadline.

It exposes three public names:

    StudySession   — one scheduled study block (date + task + hours)
    ScheduleResult — the full output: sessions, feasibility flag, warnings
    build_schedule — the main scheduling function

What this module does
---------------------
- Reads tasks from a TaskMemory instance.
- Filters out COMPLETED tasks.
- Sorts remaining tasks by deadline (earliest first), breaking ties by
  priority (HIGH before MEDIUM before LOW).
- Iterates from a given start date, allocating up to `daily_hours` per day.
- Splits a task across multiple days when its hours exceed the daily cap.
- Stops scheduling a task at (not after) its deadline.
- Flags the schedule as infeasible when a task cannot be fully placed.

What this module does NOT do
-----------------------------
- It does NOT modify any Task object or update TaskMemory.
- It does NOT call any LLM or external API.
- It does NOT persist anything to disk.
- It does NOT handle automatic re-planning.
- It does NOT resolve conflicts or optimize globally.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import List

from src.memory.task_memory import TaskMemory
from src.models.task import Priority, Status, Task


# ---------------------------------------------------------------------------
# Priority ordering helper
# ---------------------------------------------------------------------------
# Lower number = higher urgency when sorting.
# HIGH=0 comes first, MEDIUM=1 next, LOW=2 last.

_PRIORITY_ORDER: dict[Priority, int] = {
    Priority.HIGH:   0,
    Priority.MEDIUM: 1,
    Priority.LOW:    2,
}


# ---------------------------------------------------------------------------
# Output data structures
# ---------------------------------------------------------------------------

@dataclass
class StudySession:
    """
    Represents one scheduled study block on a specific date.

    Fields
    ------
    date       : The calendar date on which studying should happen.
    task_id    : Unique identifier of the task being worked on.
    task_name  : Human-readable name of the task (for display).
    hours      : Number of study hours allocated in this session.
                 May be less than the daily limit if only a fraction
                 of the task remains.

    Example
    -------
    StudySession(date=date(2026, 8, 25), task_id='...', task_name='DBMS Exam', hours=2.0)
    """

    date:      date
    task_id:   str
    task_name: str
    hours:     float

    def __str__(self) -> str:
        return (
            f"{self.date}  |  {self.task_name:<30}  |  {self.hours:.1f} hr(s)"
        )


@dataclass
class ScheduleResult:
    """
    The complete output of build_schedule().

    Fields
    ------
    sessions      : All scheduled study sessions in chronological order.
    is_feasible   : True when every pending task could be fully scheduled
                    before its deadline.  False when at least one task
                    could not be fully accommodated.
    warnings      : Human-readable messages about tasks that could not be
                    fully scheduled (one message per problematic task).
                    Empty when is_feasible is True.

    Example
    -------
    >>> result = build_schedule(memory, start_date=date.today(), daily_hours=4.0)
    >>> result.is_feasible
    True
    >>> for session in result.sessions:
    ...     print(session)
    """

    sessions:    list[StudySession] = field(default_factory=list)
    is_feasible: bool               = True
    warnings:    list[str]          = field(default_factory=list)

    def __str__(self) -> str:
        lines = [
            f"Schedule ({'FEASIBLE' if self.is_feasible else 'INFEASIBLE'}) "
            f"— {len(self.sessions)} session(s)",
            "-" * 60,
        ]
        for session in self.sessions:
            lines.append(str(session))
        if self.warnings:
            lines.append("")
            lines.append("Warnings:")
            for w in self.warnings:
                lines.append(f"  ⚠  {w}")
        return "\n".join(lines)


# ---------------------------------------------------------------------------
# Main scheduling function
# ---------------------------------------------------------------------------

def build_schedule(
    memory:      TaskMemory,
    start_date:  date,
    daily_hours: float = 4.0,
) -> ScheduleResult:
    """
    Generate a deterministic day-by-day study schedule from TaskMemory.

    Algorithm
    ---------
    1. Read all tasks from ``memory`` via ``get_all()``.
    2. Keep only non-COMPLETED tasks.
    3. Sort by deadline ascending; break ties by priority (HIGH > MEDIUM > LOW).
    4. Walk a calendar from ``start_date`` forward, filling each day up to
       ``daily_hours`` before moving to the next.
    5. For each task, allocate capacity day-by-day until the task's required
       hours are fully placed or its deadline is reached (whichever comes first).
    6. If a task cannot be fully placed before its deadline, mark the schedule
       infeasible and record a warning.

    The algorithm is greedy and deterministic: given identical inputs it always
    produces identical output.

    Parameters
    ----------
    memory : TaskMemory
        The source of tasks.  Only non-COMPLETED tasks are considered.
    start_date : date
        The first day on which study sessions may be scheduled.
        Pass ``date.today()`` for a real plan, or any fixed date for testing.
    daily_hours : float, optional
        Maximum study hours per calendar day.  Defaults to 4.0.
        Must be greater than 0.

    Returns
    -------
    ScheduleResult
        Contains all scheduled sessions, a feasibility flag, and any
        warnings about tasks that could not be fully accommodated.

    Raises
    ------
    TypeError
        If ``memory`` is not a TaskMemory instance.
        If ``start_date`` is not a datetime.date instance.
    ValueError
        If ``daily_hours`` is not positive.

    Examples
    --------
    >>> from datetime import date
    >>> from src.memory import TaskMemory
    >>> from src.tools import add_task
    >>> from src.models.task import Priority
    >>> memory = TaskMemory()
    >>> memory.add(add_task("DBMS Exam", date(2026, 8, 28), 6.0, Priority.HIGH))
    >>> result = build_schedule(memory, start_date=date(2026, 8, 25), daily_hours=3.0)
    >>> result.is_feasible
    True
    >>> len(result.sessions)
    2
    """

    # ------------------------------------------------------------------
    # Input validation
    # ------------------------------------------------------------------

    if not isinstance(memory, TaskMemory):
        raise TypeError(
            f"'memory' must be a TaskMemory instance, got {type(memory).__name__!r}."
        )

    if not isinstance(start_date, date):
        raise TypeError(
            f"'start_date' must be a datetime.date object, got {type(start_date).__name__!r}."
        )

    if not isinstance(daily_hours, (int, float)) or daily_hours <= 0:
        raise ValueError(
            f"'daily_hours' must be a positive number, got {daily_hours!r}."
        )

    daily_hours = float(daily_hours)

    # ------------------------------------------------------------------
    # Step 1 — Collect pending tasks
    # ------------------------------------------------------------------

    all_tasks: list[Task] = memory.get_all()

    pending: list[Task] = [
        t for t in all_tasks
        if t.status != Status.COMPLETED
    ]

    # ------------------------------------------------------------------
    # Step 2 — Sort: earliest deadline first, then highest priority
    # ------------------------------------------------------------------
    # Python's sort is stable, so tasks with identical (deadline, priority)
    # retain their original insertion order — making the result deterministic.

    pending.sort(
        key=lambda t: (t.due, _PRIORITY_ORDER[t.priority])
    )

    # ------------------------------------------------------------------
    # Step 3 — Build the schedule greedily
    # ------------------------------------------------------------------
    # `day_remaining[d]` tracks how many hours of capacity are still
    # available on day d.  We compute this lazily: if a date is absent
    # from the dict, it has full capacity (daily_hours).

    day_remaining: dict[date, float] = {}
    sessions:      list[StudySession] = []
    warnings:      list[str]          = []
    is_feasible:   bool               = True

    def _capacity(d: date) -> float:
        """Return remaining capacity on day d."""
        return day_remaining.get(d, daily_hours)

    def _use(d: date, hours: float) -> None:
        """Consume `hours` of capacity on day d."""
        day_remaining[d] = _capacity(d) - hours

    for task in pending:

        hours_left = task.estimated_hours  # hours still to be scheduled

        # Walk from start_date up to (and including) the deadline.
        current_day = start_date

        while hours_left > 1e-9 and current_day <= task.due:

            cap = _capacity(current_day)

            if cap > 1e-9:  # this day has remaining capacity
                allot = min(cap, hours_left)

                # Round to 2 decimal places to avoid floating-point noise
                allot = round(allot, 2)

                sessions.append(
                    StudySession(
                        date=current_day,
                        task_id=task.id,
                        task_name=task.name,
                        hours=allot,
                    )
                )
                _use(current_day, allot)
                hours_left = round(hours_left - allot, 9)

            current_day += timedelta(days=1)

        # If we still have hours left after reaching the deadline, the
        # schedule is infeasible for this task.
        if hours_left > 1e-9:
            is_feasible = False
            hours_left  = round(hours_left, 2)
            warnings.append(
                f"'{task.name}' (due {task.due}) could not be fully scheduled: "
                f"{hours_left} hr(s) unplaced before the deadline."
            )

    # Sessions are already in chronological order because we process tasks
    # by deadline and allocate greedily from start_date forward.
    # Sort by date as a final step to ensure correct ordering when multiple
    # tasks share days.
    sessions.sort(key=lambda s: s.date)

    return ScheduleResult(
        sessions=sessions,
        is_feasible=is_feasible,
        warnings=warnings,
    )
