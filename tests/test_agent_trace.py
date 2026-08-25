"""
tests/test_agent_trace.py
=========================
Comprehensive automated tests for Commit 14: Structured Agent Execution Tracing.

Tests cover:
  1. Structured ExecutionTrace model and TraceEvent creation
  2. Lifecycle event types: execution_started, decision, tool_call, tool_result,
     tool_error, final_response, terminated
  3. Integration with StudyPlannerAgent Plan -> Act -> Observe loop
  4. Tool calls and tool results tracing
  5. Error tracing (unknown tool, invalid arguments, tool exceptions)
  6. Safety limit (MAX_AGENT_STEPS) termination event tracing
  7. Serialization: to_dict() and to_json() on ExecutionTrace and AgentResult
  8. Filtering helpers: get_tool_calls(), get_tool_results(), get_tool_errors()

IMPORTANT:
  - Zero real API calls — all LLM interactions use unittest.mock.
  - Zero external service dependencies.
"""

from __future__ import annotations

import json
from unittest.mock import MagicMock, patch

import pytest

from src.agent.agent import StudyPlannerAgent
from src.agent.trace import ExecutionTrace, TraceEvent, TraceEventType
from src.llm.base import LLMError, LLMResponse, LLMToolCall
from src.memory.conversation import ConversationHistory
from src.memory.store import AgentMemoryStore
from src.memory.task_memory import TaskMemory
from src.tools.base import Tool
from src.tools.registry import create_default_registry


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_tool_call_response(tool_name: str, arguments: dict) -> LLMResponse:
    return LLMResponse(
        content="",
        tool_calls=[LLMToolCall(id="call_1", name=tool_name, arguments=arguments)],
    )


def _make_text_response(text: str) -> LLMResponse:
    return LLMResponse(content=text, tool_calls=[])


# ===========================================================================
# Test Suite: Structured Execution Tracing
# ===========================================================================

class TestStructuredExecutionTracing:
    """Test suite for Agent Execution Tracing models and agent loop integration."""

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
            max_steps=5,
        )
        return agent, mock_llm, registry, task_mem, store

    # -----------------------------------------------------------------------
    # 1. Normal Multi-Step Execution Trace
    # -----------------------------------------------------------------------

    def test_normal_execution_produces_full_structured_trace(self, setup_agent):
        """Normal execution records execution_started, decision, tool_call, tool_result, final_response, terminated."""
        agent, mock_llm, _, task_mem, _ = setup_agent

        # Step 1: LLM calls add_task
        resp1 = _make_tool_call_response(
            "add_task",
            {"name": "Graph Theory", "due": "2026-08-28", "estimated_hours": 3.0, "priority": "HIGH"},
        )
        # Step 2: LLM provides final response
        resp2 = _make_text_response("Graph Theory task added successfully!")
        mock_llm.generate.side_effect = [resp1, resp2]

        result = agent.run("Add Graph Theory task")

        assert result.status == "completed"
        assert result.execution_trace is not None

        trace = result.execution_trace
        assert trace.user_input == "Add Graph Theory task"
        assert trace.status == "completed"
        assert trace.total_steps == 2
        assert trace.execution_id is not None
        assert trace.start_time is not None
        assert trace.end_time is not None

        # Verify sequential events
        event_types = [e.event for e in trace.events]
        assert TraceEventType.EXECUTION_STARTED in event_types
        assert TraceEventType.DECISION in event_types
        assert TraceEventType.TOOL_CALL in event_types
        assert TraceEventType.TOOL_RESULT in event_types
        assert TraceEventType.FINAL_RESPONSE in event_types
        assert TraceEventType.TERMINATED in event_types

        # Verify tool_call details
        tool_calls = trace.get_tool_calls()
        assert len(tool_calls) == 1
        assert tool_calls[0].tool == "add_task"
        assert tool_calls[0].arguments["name"] == "Graph Theory"
        assert tool_calls[0].step == 1

        # Verify tool_result details
        tool_results = trace.get_tool_results()
        assert len(tool_results) == 1
        assert tool_results[0].tool == "add_task"
        assert tool_results[0].status == "success"
        assert "Graph Theory" in str(tool_results[0].result)

        # Verify final_response event
        final_events = trace.get_events_by_type(TraceEventType.FINAL_RESPONSE)
        assert len(final_events) == 1
        assert final_events[0].response == "Graph Theory task added successfully!"

    # -----------------------------------------------------------------------
    # 2. Tool Error Tracing (Unknown Tool & Invalid Arguments)
    # -----------------------------------------------------------------------

    def test_unknown_tool_records_tool_error_event(self, setup_agent):
        """When an unknown tool is called, a TOOL_ERROR event is recorded in the trace."""
        agent, mock_llm, _, _, _ = setup_agent

        resp1 = _make_tool_call_response("nonexistent_tool", {"foo": "bar"})
        resp2 = _make_text_response("Sorry, that tool is not available.")
        mock_llm.generate.side_effect = [resp1, resp2]

        result = agent.run("Run nonexistent tool")

        assert result.execution_trace is not None
        errors = result.execution_trace.get_tool_errors()
        assert len(errors) == 1
        assert errors[0].tool == "nonexistent_tool"
        assert errors[0].status == "error"
        assert "not registered" in str(errors[0].error)

    def test_invalid_arguments_records_tool_error_event(self, setup_agent):
        """When invalid arguments are passed, a TOOL_ERROR event is recorded."""
        agent, mock_llm, _, _, _ = setup_agent

        # Missing required 'due' and 'estimated_hours'
        resp1 = _make_tool_call_response("add_task", {"name": "Incomplete Task"})
        resp2 = _make_text_response("Please provide deadline and hours.")
        mock_llm.generate.side_effect = [resp1, resp2]

        result = agent.run("Add task")

        assert result.execution_trace is not None
        errors = result.execution_trace.get_tool_errors()
        assert len(errors) == 1
        assert errors[0].tool == "add_task"
        assert "Missing required argument" in str(errors[0].error)

    def test_tool_exception_records_tool_error_event(self, setup_agent):
        """When a tool raises a runtime exception, a TOOL_ERROR event is recorded."""
        agent, mock_llm, registry, _, _ = setup_agent

        failing_tool = Tool(
            name="crash_tool",
            description="Simulates unexpected crash",
            parameters={"type": "object", "properties": {}},
            func=lambda: 1 / 0,
        )
        registry.register(failing_tool)

        resp1 = _make_tool_call_response("crash_tool", {})
        resp2 = _make_text_response("Tool crashed.")
        mock_llm.generate.side_effect = [resp1, resp2]

        result = agent.run("Run crash tool")

        assert result.execution_trace is not None
        errors = result.execution_trace.get_tool_errors()
        assert len(errors) == 1
        assert errors[0].tool == "crash_tool"
        assert "division by zero" in str(errors[0].error)

    # -----------------------------------------------------------------------
    # 3. Maximum Steps Termination Tracing
    # -----------------------------------------------------------------------

    def test_max_steps_termination_records_terminated_event(self, setup_agent):
        """When MAX_AGENT_STEPS is reached, trace records a termination event with reason."""
        agent, mock_llm, _, _, _ = setup_agent
        agent.max_steps = 3

        looping_resp = _make_tool_call_response(
            "schedule_tasks",
            {"start_date": "2026-08-25", "daily_hours": 3.0},
        )
        mock_llm.generate.return_value = looping_resp

        result = agent.run("Loop forever")

        assert result.status == "max_steps_exceeded"
        assert result.execution_trace is not None

        trace = result.execution_trace
        assert trace.status == "max_steps_exceeded"
        assert trace.total_steps == 3

        term_events = trace.get_events_by_type(TraceEventType.TERMINATED)
        assert len(term_events) == 1
        assert term_events[0].reason == "max_steps_reached"
        assert term_events[0].step == 3

    # -----------------------------------------------------------------------
    # 4. LLM Error Termination Tracing
    # -----------------------------------------------------------------------

    def test_llm_error_records_error_terminated_event(self, setup_agent):
        """When LLM raises LLMError, trace records error termination."""
        agent, mock_llm, _, _, _ = setup_agent
        mock_llm.generate.side_effect = LLMError("API rate limit exceeded")

        result = agent.run("Do something")

        assert result.status == "error"
        assert result.execution_trace is not None

        trace = result.execution_trace
        assert trace.status == "error"
        term_events = trace.get_events_by_type(TraceEventType.TERMINATED)
        assert len(term_events) == 1
        assert term_events[0].reason == "llm_error"
        assert "API rate limit exceeded" in str(term_events[0].error)

    # -----------------------------------------------------------------------
    # 5. Serialization (to_dict and to_json)
    # -----------------------------------------------------------------------

    def test_trace_to_dict_and_to_json(self, setup_agent):
        """ExecutionTrace and AgentResult can be serialized to dict and JSON."""
        agent, mock_llm, _, _, _ = setup_agent

        resp1 = _make_tool_call_response("list_memories", {})
        resp2 = _make_text_response("Done listing.")
        mock_llm.generate.side_effect = [resp1, resp2]

        result = agent.run("List my memories")

        # 1. AgentResult to_dict
        res_dict = result.to_dict()
        assert isinstance(res_dict, dict)
        assert res_dict["status"] == "completed"
        assert "execution_trace" in res_dict
        assert isinstance(res_dict["execution_trace"]["events"], list)

        # 2. AgentResult to_json
        res_json = result.to_json()
        assert isinstance(res_json, str)
        parsed = json.loads(res_json)
        assert parsed["status"] == "completed"

        # 3. ExecutionTrace to_json
        trace_json = result.execution_trace.to_json()
        assert isinstance(trace_json, str)
        parsed_trace = json.loads(trace_json)
        assert parsed_trace["execution_id"] == result.execution_trace.execution_id
        assert len(parsed_trace["events"]) > 0

    # -----------------------------------------------------------------------
    # 6. TraceEvent Data Model Unit Tests
    # -----------------------------------------------------------------------

    def test_trace_event_to_dict_compactness(self):
        """TraceEvent.to_dict only includes non-None optional fields."""
        ev = TraceEvent(
            event=TraceEventType.TOOL_CALL,
            step=1,
            tool="add_task",
            arguments={"name": "DSA"},
        )
        d = ev.to_dict()
        assert d["event"] == "tool_call"
        assert d["step"] == 1
        assert d["tool"] == "add_task"
        assert d["arguments"] == {"name": "DSA"}
        assert "error" not in d
        assert "result" not in d
        assert "response" not in d
