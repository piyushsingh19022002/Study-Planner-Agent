# src/scheduler/__init__.py
# Exposes the scheduler's public API at the package level.
#
# Usage:
#   from src.scheduler import build_schedule, ScheduleResult, StudySession
#   from src.scheduler.scheduler import build_schedule  # equivalent

from src.scheduler.scheduler import (  # noqa: F401
    StudySession,
    ScheduleResult,
    build_schedule,
)

__all__ = ["StudySession", "ScheduleResult", "build_schedule"]
