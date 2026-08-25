"""
tests/test_agent_loop.py
========================
Automated tests for StudyPlannerAgent's Plan -> Act -> Observe loop.

IMPORTANT: All LLM provider calls are mocked.
No real internet connection or API keys required.
"""

import unittest
from unittest.mock import MagicMock, patch

from src.agent import AgentResult, AgentState, AgentStepTrace, StudyPlannerAgent
from src.llm import LLMClient, LLMError, LLMResponse, LLMToolCall
from src.memory import TaskMemory
from src.tools import Tool, ToolRegistry, ToolResult, create_default_registry


def _make_tool_call_response(name: str, arguments: dict, call_id: str = "call_1") -> LLMResponse:
    """Helper to build an LLMResponse requesting a tool call."""
    tool_call = LLMToolCall(id=call_id, name=name, arguments=arguments)
    return LLMResponse(content="", tool_calls=[tool_call])


def _make_text_response(text: str) -> LLMResponse:
    """Helper to build an LLMResponse containing a final text response."""
    return LLMResponse(content=text, tool_calls=[])


class TestAgentLoop(unittest.TestCase):
    """Exhaustive test suite for StudyPlannerAgent loop operations."""

    def setUp(self):
        self.memory = TaskMemory()
        self.registry = create_default_registry(self.memory)

    @patch("src.agent.agent.LLMClient")
    def test_1_2_3_4_5_single_tool_and_final_response(self, mock_llm_cls):
        """1-5: User request -> Tool Decision -> Act -> Observe -> Final Response."""
        mock_llm = MagicMock()
        mock_llm_cls.return_value = mock_llm

        # Step 1: LLM decides to call add_task
        resp1 = _make_tool_call_response(
            "add_task",
            {"name": "Arrays", "due": "2026-08-28", "estimated_hours": 2.0},
        )
        # Step 2: LLM receives observation and produces final text
        resp2 = _make_text_response("Done! Task 'Arrays' added to your planner.")

        mock_llm.generate.side_effect = [resp1, resp2]

        agent = StudyPlannerAgent(llm=mock_llm, registry=self.registry, memory=self.memory)
        result = agent.run("Add Arrays DSA task")

        self.assertEqual(result.status, "completed")
        self.assertEqual(result.steps_taken, 2)
        self.assertIn("Arrays", result.final_response)

        # Check memory
        tasks = self.memory.get_all()
        self.assertEqual(len(tasks), 1)
        self.assertEqual(tasks[0].name, "Arrays")

        # Check trace
        self.assertEqual(len(result.trace), 2)
        self.assertEqual(result.trace[0].decision, "tool_call")
        self.assertEqual(result.trace[0].tool_name, "add_task")
        self.assertTrue(result.trace[0].success)
        self.assertEqual(result.trace[1].decision, "final")

    @patch("src.agent.agent.LLMClient")
    def test_6_multi_step_sequential_tool_calls(self, mock_llm_cls):
        """6. Multi-step: Step 1 add_task -> Step 2 schedule_tasks -> Step 3 Final response."""
        mock_llm = MagicMock()

        resp1 = _make_tool_call_response(
            "add_task",
            {"name": "DBMS", "due": "2026-08-28", "estimated_hours": 4.0},
        )
        resp2 = _make_tool_call_response(
            "schedule_tasks",
            {"start_date": "2026-08-25", "daily_hours": 2.0},
        )
        resp3 = _make_text_response("Your DBMS task was added and your schedule is generated.")

        mock_llm.generate.side_effect = [resp1, resp2, resp3]

        agent = StudyPlannerAgent(llm=mock_llm, registry=self.registry, memory=self.memory)
        result = agent.run("Add DBMS task and create schedule")

        self.assertEqual(result.status, "completed")
        self.assertEqual(result.steps_taken, 3)

        # Verify both tools were recorded in trace
        self.assertEqual(result.trace[0].tool_name, "add_task")
        self.assertEqual(result.trace[1].tool_name, "schedule_tasks")
        self.assertEqual(result.trace[2].decision, "final")

        # Verify trace format
        trace_str = result.format_trace()
        self.assertIn("add_task", trace_str)
        self.assertIn("schedule_tasks", trace_str)

    @patch("src.agent.agent.LLMClient")
    def test_7_stops_immediately_if_first_decision_is_final(self, mock_llm_cls):
        """7. Agent stops after 1 step if LLM gives a direct text response."""
        mock_llm = MagicMock()
        mock_llm.generate.return_value = _make_text_response("Hello! How can I help you?")

        agent = StudyPlannerAgent(llm=mock_llm, registry=self.registry, memory=self.memory)
        result = agent.run("Hi")

        self.assertEqual(result.status, "completed")
        self.assertEqual(result.steps_taken, 1)
        self.assertEqual(result.final_response, "Hello! How can I help you?")

    @patch("src.agent.agent.LLMClient")
    def test_8_17_stops_at_max_steps_no_infinite_loop(self, mock_llm_cls):
        """8 & 17. Agent stops when max_steps is reached without infinite loop."""
        mock_llm = MagicMock()

        # Always requests another tool call
        looping_resp = _make_tool_call_response(
            "schedule_tasks",
            {"start_date": "2026-08-25", "daily_hours": 2.0},
        )
        mock_llm.generate.return_value = looping_resp

        agent = StudyPlannerAgent(
            llm=mock_llm,
            registry=self.registry,
            memory=self.memory,
            max_steps=3,
        )
        result = agent.run("Keep scheduling forever")

        self.assertEqual(result.status, "max_steps_exceeded")
        self.assertEqual(result.steps_taken, 3)
        self.assertIn("maximum number of steps", result.final_response)

    @patch("src.agent.agent.LLMClient")
    def test_9_unknown_tool_is_handled_as_observation(self, mock_llm_cls):
        """9. Unknown tool is captured as a failed observation and passed back to LLM."""
        mock_llm = MagicMock()

        # Step 1: LLM calls non-existent tool
        resp1 = _make_tool_call_response("delete_system_database", {})
        # Step 2: LLM sees observation error and returns final message
        resp2 = _make_text_response("Sorry, that tool is not available.")

        mock_llm.generate.side_effect = [resp1, resp2]

        agent = StudyPlannerAgent(llm=mock_llm, registry=self.registry, memory=self.memory)
        result = agent.run("Delete system database")

        self.assertEqual(result.status, "completed")
        self.assertEqual(result.trace[0].success, False)
        self.assertIn("not registered", result.trace[0].observation)

    @patch("src.agent.agent.LLMClient")
    def test_10_invalid_arguments_handled_as_observation(self, mock_llm_cls):
        """10. Missing/invalid arguments are handled as failed observation."""
        mock_llm = MagicMock()

        # Missing required 'due' and 'estimated_hours'
        resp1 = _make_tool_call_response("add_task", {"name": "Arrays"})
        resp2 = _make_text_response("I need more information to add the task.")

        mock_llm.generate.side_effect = [resp1, resp2]

        agent = StudyPlannerAgent(llm=mock_llm, registry=self.registry, memory=self.memory)
        result = agent.run("Add task")

        self.assertEqual(result.trace[0].success, False)
        self.assertIn("Missing required argument", result.trace[0].observation)

    @patch("src.agent.agent.LLMClient")
    def test_11_tool_failure_becomes_observation(self, mock_llm_cls):
        """11. Tool raising an exception becomes a failed observation."""
        mock_llm = MagicMock()

        # Register a failing tool
        fail_tool = Tool(
            name="failing_tool",
            description="Always throws error",
            parameters={"type": "object", "properties": {}},
            func=lambda: 1 / 0,
        )
        self.registry.register(fail_tool)

        resp1 = _make_tool_call_response("failing_tool", {})
        resp2 = _make_text_response("The operation failed.")
        mock_llm.generate.side_effect = [resp1, resp2]

        agent = StudyPlannerAgent(llm=mock_llm, registry=self.registry, memory=self.memory)
        result = agent.run("Run failing tool")

        self.assertFalse(result.trace[0].success)
        self.assertIn("zero", result.trace[0].observation)

    @patch("src.agent.agent.LLMClient")
    def test_12_13_provider_or_llm_failure_handled(self, mock_llm_cls):
        """12 & 13. Provider failure raises LLMError and is recorded gracefully."""
        mock_llm = MagicMock()
        mock_llm.generate.side_effect = LLMError("API connection timeout")

        agent = StudyPlannerAgent(llm=mock_llm, registry=self.registry, memory=self.memory)
        result = agent.run("Do something")

        self.assertEqual(result.status, "error")
        self.assertIn("API connection timeout", result.final_response)

    def test_14_agent_does_not_execute_arbitrary_code(self):
        """14. Arbitrary code strings are rejected safely via registry lookup."""
        custom_registry = ToolRegistry()
        agent = StudyPlannerAgent(registry=custom_registry)
        res = custom_registry.execute_tool("import os; os.system('echo hack')", {})
        self.assertFalse(res.success)
        self.assertIn("not registered", res.error)

    def test_15_agent_uses_provider_independent_llm_interface(self):
        """15. Agent uses provider-independent LLMClient interface."""
        agent = StudyPlannerAgent(memory=self.memory)
        self.assertIsInstance(agent.llm, LLMClient)

    @patch("src.agent.agent.LLMClient")
    def test_16_trace_records_structured_actions_and_observations(self, mock_llm_cls):
        """16. Trace records structured steps without private chain-of-thought."""
        mock_llm = MagicMock()

        resp1 = _make_tool_call_response(
            "add_task",
            {"name": "OS", "due": "2026-09-01", "estimated_hours": 3.0},
        )
        resp2 = _make_text_response("Task added.")
        mock_llm.generate.side_effect = [resp1, resp2]

        agent = StudyPlannerAgent(llm=mock_llm, registry=self.registry, memory=self.memory)
        result = agent.run("Add OS task")

        self.assertEqual(len(result.trace), 2)
        step1 = result.trace[0]
        self.assertEqual(step1.decision, "tool_call")
        self.assertEqual(step1.tool_name, "add_task")
        self.assertIsNotNone(step1.observation)
        self.assertTrue(step1.success)


if __name__ == "__main__":
    unittest.main()
