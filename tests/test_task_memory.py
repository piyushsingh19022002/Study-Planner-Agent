"""
tests/test_task_memory.py
=========================
Tests for TaskMemory (src/memory/task_memory.py).

What we are testing
-------------------
- add()       : stores a task; rejects duplicates; rejects non-Task objects
- get()       : retrieves a task by ID; raises TaskNotFoundError for missing IDs
- get_all()   : returns all tasks in insertion order; returns a list copy
- update()    : replaces an existing task; rejects missing IDs
- delete()    : removes a task; raises TaskNotFoundError for missing IDs
- __len__     : correct count of stored tasks
- __contains__: 'in' operator works correctly
- Integration : add_task() + TaskMemory working together end-to-end

We use only Python's built-in unittest module — no extra dependencies.
"""

import unittest
from datetime import date

from src.memory.task_memory import TaskMemory, TaskNotFoundError
from src.models.task import Priority, Status, Task
from src.tools.task_tool import add_task


# ---------------------------------------------------------------------------
# Shared helpers
# ---------------------------------------------------------------------------

def make_task(
    name: str = "DBMS Exam revision",
    due: date = date(2026, 8, 28),
    hours: float = 6.0,
    priority: Priority = Priority.MEDIUM,
) -> Task:
    """Convenience wrapper — creates a Task via add_task() with minimal typing."""
    return add_task(name=name, due=due, estimated_hours=hours, priority=priority)


# ---------------------------------------------------------------------------
# add()
# ---------------------------------------------------------------------------

class TestTaskMemoryAdd(unittest.TestCase):
    """TaskMemory.add() should store tasks and enforce constraints."""

    def setUp(self) -> None:
        self.memory = TaskMemory()
        self.task = make_task()

    def test_add_increases_count(self):
        """After add(), len(memory) should be 1."""
        self.memory.add(self.task)
        self.assertEqual(len(self.memory), 1)

    def test_added_task_is_retrievable(self):
        """A task added to memory must be retrievable by its ID."""
        self.memory.add(self.task)
        retrieved = self.memory.get(self.task.id)
        self.assertEqual(retrieved.id, self.task.id)

    def test_add_multiple_tasks(self):
        """Adding three tasks should result in three stored tasks."""
        self.memory.add(make_task("Task A", hours=1.0))
        self.memory.add(make_task("Task B", hours=2.0))
        self.memory.add(make_task("Task C", hours=3.0))
        self.assertEqual(len(self.memory), 3)

    def test_duplicate_id_raises_value_error(self):
        """Adding the same task twice (same id) must raise ValueError."""
        self.memory.add(self.task)
        with self.assertRaises(ValueError):
            self.memory.add(self.task)

    def test_non_task_object_raises_type_error(self):
        """Passing a plain dict instead of a Task must raise TypeError."""
        with self.assertRaises(TypeError):
            self.memory.add({"name": "Fake Task"})

    def test_none_raises_type_error(self):
        """Passing None must raise TypeError."""
        with self.assertRaises(TypeError):
            self.memory.add(None)


# ---------------------------------------------------------------------------
# get()
# ---------------------------------------------------------------------------

class TestTaskMemoryGet(unittest.TestCase):
    """TaskMemory.get() should return the correct task or raise."""

    def setUp(self) -> None:
        self.memory = TaskMemory()
        self.task = make_task("DBMS Exam revision")
        self.memory.add(self.task)

    def test_get_returns_correct_task(self):
        """get() with a valid ID must return the exact same task."""
        retrieved = self.memory.get(self.task.id)
        self.assertEqual(retrieved.id, self.task.id)
        self.assertEqual(retrieved.name, self.task.name)

    def test_get_missing_id_raises_task_not_found(self):
        """get() with an unknown ID must raise TaskNotFoundError."""
        with self.assertRaises(TaskNotFoundError):
            self.memory.get("nonexistent-id-xyz")

    def test_get_after_delete_raises_task_not_found(self):
        """After deleting a task, get() must raise TaskNotFoundError."""
        self.memory.delete(self.task.id)
        with self.assertRaises(TaskNotFoundError):
            self.memory.get(self.task.id)


# ---------------------------------------------------------------------------
# get_all()
# ---------------------------------------------------------------------------

class TestTaskMemoryGetAll(unittest.TestCase):
    """TaskMemory.get_all() should return tasks in insertion order."""

    def setUp(self) -> None:
        self.memory = TaskMemory()

    def test_get_all_empty_returns_empty_list(self):
        """get_all() on a fresh memory must return an empty list."""
        self.assertEqual(self.memory.get_all(), [])

    def test_get_all_returns_all_tasks(self):
        """get_all() must return the same number of tasks that were added."""
        task_a = make_task("Task A", hours=1.0)
        task_b = make_task("Task B", hours=2.0)
        task_c = make_task("Task C", hours=3.0)
        self.memory.add(task_a)
        self.memory.add(task_b)
        self.memory.add(task_c)
        self.assertEqual(len(self.memory.get_all()), 3)

    def test_get_all_preserves_insertion_order(self):
        """Tasks must be returned in the order they were added."""
        task_a = make_task("Task A", hours=1.0)
        task_b = make_task("Task B", hours=2.0)
        task_c = make_task("Task C", hours=3.0)
        self.memory.add(task_a)
        self.memory.add(task_b)
        self.memory.add(task_c)
        names = [t.name for t in self.memory.get_all()]
        self.assertEqual(names, ["Task A", "Task B", "Task C"])

    def test_get_all_returns_list_copy(self):
        """Mutating the returned list must not affect internal memory."""
        task = make_task()
        self.memory.add(task)
        all_tasks = self.memory.get_all()
        all_tasks.clear()                       # mutate the returned list
        self.assertEqual(len(self.memory), 1)  # internal storage untouched


# ---------------------------------------------------------------------------
# update()
# ---------------------------------------------------------------------------

class TestTaskMemoryUpdate(unittest.TestCase):
    """TaskMemory.update() should replace a stored task."""

    def setUp(self) -> None:
        self.memory = TaskMemory()
        self.task = make_task("DBMS Exam revision")
        self.memory.add(self.task)

    def test_update_changes_status(self):
        """After updating status to IN_PROGRESS, get() must reflect the change."""
        self.task.status = Status.IN_PROGRESS
        self.memory.update(self.task)
        retrieved = self.memory.get(self.task.id)
        self.assertEqual(retrieved.status, Status.IN_PROGRESS)

    def test_update_changes_priority(self):
        """After updating priority to HIGH, get() must reflect the change."""
        self.task.priority = Priority.HIGH
        self.memory.update(self.task)
        retrieved = self.memory.get(self.task.id)
        self.assertEqual(retrieved.priority, Priority.HIGH)

    def test_update_missing_task_raises_task_not_found(self):
        """update() with an ID not in memory must raise TaskNotFoundError."""
        alien_task = make_task("Unknown Task", hours=1.0)
        with self.assertRaises(TaskNotFoundError):
            self.memory.update(alien_task)

    def test_update_non_task_raises_type_error(self):
        """Passing a non-Task object to update() must raise TypeError."""
        with self.assertRaises(TypeError):
            self.memory.update("not-a-task")

    def test_update_does_not_change_count(self):
        """Updating a task must not change the total count."""
        self.task.status = Status.COMPLETED
        self.memory.update(self.task)
        self.assertEqual(len(self.memory), 1)


# ---------------------------------------------------------------------------
# delete()
# ---------------------------------------------------------------------------

class TestTaskMemoryDelete(unittest.TestCase):
    """TaskMemory.delete() should remove tasks."""

    def setUp(self) -> None:
        self.memory = TaskMemory()
        self.task = make_task("DBMS Exam revision")
        self.memory.add(self.task)

    def test_delete_reduces_count(self):
        """After deleting the only task, len(memory) must be 0."""
        self.memory.delete(self.task.id)
        self.assertEqual(len(self.memory), 0)

    def test_deleted_task_not_in_memory(self):
        """After delete(), the task ID must not be found."""
        self.memory.delete(self.task.id)
        self.assertFalse(self.task.id in self.memory)

    def test_delete_missing_id_raises_task_not_found(self):
        """delete() with an unknown ID must raise TaskNotFoundError."""
        with self.assertRaises(TaskNotFoundError):
            self.memory.delete("nonexistent-id-xyz")

    def test_delete_one_leaves_others(self):
        """Deleting one task must not affect the remaining tasks."""
        task_b = make_task("OS Lab", hours=2.0)
        self.memory.add(task_b)
        self.memory.delete(self.task.id)
        self.assertEqual(len(self.memory), 1)
        self.assertEqual(self.memory.get(task_b.id).name, "OS Lab")


# ---------------------------------------------------------------------------
# Utility: __len__ and __contains__
# ---------------------------------------------------------------------------

class TestTaskMemoryUtility(unittest.TestCase):
    """Test __len__ and __contains__ helpers."""

    def setUp(self) -> None:
        self.memory = TaskMemory()
        self.task = make_task()
        self.memory.add(self.task)

    def test_len_reflects_count(self):
        """len(memory) must equal the number of tasks stored."""
        self.assertEqual(len(self.memory), 1)

    def test_contains_true_for_existing_id(self):
        """task.id in memory must be True after add()."""
        self.assertIn(self.task.id, self.memory)

    def test_contains_false_for_missing_id(self):
        """'nonexistent' in memory must be False."""
        self.assertNotIn("nonexistent-id", self.memory)

    def test_repr_shows_count(self):
        """repr(memory) must include the task count."""
        self.assertIn("1", repr(self.memory))


# ---------------------------------------------------------------------------
# Integration: add_task() + TaskMemory working together
# ---------------------------------------------------------------------------

class TestAddTaskAndMemoryIntegration(unittest.TestCase):
    """
    Verify that the full create-store-retrieve cycle works correctly.

    This is an integration test — it exercises both add_task() (the tool
    layer) and TaskMemory (the memory layer) in combination, matching the
    intended usage pattern of the application.
    """

    def setUp(self) -> None:
        self.memory = TaskMemory()

    def test_create_then_store_then_retrieve(self):
        """Task created by add_task() can be stored in and retrieved from memory."""
        task = add_task(
            name="DBMS Exam revision",
            due=date(2026, 8, 28),
            estimated_hours=6.0,
            priority=Priority.HIGH,
        )
        self.memory.add(task)
        retrieved = self.memory.get(task.id)
        self.assertEqual(retrieved.name, "DBMS Exam revision")
        self.assertEqual(retrieved.priority, Priority.HIGH)
        self.assertEqual(retrieved.status, Status.PENDING)

    def test_full_lifecycle(self):
        """
        Full task lifecycle: create → store → update status → retrieve → delete.
        """
        # 1. Create
        task = add_task("OS Assignment", date(2026, 9, 5), 3.0)

        # 2. Store
        self.memory.add(task)
        self.assertEqual(len(self.memory), 1)

        # 3. Update
        task.status = Status.IN_PROGRESS
        self.memory.update(task)
        self.assertEqual(self.memory.get(task.id).status, Status.IN_PROGRESS)

        # 4. Complete
        task.status = Status.COMPLETED
        self.memory.update(task)
        self.assertTrue(self.memory.get(task.id).is_completed)

        # 5. Delete
        self.memory.delete(task.id)
        self.assertEqual(len(self.memory), 0)

    def test_multiple_tasks_independent(self):
        """Two tasks from add_task() must have different IDs and be stored independently."""
        task_a = add_task("DBMS Exam", date(2026, 8, 28), 6.0)
        task_b = add_task("OS Lab", date(2026, 9, 1), 2.0)
        self.memory.add(task_a)
        self.memory.add(task_b)

        self.assertNotEqual(task_a.id, task_b.id)
        self.assertEqual(len(self.memory), 2)
        self.assertEqual(self.memory.get(task_a.id).name, "DBMS Exam")
        self.assertEqual(self.memory.get(task_b.id).name, "OS Lab")


if __name__ == "__main__":
    unittest.main()
