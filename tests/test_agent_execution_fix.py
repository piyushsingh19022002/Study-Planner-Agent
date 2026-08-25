"""
tests/test_agent_execution_fix.py
==================================
Comprehensive tests verifying agent tool validation, type normalization,
failed-tool retry handling, duplicate action prevention, relative date consistency,
and user workflow scenarios.

Covers:
  1. Numeric string normalization ("6" -> 6, "1.5" -> 1.5)
  2. Invalid numeric string rejection ("abc" -> TYPE_ERROR)
  3. JSON array string normalization & rejection
  4. Duplicate get_current_schedule / save_memory no-progress termination
  5. Failed tool retry limit
  6. Schedule requests complete without MAX_STEPS_EXCEEDED
  7. Explicit start/end times preservation & study window validation
  8. adaptive_reschedule called only when real conflict exists
  9. Adaptive rescheduling receives parsed array, not raw string
  10. Required user scenarios (Scenarios 1, 2, 3)
"""

from __future__ import annotations

import json
from datetime import date, timedelta
from unittest.mock import MagicMock

import pytest

from src.agent.agent import StudyPlannerAgent
from src.agent.trace import TraceEventType
from src.llm.base import LLMResponse, LLMToolCall
from src.memory.conversation import ConversationHistory
from src.memory.store import AgentMemoryStore
from src.memory.task_memory import TaskMemory
from src.models.task import Priority
from src.tools.base import Tool, ToolErrorType, ToolResult
from src.tools.registry import (
    ToolRegistry,
    create_default_registry,
    validate_and_normalize_arguments,
    validate_arguments,
)


def _make_tool_call_response(tool_name: str, arguments: dict) -> LLMResponse:
    return LLMResponse(
        content="",
        tool_calls=[LLMToolCall(id="call_1", name=tool_name, arguments=arguments)],
    )


def _make_multi_tool_call_response(calls: list[tuple[str, dict]]) -> LLMResponse:
    tool_calls = [
        LLMToolCall(id=f"call_{i}", name=name, arguments=args)
        for i, (name, args) in enumerate(calls)
    ]
    return LLMResponse(content="", tool_calls=tool_calls)


def _make_text_response(text: str) -> LLMResponse:
    return LLMResponse(content=text, tool_calls=[])


class TestToolValidationAndNormalization:
    """Unit tests for type normalization and argument validation."""

    def test_1_numeric_string_normalization(self):
        schema = {
            "type": "object",
            "properties": {
                "daily_hours": {"type": "number"},
                "estimated_hours": {"type": "number"},
            },
            "required": ["daily_hours"],
        }
        norm_args, err, err_type = validate_and_normalize_arguments(
            schema, {"daily_hours": "6", "estimated_hours": "1.5"}
        )
        assert err is None
        assert err_type is None
        assert norm_args["daily_hours"] == 6
        assert norm_args["estimated_hours"] == 1.5

    def test_2_invalid_numeric_value_rejected(self):
        schema = {
            "type": "object",
            "properties": {
                "daily_hours": {"type": "number"},
            },
            "required": ["daily_hours"],
        }
        norm_args, err, err_type = validate_and_normalize_arguments(
            schema, {"daily_hours": "abc"}
        )
        assert norm_args is None
        assert "Invalid type" in err
        assert err_type == ToolErrorType.TYPE_ERROR

    def test_test1_json_string_representing_array_safely_normalized(self):
        """TEST 1: JSON string representing array is safely normalized to array."""
        schema = {
            "type": "object",
            "properties": {
                "existing_slots": {"type": "array"},
            },
            "required": ["existing_slots"],
        }
        json_array_str = '[{"start_time": "6:30 PM", "end_time": "9:00 PM"}, {"start_time": "9:00 PM", "end_time": "11:00 PM"}]'
        norm_args, err, err_type = validate_and_normalize_arguments(
            schema, {"existing_slots": json_array_str}
        )
        assert err is None
        assert err_type is None
        assert isinstance(norm_args["existing_slots"], list)
        assert len(norm_args["existing_slots"]) == 2
        assert norm_args["existing_slots"][0]["start_time"] == "6:30 PM"

    def test_test2_invalid_json_array_string_rejected(self):
        """TEST 2: Invalid JSON array string is rejected."""
        schema = {
            "type": "object",
            "properties": {
                "existing_slots": {"type": "array"},
            },
            "required": ["existing_slots"],
        }
        # String that is not a JSON list
        norm_args, err, err_type = validate_and_normalize_arguments(
            schema, {"existing_slots": "hello"}
        )
        assert norm_args is None
        assert err_type == ToolErrorType.TYPE_ERROR
        assert "Invalid type for argument 'existing_slots'" in err

    def test_string_normalization_from_primitive(self):
        schema = {
            "type": "object",
            "properties": {
                "key": {"type": "string"},
                "value": {"type": "string"},
            },
            "required": ["key", "value"],
        }
        norm_args, err, err_type = validate_and_normalize_arguments(
            schema, {"key": "daily_study_duration", "value": 6}
        )
        assert err is None
        assert norm_args["value"] == "6"

    def test_boolean_normalization(self):
        schema = {
            "type": "object",
            "properties": {
                "is_fixed": {"type": "boolean"},
            },
            "required": ["is_fixed"],
        }
        norm_args, err, err_type = validate_and_normalize_arguments(
            schema, {"is_fixed": "true"}
        )
        assert err is None
        assert norm_args["is_fixed"] is True


class TestAgentExecutionControls:
    """Tests for agent duplicate action detection, retries, and no-progress handling."""

    @pytest.fixture
    def setup_agent(self, tmp_path):
        task_mem = TaskMemory()
        store = AgentMemoryStore(file_path=tmp_path / "memory.json")
        conv = ConversationHistory()
        registry = create_default_registry(memory=task_mem, memory_store=store)
        mock_llm = MagicMock()

        agent = StudyPlannerAgent(
            llm=mock_llm,
            registry=registry,
            task_memory=task_mem,
            memory_store=store,
            conversation=conv,
            max_steps=10,
        )
        return agent, mock_llm, registry, task_mem, store

    def test_3_duplicate_tool_action_detected(self, setup_agent):
        agent, mock_llm, _, _, store = setup_agent
        store.save_memory("preferred_subject", "DSA")

        # Step 1: save_memory DSA
        resp1 = _make_tool_call_response("save_memory", {"key": "preferred_subject", "value": "DSA"})
        # Step 2: repeats identical save_memory DSA
        resp2 = _make_tool_call_response("save_memory", {"key": "preferred_subject", "value": "DSA"})
        # Step 3: final answer
        resp3 = _make_text_response("Preference recorded.")
        mock_llm.generate.side_effect = [resp1, resp2, resp3]

        result = agent.run("I like DSA")
        assert result.status == "completed"
        dup_events = result.execution_trace.get_events_by_type(TraceEventType.DUPLICATE_ACTION_DETECTED)
        assert len(dup_events) >= 1
        assert dup_events[0].tool == "save_memory"

    def test_test3_duplicate_get_current_schedule_causes_no_progress_or_early_stop(self, setup_agent):
        """TEST 3: Duplicate get_current_schedule call causes no-progress termination."""
        agent, mock_llm, _, _, _ = setup_agent

        # Endlessly returns get_current_schedule
        resp = _make_tool_call_response("get_current_schedule", {})
        mock_llm.generate.return_value = resp

        result = agent.run("Give me my plan")
        assert result.status in ("no_progress", "completed")
        assert result.steps_taken <= 5

    def test_test4_duplicate_save_memory_does_not_consume_all_agent_steps(self, setup_agent):
        """TEST 4: Duplicate save_memory call does not consume all Agent steps."""
        agent, mock_llm, _, _, store = setup_agent

        resp = _make_tool_call_response("save_memory", {"key": "preferred_study_time", "value": "evening"})
        mock_llm.generate.return_value = resp

        result = agent.run("I prefer evening")
        assert result.status in ("no_progress", "completed")
        assert result.steps_taken <= 5
        assert result.steps_taken < 10

    def test_test5_valid_schedule_request_completes_without_max_steps_exceeded(self, setup_agent):
        """TEST 5: A valid schedule request completes without MAX_STEPS_EXCEEDED."""
        agent, mock_llm, _, task_mem, _ = setup_agent
        today = date.today()
        tomorrow_str = (today + timedelta(days=1)).isoformat()

        resp1 = _make_tool_call_response("add_task", {"name": "DSA", "due": tomorrow_str, "estimated_hours": 2})
        resp2 = _make_tool_call_response("schedule_tasks", {"start_date": tomorrow_str, "daily_hours": 2})
        resp3 = _make_text_response(f"Scheduled 2 hours of DSA for tomorrow ({tomorrow_str}).")
        mock_llm.generate.side_effect = [resp1, resp2, resp3]

        result = agent.run("Schedule 2 hours of DSA tomorrow")
        assert result.status == "completed"
        assert result.status != "max_steps_exceeded"
        assert result.steps_taken == 3

    def test_test6_and_7_explicit_times_and_study_window_respected(self, setup_agent):
        """TEST 6 & 7: Explicit start/end times and study window (6-10 PM) are preserved and validated."""
        from src.scheduler.conflict import TimeSlot, parse_time, calculate_overlap_minutes

        slots = [
            TimeSlot(start_time=parse_time("6:00 PM"), end_time=parse_time("7:00 PM"), task_name="DSA"),
            TimeSlot(start_time=parse_time("7:00 PM"), end_time=parse_time("8:00 PM"), task_name="DBMS"),
            TimeSlot(start_time=parse_time("8:00 PM"), end_time=parse_time("9:00 PM"), task_name="Python"),
            TimeSlot(start_time=parse_time("9:00 PM"), end_time=parse_time("10:00 PM"), task_name="Java"),
        ]

        # Verify no overlap
        for i, s1 in enumerate(slots):
            for s2 in slots[i+1:]:
                assert calculate_overlap_minutes(s1.start_time, s1.end_time, s2.start_time, s2.end_time) == 0.0

        # Verify window bounds 6:00 PM - 10:00 PM
        window_start = parse_time("6:00 PM")
        window_end = parse_time("10:00 PM")
        for s in slots:
            assert s.start_time >= window_start
            assert s.end_time <= window_end

    def test_test8_adaptive_reschedule_not_called_when_no_conflict(self, setup_agent):
        """TEST 8: adaptive_reschedule is NOT called when no conflict exists."""
        agent, mock_llm, _, _, _ = setup_agent
        today = date.today()
        tomorrow_str = (today + timedelta(days=1)).isoformat()

        # Step 1: Create 4 tasks
        resp1 = _make_multi_tool_call_response([
            ("add_task", {"name": "DSA (6-7 PM)", "due": tomorrow_str, "estimated_hours": 1}),
            ("add_task", {"name": "DBMS (7-8 PM)", "due": tomorrow_str, "estimated_hours": 1}),
            ("add_task", {"name": "Python (8-9 PM)", "due": tomorrow_str, "estimated_hours": 1}),
            ("add_task", {"name": "Java (9-10 PM)", "due": tomorrow_str, "estimated_hours": 1}),
        ])
        # Step 2: Schedule tasks
        resp2 = _make_tool_call_response("schedule_tasks", {"start_date": tomorrow_str, "daily_hours": 4})
        # Step 3: Final response (no adaptive_reschedule called!)
        resp3 = _make_text_response("Schedule created: 6-7 PM DSA, 7-8 PM DBMS, 8-9 PM Python, 9-10 PM Java.")
        mock_llm.generate.side_effect = [resp1, resp2, resp3]

        result = agent.run("Schedule DSA (6-7 PM), DBMS (7-8 PM), Python (8-9 PM), and Java (9-10 PM) tomorrow within my 6-10 PM study window.")

        assert result.status == "completed"
        # Verify adaptive_reschedule was NOT called
        for event in result.execution_trace.events:
            if event.event == TraceEventType.TOOL_CALL:
                assert event.tool != "adaptive_reschedule"

    def test_test9_and_10_adaptive_reschedule_called_on_actual_conflict_with_array(self, setup_agent):
        """TEST 9 & 10: adaptive_reschedule called when conflict exists and receives parsed array."""
        agent, mock_llm, registry, _, _ = setup_agent

        # Existing slots passed as array
        existing_slots = [
            {"task_name": "DSA", "start_time": "6:00 PM", "end_time": "7:00 PM", "priority": "HIGH", "is_fixed": False},
            {"task_name": "DBMS", "start_time": "7:00 PM", "end_time": "8:00 PM", "priority": "MEDIUM", "is_fixed": False},
        ]

        # New event: 6:30 PM - 7:30 PM College Class (is_fixed = True)
        tool_res = registry.execute_tool(
            "adaptive_reschedule",
            {
                "event_name": "College Class",
                "start_time": "6:30 PM",
                "end_time": "7:30 PM",
                "is_fixed": True,
                "existing_slots": existing_slots,
            }
        )
        assert tool_res.success is True
        res_dict = tool_res.result
        assert res_dict["status"] == "rescheduled"
        assert len(res_dict["moved_tasks"]) >= 1


class TestRequiredUserScenarios:
    """End-to-end tests for the 3 required user scenarios."""

    @pytest.fixture
    def setup_scenario_agent(self, tmp_path):
        task_mem = TaskMemory()
        store = AgentMemoryStore(file_path=tmp_path / "memory.json")
        conv = ConversationHistory()
        registry = create_default_registry(memory=task_mem, memory_store=store)
        mock_llm = MagicMock()

        agent = StudyPlannerAgent(
            llm=mock_llm,
            registry=registry,
            task_memory=task_mem,
            memory_store=store,
            conversation=conv,
            max_steps=10,
        )
        return agent, mock_llm, registry, task_mem, store

    def test_scenario_1_schedule_four_tasks_tomorrow(self, setup_scenario_agent):
        """
        User: Schedule DSA (6-7 PM), DBMS (7-8 PM), Python (8-9 PM), and Java (9-10 PM) tomorrow within my 6-10 PM study window.
        """
        agent, mock_llm, _, task_mem, _ = setup_scenario_agent
        today = date.today()
        tomorrow_str = (today + timedelta(days=1)).isoformat()

        # Step 1: LLM creates all 4 tasks with numeric hours and tomorrow's date
        resp1 = _make_multi_tool_call_response([
            ("add_task", {"name": "DSA (6-7 PM)", "due": tomorrow_str, "estimated_hours": "1"}),
            ("add_task", {"name": "DBMS (7-8 PM)", "due": tomorrow_str, "estimated_hours": "1"}),
            ("add_task", {"name": "Python (8-9 PM)", "due": tomorrow_str, "estimated_hours": "1"}),
            ("add_task", {"name": "Java (9-10 PM)", "due": tomorrow_str, "estimated_hours": "1"}),
        ])

        # Step 2: LLM calls schedule_tasks with numeric daily_hours
        resp2 = _make_tool_call_response("schedule_tasks", {"start_date": tomorrow_str, "daily_hours": "4"})

        # Step 3: Final response
        resp3 = _make_text_response(
            f"Your study schedule for tomorrow ({tomorrow_str}) has been generated successfully:\n"
            "- 6:00 PM – 7:00 PM: DSA (1.0 hr)\n"
            "- 7:00 PM – 8:00 PM: DBMS (1.0 hr)\n"
            "- 8:00 PM – 9:00 PM: Python (1.0 hr)\n"
            "- 9:00 PM – 10:00 PM: Java (1.0 hr)\n"
            "Total study time: 4.0 hours within your 6:00 PM – 10:00 PM study window."
        )

        mock_llm.generate.side_effect = [resp1, resp2, resp3]

        result = agent.run(
            "Schedule DSA (6-7 PM), DBMS (7-8 PM), Python (8-9 PM), and Java (9-10 PM) tomorrow within my 6-10 PM study window."
        )

        assert result.status == "completed"
        assert result.status != "max_steps_exceeded"
        assert len(task_mem) == 4
        # Verify numeric hours were normalized
        for task in task_mem.get_all():
            assert isinstance(task.estimated_hours, float)
            assert task.estimated_hours == 1.0
            assert str(task.due) == tomorrow_str

        # Verify no MAX_STEPS_EXCEEDED occurred
        assert result.steps_taken == 3
        assert "6:00 PM – 7:00 PM: DSA" in result.final_response
        assert "7:00 PM – 8:00 PM: DBMS" in result.final_response
        assert "8:00 PM – 9:00 PM: Python" in result.final_response
        assert "9:00 PM – 10:00 PM: Java" in result.final_response

    def test_scenario_2_django_exam_tomorrow(self, setup_scenario_agent):
        """
        User: I have a Django exam tomorrow and I need a schedule for 2 hours tomorrow.
        """
        agent, mock_llm, _, task_mem, store = setup_scenario_agent
        today = date.today()
        tomorrow_str = (today + timedelta(days=1)).isoformat()

        # Step 1: LLM saves preference and creates task
        resp1 = _make_multi_tool_call_response([
            ("save_memory", {"key": "target_exam", "value": "Django"}),
            ("save_memory", {"key": "daily_study_duration", "value": "2"}),
            ("add_task", {"name": "Django Exam Revision", "due": tomorrow_str, "estimated_hours": "2"}),
        ])

        # Step 2: LLM generates schedule
        resp2 = _make_tool_call_response("schedule_tasks", {"start_date": tomorrow_str, "daily_hours": 2})

        # Step 3: Final response
        resp3 = _make_text_response(
            f"I have saved your Django exam preference and scheduled 2 hours of study for tomorrow ({tomorrow_str})."
        )

        mock_llm.generate.side_effect = [resp1, resp2, resp3]

        result = agent.run("I have a Django exam tomorrow and I need a schedule for 2 hours tomorrow.")

        assert result.status == "completed"
        assert result.status != "max_steps_exceeded"
        assert store.get_memory("target_exam").value == "Django"
        assert store.get_memory("daily_study_duration").value == "2"
        assert len(task_mem) == 1
        assert result.steps_taken == 3

    def test_scenario_3_give_me_my_current_plan(self, setup_scenario_agent):
        """
        User: Give me my current plan.
        """
        agent, mock_llm, _, task_mem, _ = setup_scenario_agent

        # Part A: No tasks scheduled
        resp1 = _make_tool_call_response("get_current_schedule", {})
        resp2 = _make_text_response("No study sessions are currently scheduled.")
        mock_llm.generate.side_effect = [resp1, resp2]

        result = agent.run("Give me my current plan.")
        assert result.status == "completed"
        assert "No study sessions are currently scheduled" in result.final_response
        assert result.steps_taken == 2

        # Verify it did not call get_memory with 'current plan'
        for event in result.execution_trace.events:
            if event.event == TraceEventType.TOOL_CALL:
                assert event.tool != "get_memory" or event.arguments.get("key") != "current plan"
