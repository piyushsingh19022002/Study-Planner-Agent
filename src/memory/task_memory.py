"""
src/memory/task_memory.py
=========================
In-memory storage for Task objects.

This module provides a single class:

    TaskMemory

TaskMemory holds all Task objects in a Python dictionary for the lifetime
of the running program.  It is the system's task store — the one place
that knows what tasks currently exist.

What this module does
---------------------
- add(task)        Store a new Task.
- get(task_id)     Retrieve one Task by its unique ID.
- get_all()        Return every stored Task in insertion order.
- update(task)     Replace a stored Task with an updated version.
- delete(task_id)  Remove a Task permanently.

What this module does NOT do
-----------------------------
- It does NOT create tasks (that is add_task()'s job).
- It does NOT calculate schedules (that is the scheduler's job).
- It does NOT persist data to disk or a database.
- It does NOT call any LLM or external API.
- It does NOT make any decisions — it only stores and retrieves.
"""

from __future__ import annotations

from typing import Optional

from src.models.task import Task


# ---------------------------------------------------------------------------
# Custom exception
# ---------------------------------------------------------------------------

class TaskNotFoundError(KeyError):
    """
    Raised when a task ID is requested but does not exist in TaskMemory.

    Using a dedicated exception (instead of a plain KeyError) makes it
    easy for callers to catch memory-specific errors without accidentally
    catching unrelated KeyErrors elsewhere.

    Example
    -------
    >>> try:
    ...     memory.get("nonexistent-id")
    ... except TaskNotFoundError as e:
    ...     print(e)
    "Task with id 'nonexistent-id' not found."
    """


# ---------------------------------------------------------------------------
# TaskMemory
# ---------------------------------------------------------------------------

class TaskMemory:
    """
    In-memory store for Task objects.

    Internally uses a plain Python dict keyed by task.id.
    dict preserves insertion order in Python 3.7+, so get_all()
    always returns tasks in the order they were added.

    No data survives after the program exits — persistence is a
    responsibility for a future storage layer.

    Example
    -------
    >>> memory = TaskMemory()
    >>> task = add_task("DBMS Exam revision", date(2026, 8, 28), 6.0)
    >>> memory.add(task)
    >>> memory.get(task.id).name
    'DBMS Exam revision'
    """

    def __init__(self) -> None:
        # Internal storage: {task.id: Task}
        # Using a leading underscore signals that callers should not access
        # this dict directly — they should use the public methods instead.
        self._tasks: dict[str, Task] = {}

    # ── Write operations ──────────────────────────────────────────────────────

    def add(self, task: Task) -> None:
        """
        Store a Task in memory.

        Parameters
        ----------
        task : Task
            The Task object to store.  Must have a unique ``id``.

        Raises
        ------
        TypeError
            If ``task`` is not a Task instance.
        ValueError
            If a Task with the same ``id`` already exists in memory.
            (This protects against accidental duplicate IDs.)

        Example
        -------
        >>> memory = TaskMemory()
        >>> task = add_task("OS Assignment", date(2026, 9, 1), 3.0)
        >>> memory.add(task)
        """
        if not isinstance(task, Task):
            raise TypeError(
                f"'task' must be a Task instance, got {type(task).__name__!r}."
            )

        if task.id in self._tasks:
            raise ValueError(
                f"A task with id '{task.id}' already exists in memory. "
                "Each task must have a unique ID."
            )

        self._tasks[task.id] = task

    def update(self, task: Task) -> None:
        """
        Replace an existing Task with an updated version.

        The task identified by ``task.id`` must already be in memory.
        Use this after changing a Task's status, priority, or any other field.

        Parameters
        ----------
        task : Task
            The updated Task object.  Its ``id`` must match an existing entry.

        Raises
        ------
        TypeError
            If ``task`` is not a Task instance.
        TaskNotFoundError
            If no task with ``task.id`` exists in memory.

        Example
        -------
        >>> from src.models.task import Status
        >>> task.status = Status.IN_PROGRESS
        >>> memory.update(task)
        """
        if not isinstance(task, Task):
            raise TypeError(
                f"'task' must be a Task instance, got {type(task).__name__!r}."
            )

        if task.id not in self._tasks:
            raise TaskNotFoundError(
                f"Task with id '{task.id}' not found. "
                "Cannot update a task that has not been added to memory."
            )

        self._tasks[task.id] = task

    def delete(self, task_id: str) -> None:
        """
        Remove a Task from memory permanently.

        Parameters
        ----------
        task_id : str
            The unique ID of the task to remove.

        Raises
        ------
        TaskNotFoundError
            If no task with ``task_id`` exists in memory.

        Example
        -------
        >>> memory.delete(task.id)
        """
        if task_id not in self._tasks:
            raise TaskNotFoundError(
                f"Task with id '{task_id}' not found. "
                "Cannot delete a task that does not exist in memory."
            )

        del self._tasks[task_id]

    # ── Read operations ───────────────────────────────────────────────────────

    def get(self, task_id: str) -> Task:
        """
        Retrieve a single Task by its unique ID.

        Parameters
        ----------
        task_id : str
            The unique ID of the task to retrieve.

        Returns
        -------
        Task
            The Task object with the given ``task_id``.

        Raises
        ------
        TaskNotFoundError
            If no task with ``task_id`` exists in memory.

        Example
        -------
        >>> task = memory.get("f47ac10b-58cc-4372-a567-0e02b2c3d479")
        >>> print(task.name)
        'DBMS Exam revision'
        """
        if task_id not in self._tasks:
            raise TaskNotFoundError(
                f"Task with id '{task_id}' not found."
            )

        return self._tasks[task_id]

    def get_all(self) -> list[Task]:
        """
        Return all stored tasks in insertion order.

        Returns a new list each time — callers cannot accidentally modify
        the internal storage by mutating the returned list.

        Returns
        -------
        list[Task]
            All tasks currently in memory, in the order they were added.
            Returns an empty list when no tasks have been added.

        Example
        -------
        >>> tasks = memory.get_all()
        >>> for task in tasks:
        ...     print(task)
        """
        # Return a copy of the values — not the dict itself.
        # This prevents callers from bypassing add/update/delete methods.
        return list(self._tasks.values())

    # ── Utility ───────────────────────────────────────────────────────────────

    def __len__(self) -> int:
        """Return the number of tasks currently in memory."""
        return len(self._tasks)

    def __contains__(self, task_id: str) -> bool:
        """
        Support the ``in`` operator: ``task.id in memory``.

        Example
        -------
        >>> if task.id in memory:
        ...     print("task exists")
        """
        return task_id in self._tasks

    def __repr__(self) -> str:
        """Developer-friendly representation."""
        return f"TaskMemory(count={len(self._tasks)})"
