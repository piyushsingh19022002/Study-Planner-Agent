"""
tests/test_production_resilience.py
===================================
Production error handling, resilience, safe failure modes, and regression tests.

Verifies:
1. Max Steps Safe Termination & User-Friendly Message
2. Repeated Tool Call Deduplication & Loop Guard
3. Numeric String Coercion & Type Normalization (Bugs 1 & 2)
4. Invalid Type Rejection without Unhandled Crash
5. Adaptive Rescheduling String JSON Slots Parsing (Bug 3)
6. Unsupported Tool Argument Rejection (Bug 4)
7. Provider Offline Error Handling & Zero Secret Exposure (Bug 9)
8. Sensitive Data Masking Utility (API Keys, Bearer Tokens, Passwords)
9. Approval Replay Conflict Protection (409 / State Safety)
10. Infeasible Schedule Feasibility & Warning Reporting
11. Conflict Detection and Safe Resolution Without Hallucination
12. REST API Uniform Error Format on 404 Not Found
13. REST API Uniform Error Format on 422 Validation Error
14. Empty Data Resilience (0 Tasks, 0 Memories, 0 Approvals)
15. No False Success on Tool Execution Failure (Bug 8)
16. Success Path Remains Fully Operational
"""

import json
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

from src.agent import AgentResult, AgentState, AgentStepTrace, StudyPlannerAgent
from src.api.app import app
from src.approval.manager import ApprovalManager
from src.approval.models import ApprovalStatus
from src.exceptions import ErrorCode, StudyPlannerError, mask_sensitive_data
from src.llm import LLMError, LLMResponse, LLMToolCall
from src.memory.store import AgentMemoryStore
from src.memory.task_memory import TaskMemory
from src.models.task import Priority, Task
from src.scheduler import TimeSlot, build_schedule, detect_conflicts, resolve_schedule_conflict
from src.tools import ToolErrorType, ToolResult, create_default_registry
from src.tools.memory_tools import create_memory_tools
from src.tools.reschedule_tool import adaptive_reschedule_tool


def _make_tool_call(name: str, arguments: dict, call_id: str = "call_resilience") -> LLMResponse:
    return LLMResponse(content="", tool_calls=[LLMToolCall(id=call_id, name=name, arguments=arguments)])


def _make_text_response(text: str) -> LLMResponse:
    return LLMResponse(content=text, tool_calls=[])


class TestProductionResilience(unittest.TestCase):
    """Production error handling and resilience test suite."""

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.memory_file = Path(self.temp_dir.name) / "memory.json"
        self.approvals_file = Path(self.temp_dir.name) / "approvals.json"

        self.memory_store = AgentMemoryStore(file_path=self.memory_file)
        self.task_memory = TaskMemory()
        self.registry = create_default_registry(self.task_memory)

        for mem_tool in create_memory_tools(self.memory_store):
            self.registry.register(mem_tool)

    def tearDown(self):
        self.temp_dir.cleanup()

    # ------------------------------------------------------------------
    # 1. Max Steps Safe Termination
    # ------------------------------------------------------------------
    def test_01_max_steps_safe_termination_and_message(self):
        """Test 1: Agent halts at max_steps with user-friendly message and status."""
        mock_llm = MagicMock()
        mock_llm.generate.return_value = _make_tool_call("list_tasks", {})

        agent = StudyPlannerAgent(llm=mock_llm, registry=self.registry, memory=self.task_memory, max_steps=3)
        result = agent.run("List tasks over and over")

        self.assertEqual(result.status, "max_steps_exceeded")
        self.assertIn("maximum number of steps", result.final_response.lower())
        self.assertEqual(result.steps_taken, 3)

    # ------------------------------------------------------------------
    # 2. Repeated Tool Call Deduplication
    # ------------------------------------------------------------------
    def test_02_repeated_tool_call_loop_protection(self):
        """Test 2: Repeated identical action is intercepted and does not cause infinite spin."""
        mock_llm = MagicMock()
        mock_llm.generate.return_value = _make_tool_call("schedule_tasks", {"start_date": "2026-08-27", "daily_hours": 3.0})

        agent = StudyPlannerAgent(llm=mock_llm, registry=self.registry, memory=self.task_memory, max_steps=4)
        result = agent.run("Schedule tasks repeatedly")

        self.assertIn(result.status, ["no_progress", "max_steps_exceeded", "completed"])
        self.assertLessEqual(result.steps_taken, 4)

    # ------------------------------------------------------------------
    # 3. Numeric String Coercion (Bugs 1 & 2 Regression)
    # ------------------------------------------------------------------
    def test_03_numeric_string_coercion_and_type_safety(self):
        """Test 3: String representation of numbers ('2', '1.5', '4') is safely coerced."""
        tool = self.registry.get_tool("add_task")
        self.assertIsNotNone(tool)

        # Call with string numeric values
        res = self.registry.execute_tool(
            "add_task",
            {"name": "DSA Revision", "due": "2026-08-30", "estimated_hours": "2.5", "priority": "high"},
        )
        self.assertTrue(res.success)
        tasks = self.task_memory.get_all()
        self.assertEqual(len(tasks), 1)
        self.assertEqual(tasks[0].estimated_hours, 2.5)

    # ------------------------------------------------------------------
    # 4. Invalid Type Rejection
    # ------------------------------------------------------------------
    def test_04_invalid_numeric_string_rejection(self):
        """Test 4: Non-numeric strings for numeric parameters return structured validation error."""
        res = self.registry.execute_tool(
            "add_task",
            {"name": "DSA Revision", "due": "2026-08-30", "estimated_hours": "two_hours", "priority": "high"},
        )
        self.assertFalse(res.success)
        self.assertEqual(res.error_type, ToolErrorType.TYPE_ERROR)
        self.assertIn("expected number", str(res.error).lower())

    # ------------------------------------------------------------------
    # 5. Adaptive Rescheduling String JSON Slots (Bug 3 Regression)
    # ------------------------------------------------------------------
    def test_05_adaptive_rescheduling_string_json_slots(self):
        """Test 5: Stringified JSON array passed as existing_slots is parsed safely without crashing."""
        json_slots = json.dumps([
            {"task_name": "Operating Systems", "start_time": "14:00", "end_time": "15:00", "priority": "high"}
        ])
        res = adaptive_reschedule_tool(
            event_name="DSA Revision",
            start_time="14:30",
            end_time="15:30",
            existing_slots=json_slots,
            preferred_time_of_day="afternoon",
            priority="high",
        )
        self.assertIn(res["status"], ["rescheduled", "success", "resolved"])
        self.assertIn("resolved_schedule", res)

    # ------------------------------------------------------------------
    # 6. Unsupported Tool Argument Rejection (Bug 4 Regression)
    # ------------------------------------------------------------------
    def test_06_unsupported_tool_argument_rejection(self):
        """Test 6: get_memory called with extra 'value' argument is rejected with UNKNOWN_ARGUMENT error."""
        res = self.registry.execute_tool(
            "get_memory",
            {"key": "preferred_subject", "value": "DSA"},
        )
        self.assertFalse(res.success)
        self.assertEqual(res.error_type, ToolErrorType.UNKNOWN_ARGUMENT)
        self.assertIn("unexpected argument", str(res.error).lower())

    # ------------------------------------------------------------------
    # 7. Provider Offline Error Handling & Zero Secret Exposure (Bug 9)
    # ------------------------------------------------------------------
    def test_07_provider_offline_error_masking(self):
        """Test 7: Provider connection error with mock API key in exception message masks the key."""
        mock_llm = MagicMock()
        mock_llm.generate.side_effect = LLMError("Connection to Groq API failed with key gsk_SECRET1234567890ABCDEF")

        agent = StudyPlannerAgent(llm=mock_llm, registry=self.registry, memory=self.task_memory)
        result = agent.run("Create my schedule")

        self.assertEqual(result.status, "error")
        self.assertNotIn("gsk_SECRET", result.final_response)
        self.assertIn("[REDACTED_API_KEY]", result.final_response)

    # ------------------------------------------------------------------
    # 8. Sensitive Data Masking Utility
    # ------------------------------------------------------------------
    def test_08_sensitive_data_scrubbing_utility(self):
        """Test 8: mask_sensitive_data scrubs API keys, Bearer tokens, and password fields."""
        text = "Failed with gsk_abcdef123456789 and Bearer secret_token_xyz_987 and password='mypassword123'"
        sanitized = mask_sensitive_data(text)

        self.assertNotIn("gsk_abcdef", sanitized)
        self.assertNotIn("secret_token_xyz", sanitized)
        self.assertNotIn("mypassword123", sanitized)
        self.assertIn("[REDACTED_API_KEY]", sanitized)
        self.assertIn("[REDACTED_TOKEN]", sanitized)
        self.assertIn("[REDACTED_PASSWORD]", sanitized)

    # ------------------------------------------------------------------
    # 9. Approval Replay Conflict Protection
    # ------------------------------------------------------------------
    def test_09_approval_conflict_on_replay(self):
        """Test 9: Re-approving an executed request or re-rejecting a rejected request returns False/Conflict."""
        manager = ApprovalManager(file_path=self.approvals_file)
        req = manager.create_approval(
            action_type="cancel_session",
            reason="Cancel DSA session",
            proposed_action={"task": "DSA"},
        )
        # First rejection succeeds
        ok1, _, updated = manager.reject(req.approval_id)
        self.assertTrue(ok1)
        self.assertEqual(updated.status.value, "rejected")

        # Second rejection attempt should fail gracefully
        ok2, msg2, _ = manager.reject(req.approval_id)
        self.assertFalse(ok2)
        self.assertIn("already", msg2.lower())

    # ------------------------------------------------------------------
    # 10. Infeasible Schedule Feasibility & Warning Reporting
    # ------------------------------------------------------------------
    def test_10_scheduling_infeasible_warning_reporting(self):
        """Test 10: Task that exceeds daily hours capacity before deadline flags is_feasible=False with warnings."""
        mem = TaskMemory()
        # Task due tomorrow requiring 20 hours when daily limit is 4 hours
        huge_task = Task(name="Massive Project", due=date(2026, 8, 28), estimated_hours=20.0, priority=Priority.HIGH)
        mem.add(huge_task)

        schedule = build_schedule(memory=mem, start_date=date(2026, 8, 27), daily_hours=4.0)
        self.assertFalse(schedule.is_feasible)
        self.assertGreater(len(schedule.warnings), 0)

    # ------------------------------------------------------------------
    # 11. Conflict Detection & Safe Resolution
    # ------------------------------------------------------------------
    def test_11_conflict_detection_and_resolution(self):
        """Test 11: Detects collision and resolves non-overlapping schedule cleanly."""
        s1 = TimeSlot(start_time="18:00", end_time="19:00", task_name="DSA Revision")
        s2 = TimeSlot(start_time="18:30", end_time="19:30", task_name="DBMS Practice")

        conflict_res = detect_conflicts(s2, [s1])
        self.assertTrue(conflict_res.has_conflict)

        resolution = resolve_schedule_conflict(s2, [s1])
        self.assertTrue(resolution.success)
        self.assertEqual(resolution.status, "resolved")
        self.assertEqual(len(resolution.resolved_schedule), 2)

    # ------------------------------------------------------------------
    # 12. REST API Uniform Error Format on 404
    # ------------------------------------------------------------------
    def test_12_rest_api_uniform_error_response_404(self):
        """Test 12: GET on non-existent resource returns 404 with standard ErrorResponse JSON."""
        client = TestClient(app)
        res = client.get("/api/traces/non-existent-trace-id-12345")
        self.assertEqual(res.status_code, 404)
        data = res.json()
        self.assertFalse(data["success"])
        self.assertEqual(data["error"]["code"], "NOT_FOUND")
        self.assertIn("not found", data["error"]["message"].lower())

    # ------------------------------------------------------------------
    # 13. REST API Uniform Error Format on 422
    # ------------------------------------------------------------------
    def test_13_rest_api_uniform_error_response_422(self):
        """Test 13: POST with invalid payload parameters returns 422 with VALIDATION_ERROR code."""
        client = TestClient(app)
        # Empty payload missing required fields
        res = client.post("/api/tasks", json={})
        self.assertEqual(res.status_code, 422)
        data = res.json()
        self.assertFalse(data["success"])
        self.assertEqual(data["error"]["code"], "VALIDATION_ERROR")

    # ------------------------------------------------------------------
    # 14. Empty Data Resilience
    # ------------------------------------------------------------------
    def test_14_empty_data_resilience(self):
        """Test 14: Executing operations against empty memory, tasks, and approvals works gracefully."""
        mock_llm = MagicMock()
        mock_llm.generate.side_effect = [
            _make_tool_call("list_tasks", {}),
            _make_text_response("You have no pending tasks scheduled."),
        ]

        agent = StudyPlannerAgent(llm=mock_llm, registry=self.registry, memory=self.task_memory)
        result = agent.run("What are my study tasks?")

        self.assertEqual(result.status, "completed")
        self.assertIn("no pending tasks", result.final_response)

    # ------------------------------------------------------------------
    # 15. No False Success on Tool Failure
    # ------------------------------------------------------------------
    def test_15_no_fake_success_on_tool_failure(self):
        """Test 15: If tool fails, error observation is preserved in execution trace."""
        mock_llm = MagicMock()
        mock_llm.generate.side_effect = [
            _make_tool_call("add_task", {"name": "", "due": "bad-date", "estimated_hours": -2}),
            _make_text_response("I could not create the task because the parameters were invalid."),
        ]

        agent = StudyPlannerAgent(llm=mock_llm, registry=self.registry, memory=self.task_memory)
        result = agent.run("Add invalid task")

        self.assertEqual(result.status, "completed")
        self.assertFalse(result.trace[0].success)
        self.assertIn("could not create", result.final_response)

    # ------------------------------------------------------------------
    # 16. Success Path Remains Fully Operational
    # ------------------------------------------------------------------
    def test_16_success_path_remains_operational(self):
        """Test 16: Normal multi-step study planning executes flawlessly end-to-end."""
        mock_llm = MagicMock()
        resp1 = _make_tool_call("add_task", {"name": "DSA", "due": "2026-08-28", "estimated_hours": 2.0, "priority": "high"})
        resp2 = _make_tool_call("schedule_tasks", {"start_date": "2026-08-27", "daily_hours": 3.0})
        resp3 = _make_text_response("Your 2-hour DSA study session is scheduled for 2026-08-27.")
        mock_llm.generate.side_effect = [resp1, resp2, resp3]

        agent = StudyPlannerAgent(llm=mock_llm, registry=self.registry, memory=self.task_memory)
        result = agent.run("Add DSA for 2 hours and schedule it tomorrow.")

        self.assertEqual(result.status, "completed")
        self.assertEqual(result.steps_taken, 3)
        self.assertEqual(len(self.task_memory.get_all()), 1)


if __name__ == "__main__":
    unittest.main()
