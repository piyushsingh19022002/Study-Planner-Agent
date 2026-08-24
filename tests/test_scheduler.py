"""
tests/test_scheduler.py
=======================
Tests for build_schedule() (src/scheduler/scheduler.py).

What we are testing
-------------------
1.  A single task that fits into one day.
2.  A task split across multiple days.
3.  Multiple tasks ordered by deadline (earliest first).
4.  Priority breaks a deadline tie (HIGH before MEDIUM before LOW).
5.  COMPLETED tasks are excluded from the schedule.
6.  Daily capacity is respected — no day receives more than daily_hours.
7.  Sessions are not placed after a task's deadline.
8.  An infeasible schedule is detected and reported.
9.  The same input always produces the same output (determinism).
10. An empty memory produces an empty, feasible schedule.
11. IN_PROGRESS tasks are included (they are not COMPLETED).
12. Invalid inputs raise appropriate errors.

We use only Python's built-in unittest module — no extra dependencies.
"""

import unittest
from datetime import date, timedelta

from src.memory import TaskMemory
from src.models.task import Priority, Status, Task
from src.scheduler import ScheduleResult, StudySession, build_schedule
from src.tools.task_tool import add_task


# ---------------------------------------------------------------------------
# Shared helpers
# ---------------------------------------------------------------------------

START = date(2026, 8, 25)   # fixed "today" used across all tests


def make_memory(*tasks: Task) -> TaskMemory:
    """Create a TaskMemory pre-loaded with the given tasks."""
    memory = TaskMemory()
    for t in tasks:
        memory.add(t)
    return memory


def total_hours(result: ScheduleResult) -> float:
    """Sum all scheduled hours in a result."""
    return round(sum(s.hours for s in result.sessions), 9)


def hours_on(result: ScheduleResult, d: date) -> float:
    """Sum scheduled hours on a specific date."""
    return round(sum(s.hours for s in result.sessions if s.date == d), 9)


def sessions_for(result: ScheduleResult, task_id: str) -> list[StudySession]:
    """Return all sessions belonging to a given task_id."""
    return [s for s in result.sessions if s.task_id == task_id]


# ---------------------------------------------------------------------------
# 1. Single task fits in one day
# ---------------------------------------------------------------------------

class TestSingleTaskOneDay(unittest.TestCase):
    """A task whose hours fit within the daily limit occupies exactly one day."""

    def test_one_session_generated(self):
        task = add_task("DBMS Exam", date(2026, 8, 28), 3.0, Priority.HIGH)
        result = build_schedule(make_memory(task), START, daily_hours=4.0)

        self.assertTrue(result.is_feasible)
        self.assertEqual(len(result.sessions), 1)
        self.assertEqual(result.sessions[0].task_id, task.id)
        self.assertEqual(result.sessions[0].hours, 3.0)
        self.assertEqual(result.sessions[0].date, START)

    def test_session_name_matches_task(self):
        task = add_task("OS Lab", date(2026, 8, 30), 2.0)
        result = build_schedule(make_memory(task), START, daily_hours=4.0)

        self.assertEqual(result.sessions[0].task_name, "OS Lab")

    def test_exactly_daily_limit_uses_one_day(self):
        task = add_task("ML Project", date(2026, 8, 30), 4.0)
        result = build_schedule(make_memory(task), START, daily_hours=4.0)

        self.assertEqual(len(result.sessions), 1)
        self.assertEqual(result.sessions[0].hours, 4.0)


# ---------------------------------------------------------------------------
# 2. Task split across multiple days
# ---------------------------------------------------------------------------

class TestTaskSplitAcrossDays(unittest.TestCase):
    """A task exceeding daily capacity is spread over consecutive days."""

    def setUp(self):
        self.task = add_task("DBMS Exam revision", date(2026, 9, 1), 6.0, Priority.HIGH)
        self.result = build_schedule(make_memory(self.task), START, daily_hours=2.0)

    def test_schedule_is_feasible(self):
        self.assertTrue(self.result.is_feasible)

    def test_total_hours_equals_task_hours(self):
        self.assertAlmostEqual(total_hours(self.result), 6.0, places=6)

    def test_spread_over_three_days(self):
        self.assertEqual(len(self.result.sessions), 3)

    def test_each_session_at_most_daily_limit(self):
        for session in self.result.sessions:
            self.assertLessEqual(session.hours, 2.0 + 1e-9)

    def test_sessions_on_consecutive_dates(self):
        dates = [s.date for s in self.result.sessions]
        for i in range(1, len(dates)):
            self.assertEqual(dates[i], dates[i - 1] + timedelta(days=1))

    def test_no_session_after_deadline(self):
        for session in self.result.sessions:
            self.assertLessEqual(session.date, self.task.due)


# ---------------------------------------------------------------------------
# 3. Multiple tasks ordered by deadline
# ---------------------------------------------------------------------------

class TestDeadlineOrdering(unittest.TestCase):
    """Earlier-deadline tasks must be scheduled first."""

    def test_earlier_deadline_appears_before_later_deadline(self):
        early = add_task("Early Task", date(2026, 8, 27), 2.0)
        late  = add_task("Late Task",  date(2026, 9, 5),  2.0)
        result = build_schedule(make_memory(late, early), START, daily_hours=4.0)

        # The first session should belong to the earlier-deadline task
        self.assertTrue(result.is_feasible)
        self.assertEqual(result.sessions[0].task_id, early.id)

    def test_two_tasks_on_separate_days_ordered_by_deadline(self):
        task_a = add_task("Task A", date(2026, 8, 26), 2.0)
        task_b = add_task("Task B", date(2026, 9, 2),  2.0)
        result = build_schedule(make_memory(task_b, task_a), START, daily_hours=4.0)

        ids_in_order = [s.task_id for s in result.sessions]
        self.assertEqual(ids_in_order, [task_a.id, task_b.id])


# ---------------------------------------------------------------------------
# 4. Priority breaks deadline ties
# ---------------------------------------------------------------------------

class TestPriorityTieBreaking(unittest.TestCase):
    """When two tasks share the same deadline, HIGH priority is scheduled first."""

    def test_high_priority_scheduled_before_low(self):
        same_due = date(2026, 8, 30)
        low_task  = add_task("Low priority task",  same_due, 1.0, Priority.LOW)
        high_task = add_task("High priority task", same_due, 1.0, Priority.HIGH)
        result = build_schedule(
            make_memory(low_task, high_task), START, daily_hours=4.0
        )

        # Both fit on start day — high should appear first
        self.assertTrue(result.is_feasible)
        self.assertEqual(result.sessions[0].task_id, high_task.id)

    def test_medium_before_low_same_deadline(self):
        same_due   = date(2026, 8, 30)
        low_task   = add_task("Low",    same_due, 1.0, Priority.LOW)
        med_task   = add_task("Medium", same_due, 1.0, Priority.MEDIUM)
        result = build_schedule(
            make_memory(low_task, med_task), START, daily_hours=4.0
        )
        self.assertEqual(result.sessions[0].task_id, med_task.id)


# ---------------------------------------------------------------------------
# 5. COMPLETED tasks are excluded
# ---------------------------------------------------------------------------

class TestCompletedTasksExcluded(unittest.TestCase):
    """COMPLETED tasks must not appear in the schedule at all."""

    def test_completed_task_not_in_sessions(self):
        done = add_task("Already done", date(2026, 8, 30), 3.0)
        done.status = Status.COMPLETED
        result = build_schedule(make_memory(done), START, daily_hours=4.0)

        self.assertEqual(result.sessions, [])
        self.assertTrue(result.is_feasible)

    def test_mix_of_pending_and_completed(self):
        done    = add_task("Done task",    date(2026, 8, 28), 3.0)
        pending = add_task("Pending task", date(2026, 8, 30), 2.0)
        done.status = Status.COMPLETED
        result = build_schedule(make_memory(done, pending), START, daily_hours=4.0)

        ids = {s.task_id for s in result.sessions}
        self.assertNotIn(done.id, ids)
        self.assertIn(pending.id, ids)


# ---------------------------------------------------------------------------
# 6. Daily capacity is respected
# ---------------------------------------------------------------------------

class TestDailyCapacity(unittest.TestCase):
    """No single day should be allocated more than daily_hours."""

    def test_no_day_exceeds_capacity(self):
        task_a = add_task("Task A", date(2026, 9, 5), 5.0)
        task_b = add_task("Task B", date(2026, 9, 5), 5.0)
        result = build_schedule(make_memory(task_a, task_b), START, daily_hours=3.0)

        all_dates = {s.date for s in result.sessions}
        for d in all_dates:
            self.assertLessEqual(hours_on(result, d), 3.0 + 1e-9,
                                 msg=f"Day {d} exceeded daily limit")

    def test_fractional_daily_limit(self):
        task = add_task("Task", date(2026, 9, 10), 2.5)
        result = build_schedule(make_memory(task), START, daily_hours=1.0)

        for s in result.sessions:
            self.assertLessEqual(s.hours, 1.0 + 1e-9)
        self.assertAlmostEqual(total_hours(result), 2.5, places=6)


# ---------------------------------------------------------------------------
# 7. Sessions do not exceed deadline
# ---------------------------------------------------------------------------

class TestNoSessionsAfterDeadline(unittest.TestCase):
    """All sessions for a task must fall on or before the task's due date."""

    def test_sessions_on_or_before_due_date(self):
        task = add_task("DBMS", date(2026, 8, 27), 4.0)
        result = build_schedule(make_memory(task), START, daily_hours=2.0)

        for s in result.sessions:
            self.assertLessEqual(s.date, task.due,
                                 msg=f"Session on {s.date} is after deadline {task.due}")


# ---------------------------------------------------------------------------
# 8. Infeasible schedule detection
# ---------------------------------------------------------------------------

class TestInfeasibleSchedule(unittest.TestCase):
    """When a task cannot fit before its deadline, the result is infeasible."""

    def test_task_due_same_day_not_enough_capacity(self):
        # Task needs 5 hours but deadline is the same as start, daily cap = 2
        task = add_task("Tight task", START, 5.0)
        result = build_schedule(make_memory(task), START, daily_hours=2.0)

        self.assertFalse(result.is_feasible)
        self.assertTrue(len(result.warnings) > 0)

    def test_warning_contains_task_name(self):
        task = add_task("My tight task", START, 10.0)
        result = build_schedule(make_memory(task), START, daily_hours=2.0)

        combined = " ".join(result.warnings)
        self.assertIn("My tight task", combined)

    def test_one_feasible_one_infeasible(self):
        easy = add_task("Easy task", date(2026, 9, 10), 2.0)
        hard = add_task("Hard task", START, 10.0)    # deadline = today, impossible
        result = build_schedule(make_memory(easy, hard), START, daily_hours=2.0)

        self.assertFalse(result.is_feasible)
        # The feasible task should still be scheduled
        ids = {s.task_id for s in result.sessions}
        self.assertIn(easy.id, ids)


# ---------------------------------------------------------------------------
# 9. Determinism
# ---------------------------------------------------------------------------

class TestDeterminism(unittest.TestCase):
    """Identical inputs must always produce identical outputs."""

    def _make_loaded_memory(self) -> TaskMemory:
        memory = TaskMemory()
        memory.add(add_task("DBMS Exam", date(2026, 8, 28), 6.0, Priority.HIGH))
        memory.add(add_task("OS Lab",    date(2026, 8, 30), 3.0, Priority.MEDIUM))
        memory.add(add_task("ML Mini",   date(2026, 9, 5),  4.0, Priority.LOW))
        return memory

    def test_same_sessions_produced_twice(self):
        result_a = build_schedule(self._make_loaded_memory(), START, 3.0)
        result_b = build_schedule(self._make_loaded_memory(), START, 3.0)

        dates_a = [(s.date, s.task_name, s.hours) for s in result_a.sessions]
        dates_b = [(s.date, s.task_name, s.hours) for s in result_b.sessions]
        self.assertEqual(dates_a, dates_b)


# ---------------------------------------------------------------------------
# 10. Edge cases
# ---------------------------------------------------------------------------

class TestEdgeCases(unittest.TestCase):
    """Miscellaneous edge cases."""

    def test_empty_memory_returns_feasible_empty_schedule(self):
        result = build_schedule(TaskMemory(), START, daily_hours=4.0)
        self.assertEqual(result.sessions, [])
        self.assertTrue(result.is_feasible)
        self.assertEqual(result.warnings, [])

    def test_in_progress_task_is_scheduled(self):
        """IN_PROGRESS tasks are not complete — they should be scheduled."""
        task = add_task("In progress task", date(2026, 9, 5), 4.0)
        task.status = Status.IN_PROGRESS
        result = build_schedule(make_memory(task), START, daily_hours=4.0)

        ids = {s.task_id for s in result.sessions}
        self.assertIn(task.id, ids)

    def test_start_date_after_deadline_infeasible(self):
        """If start_date is after the task deadline, nothing can be scheduled."""
        task = add_task("Past due task", date(2026, 8, 20), 3.0)
        late_start = date(2026, 8, 25)
        result = build_schedule(make_memory(task), late_start, daily_hours=4.0)

        self.assertFalse(result.is_feasible)

    def test_invalid_memory_type_raises(self):
        with self.assertRaises(TypeError):
            build_schedule("not-a-memory", START, daily_hours=4.0)

    def test_invalid_start_date_type_raises(self):
        with self.assertRaises(TypeError):
            build_schedule(TaskMemory(), "2026-08-25", daily_hours=4.0)

    def test_zero_daily_hours_raises(self):
        with self.assertRaises(ValueError):
            build_schedule(TaskMemory(), START, daily_hours=0)

    def test_negative_daily_hours_raises(self):
        with self.assertRaises(ValueError):
            build_schedule(TaskMemory(), START, daily_hours=-2.0)


if __name__ == "__main__":
    unittest.main()
