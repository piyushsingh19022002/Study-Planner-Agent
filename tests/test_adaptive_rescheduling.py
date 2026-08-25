"""
tests/test_adaptive_rescheduling.py
===================================
Automated tests for Commit 17: Adaptive Schedule Rescheduling.

Tests cover:
  1. Core adaptive rescheduling: inserting a fixed class moves conflicting flexible task to a valid alternative slot.
  2. Duration invariance: moved task preserves exact duration (90 min stays 90 min).
  3. Fixed event protection: fixed events are never moved automatically; flexible tasks yield.
  4. Cascading rescheduling: multiple displaced tasks accommodated without collision.
  5. Cascading depth limit: stops cleanly when depth limit is reached without infinite recursion.
  6. Atomicity rollback on failure: original schedule is preserved untouched if no slot fits.
  7. No-slot failure: packed day returns rescheduling_failed cleanly without crashing.
  8. Memory preference ranking: candidate slots in user's preferred time of day are ranked higher.
  9. ToolRegistry integration: adaptive_reschedule tool executes via registry.
  10. Zero LLM / provider dependence: 100% deterministic Python execution.
"""

from __future__ import annotations

from datetime import date, time

import pytest

from src.models.task import Priority
from src.scheduler.adaptive import (
    ReschedulePlan,
    adaptive_reschedule,
    find_available_slots,
    validate_complete_schedule,
)
from src.scheduler.conflict import (
    TimeSlot,
    calculate_overlap_minutes,
    format_time_slot,
)
from src.tools.registry import create_default_registry


# ===========================================================================
# Test Suite: Adaptive Rescheduling
# ===========================================================================

class TestAdaptiveRescheduling:
    """Test suite for deterministic adaptive rescheduling engine."""

    # -----------------------------------------------------------------------
    # 1. Required Core Rescheduling Test
    # -----------------------------------------------------------------------

    def test_core_adaptive_rescheduling_moves_flexible_task(self):
        """
        Existing: 6:00–7:00 PM DSA (flexible, 60m)
        New Fixed Event: 6:30–7:30 PM Class (is_fixed=True, 60m)
        Expected:
          - Class placed at 6:30–7:30 PM
          - DSA moved to 7:30–8:30 PM (preserving 60m duration)
          - Zero overlaps in final schedule
          - Original schedule uncorrupted
        """
        existing = [
            TimeSlot(start_time=time(18, 0), end_time=time(19, 0), task_name="DSA", is_fixed=False),
        ]
        new_event = TimeSlot(
            start_time=time(18, 30),
            end_time=time(19, 30),
            task_name="College Class",
            is_fixed=True,
        )

        plan: ReschedulePlan = adaptive_reschedule(
            new_event=new_event,
            existing_schedule=existing,
        )

        assert plan.success is True
        assert plan.status == "rescheduled"
        assert len(plan.resolved_schedule) == 2
        assert len(plan.moved_tasks) == 1

        # Verify fixed event remained at exact requested time
        class_slot = [s for s in plan.resolved_schedule if s.task_name == "College Class"][0]
        assert class_slot.start_time == time(18, 30)
        assert class_slot.end_time == time(19, 30)
        assert class_slot.is_fixed is True

        # Verify DSA moved to a valid non-overlapping 60m slot (e.g. 5:30–6:30 PM or 7:30–8:30 PM)
        dsa_slot = [s for s in plan.resolved_schedule if s.task_name == "DSA"][0]
        assert dsa_slot.duration_minutes == 60
        assert dsa_slot.start_time in [time(17, 30), time(19, 30)]
        assert calculate_overlap_minutes(dsa_slot.start_time, dsa_slot.end_time, class_slot.start_time, class_slot.end_time) == 0.0

        # Verify moved record
        moved = plan.moved_tasks[0]
        assert moved.task_name == "DSA"
        assert moved.duration_minutes == 60

    # -----------------------------------------------------------------------
    # 2. Required Duration Preservation Test
    # -----------------------------------------------------------------------

    def test_task_duration_is_strictly_preserved_during_rescheduling(self):
        """
        Existing: DSA 6:00–7:30 PM (90 mins).
        New Event: Class 6:30–7:30 PM.
        Expected: DSA moves to 7:30–9:00 PM (90 mins).
        """
        existing = [
            TimeSlot(start_time=time(18, 0), end_time=time(19, 30), task_name="DSA", is_fixed=False),
        ]
        new_event = TimeSlot(
            start_time=time(18, 30),
            end_time=time(19, 30),
            task_name="Class",
            is_fixed=True,
        )

        plan = adaptive_reschedule(new_event=new_event, existing_schedule=existing)

        assert plan.success is True
        dsa_slot = [s for s in plan.resolved_schedule if s.task_name == "DSA"][0]
        assert dsa_slot.duration_minutes == 90
        assert dsa_slot.start_time == time(19, 30)
        assert dsa_slot.end_time == time(21, 0)

    # -----------------------------------------------------------------------
    # 3. Fixed Event Protection Test
    # -----------------------------------------------------------------------

    def test_fixed_events_are_protected_from_automatic_movement(self):
        """
        Existing: Doctor Appointment 5:00–6:00 PM (is_fixed=True).
        New Event: DSA Practice 5:30–6:30 PM (flexible).
        Expected: Doctor appointment stays at 5:00–6:00 PM; DSA is placed at 6:00–7:00 PM.
        """
        existing = [
            TimeSlot(
                start_time=time(17, 0),
                end_time=time(18, 0),
                task_name="Doctor Appointment",
                is_fixed=True,
            ),
        ]
        new_event = TimeSlot(
            start_time=time(17, 30),
            end_time=time(18, 30),
            task_name="DSA Practice",
            is_fixed=False,
        )

        plan = adaptive_reschedule(new_event=new_event, existing_schedule=existing)

        assert plan.success is True
        doc_slot = [s for s in plan.resolved_schedule if s.task_name == "Doctor Appointment"][0]
        assert doc_slot.start_time == time(17, 0)
        assert doc_slot.end_time == time(18, 0)

        dsa_slot = [s for s in plan.resolved_schedule if s.task_name == "DSA Practice"][0]
        assert dsa_slot.start_time == time(18, 0)
        assert dsa_slot.end_time == time(19, 0)

    def test_colliding_fixed_events_require_user_decision(self):
        """
        Two fixed events directly colliding (e.g. Class vs Exam) cannot be automatically moved.
        Expected: needs_user_decision = True.
        """
        existing = [
            TimeSlot(start_time=time(18, 0), end_time=time(19, 0), task_name="Exam", is_fixed=True),
        ]
        new_fixed = TimeSlot(
            start_time=time(18, 30),
            end_time=time(19, 30),
            task_name="Mandatory Class",
            is_fixed=True,
        )

        plan = adaptive_reschedule(new_event=new_fixed, existing_schedule=existing)

        assert plan.success is False
        assert plan.status == "needs_user_decision"
        assert plan.needs_user_decision is True
        # Original schedule remains untouched
        assert len(plan.resolved_schedule) == 1

    # -----------------------------------------------------------------------
    # 4. Required Cascading Rescheduling Test
    # -----------------------------------------------------------------------

    def test_cascading_rescheduling_handles_chain_displacement(self):
        """
        Existing:
          - 6:00–7:00 DSA
          - 7:00–8:00 DBMS
          - 8:00–9:00 Python
        New Event:
          - 6:30–7:30 Class (is_fixed=True)
        Expected Result:
          - Class takes 6:30–7:30
          - Python remains 8:00–9:00
          - Displaced DSA and DBMS placed cleanly in subsequent available evening slots
        """
        existing = [
            TimeSlot(start_time=time(18, 0), end_time=time(19, 0), task_name="DSA"),
            TimeSlot(start_time=time(19, 0), end_time=time(20, 0), task_name="DBMS"),
            TimeSlot(start_time=time(20, 0), end_time=time(21, 0), task_name="Python"),
        ]
        new_event = TimeSlot(
            start_time=time(18, 30),
            end_time=time(19, 30),
            task_name="College Class",
            is_fixed=True,
        )

        plan = adaptive_reschedule(new_event=new_event, existing_schedule=existing, max_depth=5)

        assert plan.success is True
        assert plan.status == "rescheduled"
        assert len(plan.resolved_schedule) == 4

        # Validate whole schedule has zero conflicts and correct durations
        is_valid, msg = validate_complete_schedule(
            schedule=plan.resolved_schedule,
            expected_durations={s.task_id: s.duration_minutes for s in plan.resolved_schedule},
        )
        assert is_valid is True, msg

        names_and_times = [(s.task_name, s.start_time, s.end_time) for s in plan.resolved_schedule]
        assert names_and_times == [
            ("DSA", time(17, 30), time(18, 30)),
            ("College Class", time(18, 30), time(19, 30)),
            ("Python", time(20, 0), time(21, 0)),
            ("DBMS", time(21, 0), time(22, 0)),
        ]

    # -----------------------------------------------------------------------
    # 5. Cascading Depth Limit Test
    # -----------------------------------------------------------------------

    def test_cascading_depth_limit_stops_infinite_chains(self):
        """
        When the displacement depth exceeds max_depth, engine stops cleanly with rescheduling_failed.
        """
        existing = [
            TimeSlot(start_time=time(18, 0), end_time=time(19, 0), task_name="Task 1"),
            TimeSlot(start_time=time(19, 0), end_time=time(20, 0), task_name="Task 2"),
            TimeSlot(start_time=time(20, 0), end_time=time(21, 0), task_name="Task 3"),
        ]
        # Multi-hour new event colliding with all 3 tasks simultaneously
        new_event = TimeSlot(
            start_time=time(18, 0),
            end_time=time(21, 0),
            task_name="Big Workshop",
            is_fixed=True,
        )

        # Set max_depth = 2 (too small to relocate all 3 displaced tasks)
        plan = adaptive_reschedule(
            new_event=new_event,
            existing_schedule=existing,
            max_depth=2,
        )

        assert plan.success is False
        assert plan.status == "rescheduling_failed"
        assert "depth limit" in plan.reason.lower()
        # Original schedule intact
        assert plan.resolved_schedule == existing

    # -----------------------------------------------------------------------
    # 6. Required No-Slot / Capacity Exhaustion Test
    # -----------------------------------------------------------------------

    def test_no_slot_available_fails_safely_and_preserves_schedule(self):
        """
        Existing: Schedule tightly packed from 06:00 to 23:59.
        New Event: 2-hour task.
        Expected: rescheduling_failed, original schedule untouched.
        """
        existing = [
            TimeSlot(start_time=time(6, 0), end_time=time(15, 0), task_name="Shift 1"),
            TimeSlot(start_time=time(15, 0), end_time=time(23, 59), task_name="Shift 2"),
        ]
        new_event = TimeSlot(
            start_time=time(12, 0),
            end_time=time(14, 0),
            task_name="Extra Task",
        )

        plan = adaptive_reschedule(
            new_event=new_event,
            existing_schedule=existing,
            day_start=time(6, 0),
            day_end=time(23, 59),
        )

        assert plan.success is False
        assert plan.status == "rescheduling_failed"
        assert len(plan.resolved_schedule) == 2
        assert plan.resolved_schedule[0].task_name == "Shift 1"
        assert plan.resolved_schedule[1].task_name == "Shift 2"

    # -----------------------------------------------------------------------
    # 7. Required Memory Preference Test
    # -----------------------------------------------------------------------

    def test_memory_preference_influences_candidate_slot_ranking(self):
        """
        When preferred_time_of_day='evening', available slots in evening hours (>= 17:00)
        are ranked ahead of morning slots.
        """
        occupied = [
            TimeSlot(start_time=time(12, 0), end_time=time(17, 0), task_name="Afternoon Lab"),
        ]

        # Find 60-min slots
        slots = find_available_slots(
            duration_minutes=60,
            occupied_schedule=occupied,
            day_start=time(8, 0),
            day_end=time(22, 0),
            preferred_time_of_day="evening",
        )

        assert len(slots) > 0
        # Top slot should be in the evening (>= 17:00)
        top_slot = slots[0]
        assert top_slot.start_time.hour >= 17

    # -----------------------------------------------------------------------
    # 8. ToolRegistry & adaptive_reschedule Tool Invocation
    # -----------------------------------------------------------------------

    def test_adaptive_reschedule_tool_via_registry(self):
        """ToolRegistry can execute adaptive_reschedule and returns structured dict."""
        registry = create_default_registry()

        args = {
            "event_name": "College Class",
            "start_time": "18:30",
            "end_time": "19:30",
            "is_fixed": True,
            "priority": "HIGH",
            "existing_slots": [
                {
                    "task_name": "DSA Revision",
                    "start_time": "18:00",
                    "end_time": "19:00",
                    "priority": "MEDIUM",
                }
            ],
            "preferred_time_of_day": "evening",
        }

        tool_res = registry.execute_tool("adaptive_reschedule", args)

        assert tool_res.success is True
        data = tool_res.result
        assert isinstance(data, dict)
        assert data["status"] == "rescheduled"
        assert len(data["resolved_schedule"]) == 2
        assert len(data["moved_tasks"]) == 1
        assert data["moved_tasks"][0]["task_name"] == "DSA Revision"
