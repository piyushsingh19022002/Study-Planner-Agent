"""
src/tools/schedule_tool.py
==========================
Tool for generating a study schedule from the user's pending tasks.

This module exposes a single public function:

    schedule_tasks(memory, start_date, daily_hours) -> ScheduleResult

What it does
------------
schedule_tasks() is the entry point for producing a study schedule.
It validates the tool inputs, delegates all scheduling logic to the
existing Scheduler, and returns the structured result.

What it does NOT do
-------------------
- It does NOT contain any scheduling algorithm of its own.
- It does NOT sort tasks, allocate hours, or split tasks across days.
  All of that is the Scheduler's responsibility.
- It does NOT modify TaskMemory — it is read-only with respect to storage.
- It does NOT interact with any LLM or external API.
- It does NOT make autonomous decisions.

The purpose of this layer
--------------------------
A future Agent (LLM-based decision maker) needs a clean, callable
interface for each action it can take.  schedule_tasks() is that
interface for "generate a study schedule".

The Agent will call schedule_tasks() and inspect the returned
ScheduleResult — in particular result.is_feasible and result.warnings —
to decide how to respond to the user.
"""

from __future__ import annotations

from datetime import date

from src.memory.task_memory import TaskMemory
from src.scheduler.scheduler import ScheduleResult, build_schedule


# ---------------------------------------------------------------------------
# Public tool function
# ---------------------------------------------------------------------------

def schedule_tasks(
    memory:      TaskMemory,
    start_date:  date,
    daily_hours: float = 4.0,
) -> ScheduleResult:
    """
    Generate a study schedule from the pending tasks stored in memory.

    This tool exposes the Scheduler as a callable action for the Agent.
    It validates the inputs, calls build_schedule(), and returns the
    structured result unchanged so the Agent can inspect it directly.

    An infeasible result (result.is_feasible == False) is NOT an error —
    it is a valid, informative outcome that the Agent will use to decide
    what to tell the user.

    Parameters
    ----------
    memory : TaskMemory
        The task store to read pending tasks from.
        Only non-COMPLETED tasks will appear in the schedule.
    start_date : date
        The first calendar date on which study sessions may be placed.
        Typically today's date in production; use a fixed date in tests.
    daily_hours : float, optional
        Maximum study hours the user can commit to per day.
        Defaults to 4.0.  Must be a positive number.

    Returns
    -------
    ScheduleResult
        A structured object containing:
          - sessions     : list of StudySession (date / task / hours)
          - is_feasible  : True if every pending task fit before its deadline
          - warnings     : one message per task that could not be fully placed

    Raises
    ------
    TypeError
        If ``memory`` is not a TaskMemory instance.
        If ``start_date`` is not a datetime.date object.
    ValueError
        If ``daily_hours`` is not a positive number.

    Examples
    --------
    >>> from datetime import date
    >>> from src.memory import TaskMemory
    >>> from src.models.task import Priority
    >>> from src.tools import add_task, schedule_tasks
    >>> memory = TaskMemory()
    >>> memory.add(add_task("DBMS Exam revision", date(2026, 8, 28), 6.0, Priority.HIGH))
    >>> result = schedule_tasks(memory, start_date=date(2026, 8, 25), daily_hours=3.0)
    >>> result.is_feasible
    True
    >>> for session in result.sessions:
    ...     print(session)
    2026-08-25  |  DBMS Exam revision             |  3.0 hr(s)
    2026-08-26  |  DBMS Exam revision             |  3.0 hr(s)
    """

    # ------------------------------------------------------------------
    # Input validation
    # ------------------------------------------------------------------
    # Validate here so the error message clearly names this tool function,
    # not the internal build_schedule() call.  build_schedule() performs
    # its own validation too — this is defence-in-depth.

    if not isinstance(memory, TaskMemory):
        raise TypeError(
            f"'memory' must be a TaskMemory instance, got {type(memory).__name__!r}. "
            "Pass the TaskMemory object that holds the user's tasks."
        )

    if not isinstance(start_date, date):
        raise TypeError(
            f"'start_date' must be a datetime.date object, got {type(start_date).__name__!r}. "
            "Example: date(2026, 8, 25) or date.today()"
        )

    if not isinstance(daily_hours, (int, float)) or daily_hours <= 0:
        raise ValueError(
            f"'daily_hours' must be a positive number, got {daily_hours!r}. "
            "Example: 3.0 means the user can study up to 3 hours per day."
        )

    # ------------------------------------------------------------------
    # Delegate to the Scheduler
    # ------------------------------------------------------------------
    # All scheduling logic — sorting, allocation, splitting, infeasibility
    # detection — lives in build_schedule().  This tool is a thin wrapper.

    result: ScheduleResult = build_schedule(
        memory=memory,
        start_date=start_date,
        daily_hours=float(daily_hours),
    )

    # Return the result as-is.
    # An infeasible result is valid and informative — do NOT raise an
    # exception for it.  The Agent will read result.is_feasible and
    # result.warnings to decide what to say to the user.
    return result
