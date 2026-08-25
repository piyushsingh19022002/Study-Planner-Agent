"""
tests/test_agent_safety.py
==========================
Comprehensive automated tests for Commit 13: Agent Execution Safety.

Tests cover:
  1. Maximum step limit & infinite loop prevention
  2. Unknown tool request handling
  3. Invalid tool arguments handling (type mismatch, missing required)
  4. Malformed tool call handling (missing name, non-dict arguments, None arguments)
  5. Tool execution exception handling (underlying function raises runtime exception)
  6. Safe termination without calling LLM after limit
  7. Configuration of MAX_AGENT_STEPS from settings vs constructor override
  8. Normal successful multi-step tool execution

IMPORTANT:
  - Zero real API calls — all LLM interactions use unittest.mock.
  - Zero external service dependencies (Groq/Ollama not required).
"""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

from src.agent.agent import StudyPlannerAgent
from src.config.settings import settings
from src.llm.base import LLMResponse, LLMToolCall
from src.memory.conversation import ConversationHistory
from src.memory.store import AgentMemoryStore
from src.memory.task_memory import TaskMemory
from src.tools.base import Tool, ToolResult
from src.tools.registry import ToolRegistry, create_default_registry


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_tool_call_response(tool_name: str, arguments: dict) -> LLMResponse:
    """Create a mock LLMResponse requesting a tool call."""
    return LLMResponse(
        content="",
        tool_calls=[LLMToolCall(id="call_test_1", name=tool_name, arguments=arguments)],
    )


def _make_text_response(text: str) -> LLMResponse:
    """Create a mock LLMResponse with direct text and no tool calls."""
    return LLMResponse(content=text, tool_calls=[])


# ===========================================================================
# Test Suite: Agent Execution Safety
# ===========================================================================

class TestAgentExecutionSafety:
    """Safety limits, crash protection, and error handling for StudyPlannerAgent."""

    @pytest.fixture
    def setup_agent(self, tmp_path):
        """Return a fresh Agent, registry, task_memory, and memory_store."""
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
    # 1. Maximum Step Limit & Infinite Loop Prevention
    # -----------------------------------------------------------------------

    def test_critical_loop_safety_infinite_tool_calls_terminate_at_max_steps(self, setup_agent):
        """Verify that an LLM requesting tools forever stops safely at max_steps."""
        agent, mock_llm, registry, _, _ = setup_agent
        agent.max_steps = 4

        # LLM that ALWAYS requests another tool call
        looping_resp = _make_tool_call_response(
            "schedule_tasks",
            {"daily_hours": 3.0, "start_date": "2026-08-25"},
        )
        mock_llm.generate.return_value = looping_resp

        result = agent.run("Run forever")

        # 1. Agent must not run forever
        assert result.status == "max_steps_exceeded"
        # 2. Agent must stop exactly at max_steps
        assert result.steps_taken == 4
        # 3. LLM was called exactly max_steps times
        assert mock_llm.generate.call_count == 4
        # 4. Result contains clear explanation
        assert "maximum number of steps" in result.final_response
        assert "(4)" in result.final_response

    def test_default_max_steps_from_settings(self, tmp_path):
        """Verify default max_steps comes from centralized settings when not specified."""
        task_mem = TaskMemory()
        store = AgentMemoryStore(file_path=tmp_path / "memory.json")
        agent = StudyPlannerAgent(
            llm=MagicMock(),
            task_memory=task_mem,
            memory_store=store,
        )
        assert agent.max_steps == settings.max_agent_steps

    def test_custom_max_steps_override(self, tmp_path):
        """Verify explicit max_steps constructor argument overrides default."""
        agent = StudyPlannerAgent(
            llm=MagicMock(),
            max_steps=7,
        )
        assert agent.max_steps == 7

    # -----------------------------------------------------------------------
    # 2. Unknown Tool Handling
    # -----------------------------------------------------------------------

    def test_unknown_tool_does_not_crash_and_informs_llm(self, setup_agent):
        """If LLM calls a tool not in registry, agent handles it gracefully as an observation."""
        agent, mock_llm, _, _, _ = setup_agent

        # Step 1: LLM calls non-existent tool
        resp1 = _make_tool_call_response("delete_all_students", {"confirm": True})
        # Step 2: LLM sees error observation and provides final answer
        resp2 = _make_text_response("Sorry, that tool is not available.")
        mock_llm.generate.side_effect = [resp1, resp2]

        result = agent.run("Delete all students")

        assert result.status == "completed"
        assert result.steps_taken == 2
        # Observation was recorded as failed
        assert result.trace[0].success is False
        assert "not registered" in result.trace[0].observation
        assert result.final_response == "Sorry, that tool is not available."

    # -----------------------------------------------------------------------
    # 3. Invalid Tool Arguments
    # -----------------------------------------------------------------------

    def test_missing_required_argument_handled_gracefully(self, setup_agent):
        """Missing required parameter in tool call does not crash agent."""
        agent, mock_llm, _, _, _ = setup_agent

        # Missing 'due' and 'estimated_hours'
        resp1 = _make_tool_call_response("add_task", {"name": "Graph Theory"})
        resp2 = _make_text_response("Please provide the deadline and estimated hours.")
        mock_llm.generate.side_effect = [resp1, resp2]

        result = agent.run("Add task Graph Theory")

        assert result.status == "completed"
        assert result.trace[0].success is False
        assert "Missing required argument" in result.trace[0].observation

    def test_invalid_argument_type_handled_gracefully(self, setup_agent):
        """Wrong data type for parameter (e.g. string for float hours) is caught."""
        agent, mock_llm, _, _, _ = setup_agent

        # 'estimated_hours' should be number, not a string word
        resp1 = _make_tool_call_response(
            "add_task",
            {"name": "OS", "due": "2026-08-30", "estimated_hours": "three hours"},
        )
        resp2 = _make_text_response("Invalid hours format.")
        mock_llm.generate.side_effect = [resp1, resp2]

        result = agent.run("Add OS task")

        assert result.status == "completed"
        assert result.trace[0].success is False
        assert "Invalid type" in result.trace[0].observation

    # -----------------------------------------------------------------------
    # 4. Malformed Tool Call Structure
    # -----------------------------------------------------------------------

    def test_malformed_tool_call_missing_name(self, setup_agent):
        """Tool call with empty/None tool name is handled safely."""
        agent, mock_llm, _, _, _ = setup_agent

        bad_tool_call = LLMToolCall(id="call_bad", name="", arguments={})
        resp1 = LLMResponse(content="", tool_calls=[bad_tool_call])
        resp2 = _make_text_response("I had trouble formatting the tool call.")
        mock_llm.generate.side_effect = [resp1, resp2]

        result = agent.run("Do something")

        assert result.status == "completed"
        assert result.trace[0].success is False
        assert "Invalid tool call" in result.trace[0].observation or "not registered" in result.trace[0].observation

    def test_malformed_tool_call_non_dict_arguments(self, setup_agent):
        """Tool call where arguments is not a dictionary does not crash."""
        agent, mock_llm, _, _, _ = setup_agent

        bad_tool_call = LLMToolCall(id="call_bad", name="add_task", arguments=None)  # type: ignore
        resp1 = LLMResponse(content="", tool_calls=[bad_tool_call])
        resp2 = _make_text_response("Invalid arguments received.")
        mock_llm.generate.side_effect = [resp1, resp2]

        result = agent.run("Do something")

        assert result.status == "completed"
        assert result.trace[0].success is False

    # -----------------------------------------------------------------------
    # 5. Tool Execution Exceptions (Underlying Python function raises error)
    # -----------------------------------------------------------------------

    def test_tool_raising_exception_does_not_crash_agent(self, setup_agent):
        """If a tool raises a Python exception (e.g. ZeroDivisionError), it is caught cleanly."""
        agent, mock_llm, registry, _, _ = setup_agent

        def _exploding_function():
            raise RuntimeError("Database connection suddenly dropped!")

        exploding_tool = Tool(
            name="exploding_tool",
            description="A tool that simulates an unexpected runtime error",
            parameters={"type": "object", "properties": {}},
            func=_exploding_function,
        )
        registry.register(exploding_tool)

        resp1 = _make_tool_call_response("exploding_tool", {})
        resp2 = _make_text_response("The tool encountered a database error.")
        mock_llm.generate.side_effect = [resp1, resp2]

        result = agent.run("Run exploding tool")

        assert result.status == "completed"
        assert result.trace[0].success is False
        assert "raised an exception" in result.trace[0].observation
        assert "Database connection suddenly dropped" in result.trace[0].observation

    # -----------------------------------------------------------------------
    # 6. Normal Successful Execution
    # -----------------------------------------------------------------------

    def test_normal_successful_execution(self, setup_agent):
        """Standard valid request executes tool and completes with final response."""
        agent, mock_llm, _, task_mem, _ = setup_agent

        resp1 = _make_tool_call_response(
            "add_task",
            {"name": "Dynamic Programming", "due": "2026-08-29", "estimated_hours": 4.0, "priority": "HIGH"},
        )
        resp2 = _make_text_response("Your Dynamic Programming task was added successfully!")
        mock_llm.generate.side_effect = [resp1, resp2]

        result = agent.run("Add DP task")

        assert result.status == "completed"
        assert result.steps_taken == 2
        assert result.trace[0].success is True
        assert len(task_mem) == 1
        assert "Dynamic Programming" in result.final_response
