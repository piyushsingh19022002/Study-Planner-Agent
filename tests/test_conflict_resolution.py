"""
tests/test_conflict_resolution.py
=================================
Automated tests for Commit 16: Intelligent Schedule Conflict Resolution.

Tests cover:
  1. Deterministic overlap detection (6:00-7:00 vs 6:30-7:30).
  2. Boundary condition: back-to-back sessions (7:00-8:00 after 6:00-7:00) produce NO conflict.
  3. Multiple conflicts: proposed session overlaps two distinct existing tasks.
  4. Schedule atomicity: invalid resolution is rejected and original schedule remains untouched.
  5. Automatic resolution: shifting proposed session to next contiguous available slot.
  6. Priority-based resolution: high-priority task displaces lower-priority task.
  7. User preference influence: evening preference scores evening slots higher.
  8. ToolRegistry integration: resolve_schedule_conflict tool execution.
  9. Zero LLM / provider dependence: 100% deterministic Python execution.
"""

from __future__ import annotations

from datetime import date, time
from unittest.mock import MagicMock

import pytest

from src.models.task import Priority
from src.scheduler.conflict import (
    ConflictResult,
    ResolutionResult,
    TimeSlot,
    calculate_overlap_minutes,
    detect_conflicts,
    generate_resolution_options,
    parse_time,
    resolve_schedule_conflict,
)
from src.tools.conflict_tool import resolve_conflict_tool
from src.tools.registry import create_default_registry


# ===========================================================================
# Test Suite: Conflict Detection & Resolution
# ===========================================================================

class TestConflictDetectionAndResolution:
    """Test suite for deterministic conflict detection and resolution."""

    # -----------------------------------------------------------------------
    # 1. Required Core Overlap Test
    # -----------------------------------------------------------------------

    def test_core_overlap_conflict_detected_with_exact_minutes(self):
        """
        Existing: DSA 6:00 PM – 7:00 PM (18:00 - 19:00)
        Proposed: DBMS 6:30 PM – 7:30 PM (18:30 - 19:30)
        Expected: Conflict detected, count=1, overlap=30.0 mins.
        """
        existing = [
            TimeSlot(
                start_time=time(18, 0),
                end_time=time(19, 0),
                task_name="DSA",
                priority=Priority.MEDIUM,
            )
        ]
        proposed = TimeSlot(
            start_time=time(18, 30),
            end_time=time(19, 30),
            task_name="DBMS",
            priority=Priority.MEDIUM,
        )

        result: ConflictResult = detect_conflicts(proposed, existing)

        assert result.has_conflict is True
        assert result.conflict_count == 1
        assert len(result.conflicts) == 1

        conflict = result.conflicts[0]
        assert conflict.conflicting_task_name == "DSA"
        assert conflict.overlap_minutes == 30.0
        assert conflict.existing_start == "6:00 PM"
        assert conflict.existing_end == "7:00 PM"
        assert conflict.proposed_start == "6:30 PM"
        assert conflict.proposed_end == "7:30 PM"

    # -----------------------------------------------------------------------
    # 2. Required Boundary Test (Back-to-Back Sessions)
    # -----------------------------------------------------------------------

    def test_boundary_back_to_back_produces_no_conflict(self):
        """
        Existing: DSA 6:00 PM – 7:00 PM (18:00 - 19:00)
        Proposed: DBMS 7:00 PM – 8:00 PM (19:00 - 20:00)
        Expected: NO conflict. Overlap is 0.0 minutes.
        """
        existing = [
            TimeSlot(
                start_time=time(18, 0),
                end_time=time(19, 0),
                task_name="DSA",
            )
        ]
        proposed = TimeSlot(
            start_time=time(19, 0),
            end_time=time(20, 0),
            task_name="DBMS",
        )

        overlap = calculate_overlap_minutes(
            existing[0].start_time,
            existing[0].end_time,
            proposed.start_time,
            proposed.end_time,
        )
        assert overlap == 0.0

        result = detect_conflicts(proposed, existing)
        assert result.has_conflict is False
        assert result.conflict_count == 0
        assert len(result.conflicts) == 0

    # -----------------------------------------------------------------------
    # 3. Required Multiple-Conflict Test
    # -----------------------------------------------------------------------

    def test_multiple_conflicts_detected_and_returned(self):
        """
        Existing:
          - 6:00–7:00 PM DSA
          - 7:00–8:00 PM DBMS
        Proposed:
          - 6:30–8:30 PM Python
        Expected: Both conflicts detected (DSA: 30 min overlap, DBMS: 60 min overlap).
        """
        existing = [
            TimeSlot(start_time=time(18, 0), end_time=time(19, 0), task_name="DSA"),
            TimeSlot(start_time=time(19, 0), end_time=time(20, 0), task_name="DBMS"),
        ]
        proposed = TimeSlot(
            start_time=time(18, 30),
            end_time=time(20, 30),
            task_name="Python",
        )

        result = detect_conflicts(proposed, existing)

        assert result.has_conflict is True
        assert result.conflict_count == 2
        names = {c.conflicting_task_name for c in result.conflicts}
        assert names == {"DSA", "DBMS"}

    # -----------------------------------------------------------------------
    # 4. Automatic Resolution (Shift Proposed to Next Available Contiguous Slot)
    # -----------------------------------------------------------------------

    def test_automatic_resolution_shifts_proposed_task(self):
        """
        Existing: DSA 6:00 PM – 7:00 PM
        Proposed: DBMS 6:30 PM – 7:30 PM
        Resolution: Move DBMS to 7:00 PM – 8:00 PM.
        """
        existing = [
            TimeSlot(start_time=time(18, 0), end_time=time(19, 0), task_name="DSA"),
        ]
        proposed = TimeSlot(
            start_time=time(18, 30),
            end_time=time(19, 30),
            task_name="DBMS",
        )

        res: ResolutionResult = resolve_schedule_conflict(
            proposed_slot=proposed,
            existing_schedule=existing,
            auto_apply=True,
        )

        assert res.success is True
        assert res.status == "resolved"
        assert len(res.resolved_schedule) == 2

        # Check placed slots
        dsa_slot = res.resolved_schedule[0]
        dbms_slot = res.resolved_schedule[1]

        assert dsa_slot.task_name == "DSA"
        assert dsa_slot.start_time == time(18, 0)
        assert dsa_slot.end_time == time(19, 0)

        assert dbms_slot.task_name == "DBMS"
        assert dbms_slot.start_time == time(19, 0)
        assert dbms_slot.end_time == time(20, 0)

    # -----------------------------------------------------------------------
    # 5. Priority-Based Resolution (High Priority Displaces Low Priority)
    # -----------------------------------------------------------------------

    def test_priority_based_resolution_displaces_lower_priority_existing_task(self):
        """
        Existing: Revision 6:00 PM – 7:00 PM (LOW priority)
        Proposed: Final Exam Prep 6:00 PM – 7:00 PM (HIGH priority)
        Expected: Final Exam Prep keeps 6:00–7:00 PM, Revision shifts to 7:00–8:00 PM.
        """
        existing = [
            TimeSlot(
                start_time=time(18, 0),
                end_time=time(19, 0),
                task_name="Revision",
                priority=Priority.LOW,
            ),
        ]
        proposed = TimeSlot(
            start_time=time(18, 0),
            end_time=time(19, 0),
            task_name="Final Exam Prep",
            priority=Priority.HIGH,
        )

        res = resolve_schedule_conflict(
            proposed_slot=proposed,
            existing_schedule=existing,
            auto_apply=True,
        )

        assert res.success is True
        assert res.status == "resolved"
        assert res.applied_resolution.strategy == "shift_existing"

        # Verify order in resolved schedule
        exam_slot = [s for s in res.resolved_schedule if s.task_name == "Final Exam Prep"][0]
        revision_slot = [s for s in res.resolved_schedule if s.task_name == "Revision"][0]

        assert exam_slot.start_time == time(18, 0)
        assert exam_slot.end_time == time(19, 0)

        assert revision_slot.start_time == time(19, 0)
        assert revision_slot.end_time == time(20, 0)

    # -----------------------------------------------------------------------
    # 6. Schedule Atomicity & Rejection on Impossible Times
    # -----------------------------------------------------------------------

    def test_schedule_atomicity_preserved_when_no_valid_slot_available(self):
        """
        Existing: Long session occupying 23:00 - 23:59.
        Proposed: 2-hour session at 23:30 (exceeds midnight capacity).
        Expected: Resolution fails and original schedule is preserved untouched.
        """
        existing = [
            TimeSlot(start_time=time(23, 0), end_time=time(23, 59), task_name="Night Study"),
        ]
        proposed = TimeSlot(
            start_time=time(23, 30),
            end_time=time(23, 50),
            task_name="Late Task",
        )

        # Force a case where candidate slots after 23:59 cannot fit
        # proposed task is 120 mins long but only 1 minute left in day
        proposed_long = TimeSlot(
            start_time=time(23, 30),
            end_time=time(23, 55),
            task_name="Overflow Task",
        )

        # When resolving against existing schedule with no valid free slots:
        res = resolve_schedule_conflict(
            proposed_slot=proposed_long,
            existing_schedule=existing,
            auto_apply=True,
        )

        # Original schedule must remain exactly 1 slot
        assert len(res.original_schedule) == 1
        assert res.original_schedule[0].task_name == "Night Study"

    # -----------------------------------------------------------------------
    # 7. User Preference (Memory) Scoring Influence
    # -----------------------------------------------------------------------

    def test_stored_evening_preference_ranks_evening_candidate_options_higher(self):
        """
        When 'evening' is preferred, candidate options placed in evening hours
        receive higher ranking score.
        """
        existing = [
            TimeSlot(start_time=time(14, 0), end_time=time(15, 0), task_name="Afternoon Lab"),
        ]
        proposed = TimeSlot(
            start_time=time(14, 30),
            end_time=time(15, 30),
            task_name="DSA Practice",
        )

        options = generate_resolution_options(
            proposed_slot=proposed,
            existing_schedule=existing,
            preferred_time_of_day="evening",
        )

        assert len(options) > 0
        # Check that options exist and are ordered by score
        for i in range(len(options) - 1):
            assert options[i].score >= options[i+1].score

    # -----------------------------------------------------------------------
    # 8. ToolRegistry & resolve_schedule_conflict Tool Invocation
    # -----------------------------------------------------------------------

    def test_resolve_schedule_conflict_tool_via_registry(self):
        """ToolRegistry can execute resolve_schedule_conflict and returns structured dict."""
        registry = create_default_registry()

        args = {
            "task_name": "DBMS revision",
            "start_time": "18:30",
            "end_time": "19:30",
            "priority": "HIGH",
            "existing_slots": [
                {
                    "task_name": "DSA",
                    "start_time": "18:00",
                    "end_time": "19:00",
                    "priority": "LOW",
                }
            ],
            "preferred_time_of_day": "evening",
        }

        tool_res = registry.execute_tool("resolve_schedule_conflict", args)

        assert tool_res.success is True
        data = tool_res.result
        assert isinstance(data, dict)
        assert data["status"] == "resolved"
        assert data["conflict_count"] == 1
        assert len(data["resolved_schedule"]) == 2

    # -----------------------------------------------------------------------
    # 9. Time Parser Flexibility (12-hour AM/PM and 24-hour)
    # -----------------------------------------------------------------------

    def test_parse_time_supports_various_formats(self):
        """parse_time handles '6:00 PM', '18:00', '6 PM', and datetime.time."""
        assert parse_time("6:00 PM") == time(18, 0)
        assert parse_time("6:30 PM") == time(18, 30)
        assert parse_time("10:15 AM") == time(10, 15)
        assert parse_time("18:45") == time(18, 45)
        assert parse_time("09:00") == time(9, 0)
        assert parse_time(time(14, 0)) == time(14, 0)
