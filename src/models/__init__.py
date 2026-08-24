# src/models/__init__.py
# Exposes the Task data model and its enums at the package level.
#
# Usage:
#   from src.models import Task, Priority, Status
#   from src.models.task import Task, Priority, Status   # equivalent

from src.models.task import Priority, Status, Task  # noqa: F401

__all__ = ["Task", "Priority", "Status"]
