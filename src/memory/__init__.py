# src/memory/__init__.py
# Exposes the TaskMemory class and its TaskNotFoundError at the package level.
#
# Usage:
#   from src.memory import TaskMemory, TaskNotFoundError
#   from src.memory.task_memory import TaskMemory, TaskNotFoundError  # equivalent

from src.memory.task_memory import TaskMemory, TaskNotFoundError  # noqa: F401

__all__ = ["TaskMemory", "TaskNotFoundError"]
