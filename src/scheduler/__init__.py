# src/scheduler/__init__.py
# Exposes the scheduler's public API at the package level.

from src.scheduler.adaptive import (
    RescheduledTask,
    ReschedulePlan,
    adaptive_reschedule,
    find_available_slots,
    validate_complete_schedule,
)
from src.scheduler.conflict import (
    ConflictDetail,
    ConflictResult,
    ResolutionOption,
    ResolutionResult,
    TimeSlot,
    calculate_overlap_minutes,
    detect_conflicts,
    generate_resolution_options,
    parse_time,
    resolve_schedule_conflict,
)
from src.scheduler.scheduler import (
    ScheduleResult,
    StudySession,
    build_schedule,
)

__all__ = [
    "StudySession",
    "ScheduleResult",
    "build_schedule",
    "TimeSlot",
    "ConflictDetail",
    "ConflictResult",
    "ResolutionOption",
    "ResolutionResult",
    "calculate_overlap_minutes",
    "detect_conflicts",
    "generate_resolution_options",
    "parse_time",
    "resolve_schedule_conflict",
    "RescheduledTask",
    "ReschedulePlan",
    "adaptive_reschedule",
    "find_available_slots",
    "validate_complete_schedule",
]
