"""
tests/test_task_tool.py
=======================
Tests for the add_task() tool (src/tools/task_tool.py).

What we are testing
-------------------
- Valid task creation returns a fully-formed Task.
- Empty or whitespace-only names are rejected.
- Zero and negative estimated_hours are rejected.
- Priority defaults to MEDIUM when not supplied.
- An explicit priority is stored correctly.
- A raw string passed as priority is rejected.
- Every new task starts with Status.PENDING.
- Two tasks created in sequence get different IDs.
- Passing an integer for estimated_hours is accepted (normalised to float).

We use only Python's built-in unittest module — no extra dependencies.
"""

import unittest
from datetime import date

from src.models.task import Priority, Status, Task
from src.tools.task_tool import add_task


# ---------------------------------------------------------------------------
# Helper — a valid baseline set of arguments used across multiple tests
# ---------------------------------------------------------------------------

VALID_NAME  = "DBMS Exam revision"
VALID_DUE   = date(2026, 8, 28)
VALID_HOURS = 6.0


class TestAddTaskValidInput(unittest.TestCase):
    """add_task() should succeed and return a correct Task for valid inputs."""

    def test_returns_task_instance(self):
        """Return type must be Task."""
        task = add_task(VALID_NAME, VALID_DUE, VALID_HOURS)
        self.assertIsInstance(task, Task)

    def test_name_is_stored_correctly(self):
        """The name field should match what was passed in (stripped)."""
        task = add_task("  DBMS Exam revision  ", VALID_DUE, VALID_HOURS)
        self.assertEqual(task.name, "DBMS Exam revision")

    def test_due_is_stored_correctly(self):
        """The due field should match the supplied date."""
        task = add_task(VALID_NAME, VALID_DUE, VALID_HOURS)
        self.assertEqual(task.due, VALID_DUE)

    def test_estimated_hours_stored_correctly(self):
        """The estimated_hours field should match what was passed."""
        task = add_task(VALID_NAME, VALID_DUE, 4.5)
        self.assertEqual(task.estimated_hours, 4.5)

    def test_integer_hours_normalised_to_float(self):
        """An integer for estimated_hours should be stored as a float."""
        task = add_task(VALID_NAME, VALID_DUE, 3)
        self.assertIsInstance(task.estimated_hours, float)
        self.assertEqual(task.estimated_hours, 3.0)

    def test_default_priority_is_medium(self):
        """When priority is not supplied it must default to Priority.MEDIUM."""
        task = add_task(VALID_NAME, VALID_DUE, VALID_HOURS)
        self.assertEqual(task.priority, Priority.MEDIUM)

    def test_explicit_priority_high(self):
        """Priority.HIGH passed explicitly should be stored as-is."""
        task = add_task(VALID_NAME, VALID_DUE, VALID_HOURS, priority=Priority.HIGH)
        self.assertEqual(task.priority, Priority.HIGH)

    def test_explicit_priority_low(self):
        """Priority.LOW passed explicitly should be stored as-is."""
        task = add_task(VALID_NAME, VALID_DUE, VALID_HOURS, priority=Priority.LOW)
        self.assertEqual(task.priority, Priority.LOW)

    def test_default_status_is_pending(self):
        """A newly created task must always start as PENDING."""
        task = add_task(VALID_NAME, VALID_DUE, VALID_HOURS)
        self.assertEqual(task.status, Status.PENDING)

    def test_task_id_is_string(self):
        """Task ID should be a non-empty string."""
        task = add_task(VALID_NAME, VALID_DUE, VALID_HOURS)
        self.assertIsInstance(task.id, str)
        self.assertTrue(len(task.id) > 0)

    def test_two_tasks_have_different_ids(self):
        """Every call to add_task() must produce a unique ID."""
        task_a = add_task("Task A", VALID_DUE, 2.0)
        task_b = add_task("Task B", VALID_DUE, 3.0)
        self.assertNotEqual(task_a.id, task_b.id)

    def test_fractional_hours_accepted(self):
        """Small fractional hours like 0.25 (15 min) should be accepted."""
        task = add_task(VALID_NAME, VALID_DUE, 0.25)
        self.assertEqual(task.estimated_hours, 0.25)


class TestAddTaskInvalidName(unittest.TestCase):
    """add_task() should reject bad task names."""

    def test_empty_string_raises_value_error(self):
        """Empty string name must raise ValueError."""
        with self.assertRaises(ValueError):
            add_task("", VALID_DUE, VALID_HOURS)

    def test_whitespace_only_raises_value_error(self):
        """A name that is only spaces must raise ValueError."""
        with self.assertRaises(ValueError):
            add_task("   ", VALID_DUE, VALID_HOURS)


class TestAddTaskInvalidHours(unittest.TestCase):
    """add_task() should reject non-positive estimated_hours."""

    def test_zero_hours_raises_value_error(self):
        """0 hours must be rejected."""
        with self.assertRaises(ValueError):
            add_task(VALID_NAME, VALID_DUE, 0)

    def test_negative_hours_raises_value_error(self):
        """Negative hours must be rejected."""
        with self.assertRaises(ValueError):
            add_task(VALID_NAME, VALID_DUE, -3.0)

    def test_string_hours_raises_type_error(self):
        """Passing a string instead of a number must raise TypeError."""
        with self.assertRaises(TypeError):
            add_task(VALID_NAME, VALID_DUE, "six")


class TestAddTaskInvalidDue(unittest.TestCase):
    """add_task() should reject a due date that is not a datetime.date."""

    def test_string_due_raises_type_error(self):
        """A string deadline must raise TypeError."""
        with self.assertRaises(TypeError):
            add_task(VALID_NAME, "2026-08-28", VALID_HOURS)

    def test_none_due_raises_type_error(self):
        """None as a deadline must raise TypeError."""
        with self.assertRaises(TypeError):
            add_task(VALID_NAME, None, VALID_HOURS)


class TestAddTaskInvalidPriority(unittest.TestCase):
    """add_task() should reject a priority that is not a Priority enum member."""

    def test_string_priority_raises_type_error(self):
        """A raw string like 'high' must raise TypeError."""
        with self.assertRaises(TypeError):
            add_task(VALID_NAME, VALID_DUE, VALID_HOURS, priority="high")

    def test_none_priority_raises_type_error(self):
        """None as priority must raise TypeError."""
        with self.assertRaises(TypeError):
            add_task(VALID_NAME, VALID_DUE, VALID_HOURS, priority=None)


if __name__ == "__main__":
    unittest.main()
