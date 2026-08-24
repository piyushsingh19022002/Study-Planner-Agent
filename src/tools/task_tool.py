"""
src/tools/task_tool.py
======================
Tool for creating a new study task.

This module exposes a single public function:

    add_task(name, due, estimated_hours, priority) -> Task

What it does
------------
add_task() is the entry point for adding a study task to the planner.
It validates all inputs, normalises them where needed, and constructs
a fully-formed Task object ready for the rest of the system to use.

What it does NOT do
-------------------
- It does NOT store the task anywhere (memory is a later commit).
- It does NOT interact with any LLM or external API.
- It does NOT implement scheduling logic.
- It does NOT maintain a global list of tasks.

The caller is responsible for deciding what to do with the returned Task —
for now that simply means inspecting or printing it.
"""

from __future__ import annotations

from datetime import date

from src.models.task import Priority, Status, Task


# ---------------------------------------------------------------------------
# Public tool function
# ---------------------------------------------------------------------------

def add_task(
    name: str,
    due: date,
    estimated_hours: float,
    priority: Priority = Priority.MEDIUM,
) -> Task:
    """
    Create and return a new study Task.

    This function validates the supplied inputs, then delegates to the Task
    dataclass (which runs its own ``__post_init__`` validation as a second
    safety net).  The returned Task always has ``status = Status.PENDING``
    because a brand-new task has not been started yet.

    Parameters
    ----------
    name : str
        A short, human-readable description of the task.
        Must not be empty or whitespace-only.
        Example: ``"DBMS Exam revision"``

    due : date
        The deadline by which the task must be completed.
        Must be a ``datetime.date`` object.
        Example: ``date(2026, 8, 28)``

    estimated_hours : float
        How many total study hours the student expects the task to take.
        Must be a positive number greater than zero.
        Example: ``6.0`` (six hours), ``0.5`` (thirty minutes)

    priority : Priority, optional
        How important the task is relative to others.
        Must be one of ``Priority.LOW``, ``Priority.MEDIUM``, ``Priority.HIGH``.
        Defaults to ``Priority.MEDIUM``.

    Returns
    -------
    Task
        A fully-formed Task object with a unique ``id``, the supplied fields,
        and ``status`` set to ``Status.PENDING``.

    Raises
    ------
    ValueError
        If ``name`` is empty or whitespace-only.
        If ``estimated_hours`` is zero or negative.
    TypeError
        If ``due`` is not a ``datetime.date`` instance.
        If ``priority`` is not a ``Priority`` enum member.

    Examples
    --------
    >>> from datetime import date
    >>> from src.models.task import Priority
    >>> task = add_task(
    ...     name="DBMS Exam revision",
    ...     due=date(2026, 8, 28),
    ...     estimated_hours=6.0,
    ...     priority=Priority.HIGH,
    ... )
    >>> task.status
    <Status.PENDING: 'pending'>
    >>> task.name
    'DBMS Exam revision'
    """

    # ------------------------------------------------------------------
    # Step 1 — Validate name
    # ------------------------------------------------------------------
    # We check here explicitly so the error message comes from the tool
    # layer rather than bubbling up from the Task dataclass internals.
    # The Task model also validates this, so even if someone bypasses
    # add_task() and constructs a Task directly, the check still runs.

    if not isinstance(name, str) or not name.strip():
        raise ValueError(
            "Task name must not be empty. "
            "Provide a meaningful description like 'DBMS Exam revision'."
        )

    # ------------------------------------------------------------------
    # Step 2 — Validate due date
    # ------------------------------------------------------------------
    # The Task model uses datetime.date.  We enforce the same type here
    # so callers get a clear error message if they accidentally pass a
    # string like "2026-08-28" instead of date(2026, 8, 28).

    if not isinstance(due, date):
        raise TypeError(
            f"'due' must be a datetime.date object, got {type(due).__name__!r}. "
            "Example: from datetime import date; date(2026, 8, 28)"
        )

    # ------------------------------------------------------------------
    # Step 3 — Validate estimated_hours
    # ------------------------------------------------------------------

    if not isinstance(estimated_hours, (int, float)):
        raise TypeError(
            f"'estimated_hours' must be a number, got {type(estimated_hours).__name__!r}."
        )

    if estimated_hours <= 0:
        raise ValueError(
            f"'estimated_hours' must be greater than 0, got {estimated_hours}. "
            "Even a 15-minute task should be entered as 0.25."
        )

    # ------------------------------------------------------------------
    # Step 4 — Validate priority
    # ------------------------------------------------------------------
    # Priority must be a Priority enum member, not a raw string.
    # This prevents silent bugs like priority="high" vs Priority.HIGH.

    if not isinstance(priority, Priority):
        raise TypeError(
            f"'priority' must be a Priority enum member "
            f"(Priority.LOW, Priority.MEDIUM, Priority.HIGH), got {priority!r}. "
            "Example: from src.models.task import Priority; Priority.HIGH"
        )

    # ------------------------------------------------------------------
    # Step 5 — Construct and return the Task
    # ------------------------------------------------------------------
    # We do not set 'status' or 'id' manually:
    #   - status defaults to Status.PENDING  (Task model default)
    #   - id      defaults to a new UUID     (Task model default_factory)
    #
    # The Task dataclass __post_init__ runs its own validation as a
    # second layer — this is intentional defence-in-depth.

    task = Task(
        name=name,
        due=due,
        estimated_hours=float(estimated_hours),  # normalise int → float
        priority=priority,
        # status and id use their defaults — do not override here
    )

    return task
