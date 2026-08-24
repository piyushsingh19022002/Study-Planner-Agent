# src/tools/__init__.py
# Exposes the add_task tool at the package level.
#
# Usage:
#   from src.tools import add_task
#   from src.tools.task_tool import add_task   # equivalent

from src.tools.task_tool import add_task  # noqa: F401

__all__ = ["add_task"]
