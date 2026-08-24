"""
tests/test_schedule_tool.py
===========================
Tests for schedule_tasks() (src/tools/schedule_tool.py).

What we are testing
-------------------
1.  Tool successfully produces a schedule for a valid input.
2.  Tool returns a ScheduleResult (the correct type).
3.  Tool passes start_date and daily_hours correctly to the Scheduler.
4.  Tool exposes an infeasible schedule without raising an exception.
5.  Infeasible result contains warnings and is_feasible == False.
6.  Invalid memory type raises TypeError.
7.  Invalid start_date type raises TypeError.
8.  Zero daily_hours raises ValueError.
9.  Negative daily_hours raises ValueError.
10. Tool can be imported from the src.tools package (integration smoke test).
11. schedule_tasks() + add_task() + TaskMemory end-to-end pipeline works.

We use only Python's built-in unittest module — no extra dependencies.
"""

import unittest
from datetime import date

from src.memory import TaskMemory
from src.models.task import Priority, Status
from src.scheduler import ScheduleResult, StudySession
from src.tools import add_task, schedule_tasks


# ---------------------------------------------------------------------------
# Shared helpers
# ---------------------------------------------------------------------------

START = date(2026, 8, 25)


def make_memory(*specs) -> TaskMemory:
    """
    Build a TaskMemory pre-loaded with tasks.

    Each spec is a tuple: (name, due_date, hours) or
    (name, due_date, hours, priority).
    """
    memory = TaskMemory()
    for spec in specs:
        name, due, hours = spec[0], spec[1], spec[2]
        priority = spec[3] if len(spec) > 3 else Priority.MEDIUM
        memory.add(add_task(name=name, due=due, estimated_hours=hours, priority=priority))
    return memory


# ---------------------------------------------------------------------------
# 1-3. Basic successful schedule generation
# ---------------------------------------------------------------------------

class TestScheduleToolSuccess(unittest.TestCase):
    """Tool produces a correct, structured schedule from valid inputs."""

    def setUp(self):
        self.memory = make_memory(
            ("DBMS Exam revision", date(2026, 8, 28), 6.0, Priority.HIGH),
        )

    def test_returns_schedule_result_instance(self):
        """schedule_tasks() must return a ScheduleResult object."""
        result = schedule_tasks(self.memory, START, daily_hours=3.0)
        self.assertIsInstance(result, ScheduleResult)

    def test_feasible_schedule_produced(self):
        """A task that fits before its deadline produces a feasible result."""
        result = schedule_tasks(self.memory, START, daily_hours=3.0)
        self.assertTrue(result.is_feasible)
        self.assertEqual(result.warnings, [])

    def test_sessions_are_study_session_instances(self):
        """Every item in result.sessions must be a StudySession."""
        result = schedule_tasks(self.memory, START, daily_hours=3.0)
        for session in result.sessions:
            self.assertIsInstance(session, StudySession)

    def test_total_hours_equals_task_hours(self):
        """Total scheduled hours must equal the task's estimated_hours."""
        result = schedule_tasks(self.memory, START, daily_hours=3.0)
        total = round(sum(s.hours for s in result.sessions), 6)
        self.assertAlmostEqual(total, 6.0, places=5)

    def test_sessions_not_after_deadline(self):
        """No session should be placed after the task's deadline."""
        result = schedule_tasks(self.memory, START, daily_hours=3.0)
        for session in result.sessions:
            self.assertLessEqual(session.date, date(2026, 8, 28))


# ---------------------------------------------------------------------------
# 4-5. Infeasible schedule is exposed, not hidden
# ---------------------------------------------------------------------------

class TestScheduleToolInfeasible(unittest.TestCase):
    """An infeasible schedule must be returned, not raise an exception."""

    def test_infeasible_schedule_does_not_raise(self):
        """
        When a task cannot fit before its deadline, schedule_tasks() must
        return (not raise).  is_feasible will be False.
        """
        memory = make_memory(("Impossible task", START, 20.0))
        # Only one day available (deadline == start_date), capacity 2 hrs
        try:
            result = schedule_tasks(memory, START, daily_hours=2.0)
        except Exception as exc:
            self.fail(
                f"schedule_tasks() raised unexpectedly for infeasible input: {exc}"
            )

    def test_infeasible_result_flag(self):
        """result.is_feasible must be False for an impossible schedule."""
        memory = make_memory(("Impossible task", START, 20.0))
        result = schedule_tasks(memory, START, daily_hours=2.0)
        self.assertFalse(result.is_feasible)

    def test_infeasible_result_has_warnings(self):
        """result.warnings must be non-empty for an infeasible schedule."""
        memory = make_memory(("Impossible task", START, 20.0))
        result = schedule_tasks(memory, START, daily_hours=2.0)
        self.assertGreater(len(result.warnings), 0)

    def test_infeasible_warning_names_the_task(self):
        """The warning message must reference the problematic task's name."""
        memory = make_memory(("My hard task", START, 50.0))
        result = schedule_tasks(memory, START, daily_hours=2.0)
        combined = " ".join(result.warnings)
        self.assertIn("My hard task", combined)


# ---------------------------------------------------------------------------
# 6-9. Invalid inputs raise appropriate errors
# ---------------------------------------------------------------------------

class TestScheduleToolValidation(unittest.TestCase):
    """Invalid inputs must raise TypeError or ValueError immediately."""

    def test_non_memory_raises_type_error(self):
        """Passing a plain dict instead of TaskMemory must raise TypeError."""
        with self.assertRaises(TypeError):
            schedule_tasks({"tasks": []}, START, daily_hours=3.0)

    def test_none_memory_raises_type_error(self):
        """Passing None as memory must raise TypeError."""
        with self.assertRaises(TypeError):
            schedule_tasks(None, START, daily_hours=3.0)

    def test_string_start_date_raises_type_error(self):
        """Passing a date string instead of date object must raise TypeError."""
        with self.assertRaises(TypeError):
            schedule_tasks(TaskMemory(), "2026-08-25", daily_hours=3.0)

    def test_none_start_date_raises_type_error(self):
        """Passing None as start_date must raise TypeError."""
        with self.assertRaises(TypeError):
            schedule_tasks(TaskMemory(), None, daily_hours=3.0)

    def test_zero_daily_hours_raises_value_error(self):
        """daily_hours=0 must raise ValueError."""
        with self.assertRaises(ValueError):
            schedule_tasks(TaskMemory(), START, daily_hours=0)

    def test_negative_daily_hours_raises_value_error(self):
        """Negative daily_hours must raise ValueError."""
        with self.assertRaises(ValueError):
            schedule_tasks(TaskMemory(), START, daily_hours=-1.5)

    def test_string_daily_hours_raises_value_error(self):
        """Passing a string for daily_hours must raise ValueError."""
        with self.assertRaises((TypeError, ValueError)):
            schedule_tasks(TaskMemory(), START, daily_hours="four")


# ---------------------------------------------------------------------------
# 10. Package-level import smoke test
# ---------------------------------------------------------------------------

class TestScheduleToolImport(unittest.TestCase):
    """schedule_tasks must be importable from the src.tools package."""

    def test_importable_from_package(self):
        """from src.tools import schedule_tasks must work."""
        from src.tools import schedule_tasks as st
        self.assertTrue(callable(st))

    def test_add_task_still_importable(self):
        """Existing add_task import must not have been broken."""
        from src.tools import add_task as at
        self.assertTrue(callable(at))


# ---------------------------------------------------------------------------
# 11. End-to-end pipeline: add_task + TaskMemory + schedule_tasks
# ---------------------------------------------------------------------------

class TestScheduleToolEndToEnd(unittest.TestCase):
    """
    Verify the full pipeline:
    add_task() → TaskMemory → schedule_tasks() → ScheduleResult.
    """

    def setUp(self):
        self.memory = TaskMemory()

    def test_full_pipeline_single_task(self):
        """Single task created, stored, and scheduled end-to-end."""
        task = add_task("OS Lab", date(2026, 9, 5), 4.0, Priority.HIGH)
        self.memory.add(task)

        result = schedule_tasks(self.memory, START, daily_hours=2.0)

        self.assertTrue(result.is_feasible)
        ids = {s.task_id for s in result.sessions}
        self.assertIn(task.id, ids)

    def test_full_pipeline_multiple_tasks(self):
        """Multiple tasks created, stored, and scheduled end-to-end."""
        task_a = add_task("DBMS Exam", date(2026, 8, 28), 4.0, Priority.HIGH)
        task_b = add_task("OS Assignment", date(2026, 9, 2), 3.0, Priority.MEDIUM)
        self.memory.add(task_a)
        self.memory.add(task_b)

        result = schedule_tasks(self.memory, START, daily_hours=3.0)

        self.assertTrue(result.is_feasible)
        ids = {s.task_id for s in result.sessions}
        self.assertIn(task_a.id, ids)
        self.assertIn(task_b.id, ids)

    def test_completed_task_not_in_schedule(self):
        """A COMPLETED task must not appear in the generated schedule."""
        done = add_task("Already done", date(2026, 8, 28), 3.0)
        done.status = Status.COMPLETED
        pending = add_task("Pending task", date(2026, 9, 5), 2.0)
        self.memory.add(done)
        self.memory.add(pending)

        result = schedule_tasks(self.memory, START, daily_hours=4.0)

        ids = {s.task_id for s in result.sessions}
        self.assertNotIn(done.id, ids)
        self.assertIn(pending.id, ids)

    def test_empty_memory_returns_feasible_empty_result(self):
        """Empty TaskMemory produces an empty, feasible ScheduleResult."""
        result = schedule_tasks(self.memory, START, daily_hours=4.0)

        self.assertEqual(result.sessions, [])
        self.assertTrue(result.is_feasible)
        self.assertEqual(result.warnings, [])

    def test_integer_daily_hours_accepted(self):
        """schedule_tasks() must accept an integer for daily_hours."""
        task = add_task("Quick task", date(2026, 9, 1), 2.0)
        self.memory.add(task)
        result = schedule_tasks(self.memory, START, daily_hours=2)
        self.assertIsInstance(result, ScheduleResult)


if __name__ == "__main__":
    unittest.main()
