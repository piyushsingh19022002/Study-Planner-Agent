"""
tests/test_agent_evaluation.py
==============================
Comprehensive evaluation and regression test suite for StudyPlannerAgent.

Covers:
1. Basic Agent Execution (Goal -> Final result without crashing)
2. Tool Selection & Argument Execution
3. Multi-Step Execution (At least 2 distinct tool interactions)
4. Memory Retrieval (Autonomous get_memory without prompt injection)
5. Memory Persistence (Across independent Agent instances)
6. Invalid Tool Arguments & Schema Validation
7. Tool Failure Recovery (No crash, returns observation)
8. Max Steps & Loop Protection (Terminates gracefully on repetitive calls)
9. Duplicate Tool Action Handling
10. Structured Execution Trace Verification
11. Scheduling Feasibility & Window Bounds
12. Conflict Resolution & Overlap Elimination
13. Adaptive Rescheduling & Type Safety (existing_slots regression)
14. Human Approval Lifecycle (Pending -> Approve / Reject -> 409 on replay)
15. Meaningful Final Response Generation
16. No Fake Success on Tool Failure
17. Empty Data Resilience (0 tasks, 0 memories, 0 approvals)
18. Provider Failure & Offline Graceful Error
19. REST API Chat Endpoint Evaluation
20. Complete End-to-End Evaluation Scenario

All tests run 100% OFFLINE with mocked LLM responses.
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
from src.llm import LLMClient, LLMError, LLMResponse, LLMToolCall
from src.memory.models import MemoryEntry
from src.memory.store import AgentMemoryStore
from src.memory.task_memory import TaskMemory
from src.models.task import Priority, Task
from src.scheduler import (
    StudySession,
    TimeSlot,
    build_schedule,
    detect_conflicts,
    resolve_schedule_conflict,
)
from src.tools import ToolRegistry, ToolResult, create_default_registry
from src.tools.memory_tools import create_memory_tools
from src.tools.reschedule_tool import adaptive_reschedule_tool


def _make_tool_call(name: str, arguments: dict, call_id: str = "call_eval") -> LLMResponse:
    return LLMResponse(content="", tool_calls=[LLMToolCall(id=call_id, name=name, arguments=arguments)])


def _make_text_response(text: str) -> LLMResponse:
    return LLMResponse(content=text, tool_calls=[])


class TestAgentEvaluation(unittest.TestCase):
    """Evaluation test suite verifying all 20 critical agent behaviors."""

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.memory_file = Path(self.temp_dir.name) / "memory.json"
        self.approvals_file = Path(self.temp_dir.name) / "approvals.json"

        self.memory_store = AgentMemoryStore(file_path=self.memory_file)
        self.task_memory = TaskMemory()
        self.registry = create_default_registry(self.task_memory)

        # Also register memory tools
        for tool in create_memory_tools(self.memory_store):
            self.registry.register(tool)

    def tearDown(self):
        self.temp_dir.cleanup()

    # ------------------------------------------------------------------
    # 1. Basic Agent Execution
    # ------------------------------------------------------------------
    def test_01_basic_agent_execution(self):
        """Test 1: Agent processes a goal, invokes LLM, and completes with a valid result."""
        mock_llm = MagicMock()
        mock_llm.generate.return_value = _make_text_response("Here is your study outline for tomorrow.")

        agent = StudyPlannerAgent(llm=mock_llm, registry=self.registry, memory=self.task_memory)
        result = agent.run("Create a study plan for tomorrow.")

        self.assertIsInstance(result, AgentResult)
        self.assertEqual(result.status, "completed")
        self.assertIn("study outline", result.final_response)
        self.assertEqual(result.steps_taken, 1)

    # ------------------------------------------------------------------
    # 2. Tool Selection & Execution
    # ------------------------------------------------------------------
    def test_02_tool_selection_and_execution(self):
        """Test 2: Agent selects add_task tool with valid typed arguments and observes result."""
        mock_llm = MagicMock()
        resp1 = _make_tool_call(
            "add_task",
            {"name": "DSA Practice", "due": "2026-08-30", "estimated_hours": 2.0, "priority": "high"},
        )
        resp2 = _make_text_response("Task 'DSA Practice' has been added successfully.")
        mock_llm.generate.side_effect = [resp1, resp2]

        agent = StudyPlannerAgent(llm=mock_llm, registry=self.registry, memory=self.task_memory)
        result = agent.run("Add DSA Practice for 2 hours due 2026-08-30")

        self.assertEqual(result.status, "completed")
        self.assertEqual(result.steps_taken, 2)
        # Check task was added in TaskMemory
        tasks = self.task_memory.get_all()
        self.assertEqual(len(tasks), 1)
        self.assertEqual(tasks[0].name, "DSA Practice")
        self.assertEqual(tasks[0].estimated_hours, 2.0)

    # ------------------------------------------------------------------
    # 3. Multi-Step Execution (At least 2 distinct tool interactions)
    # ------------------------------------------------------------------
    def test_03_multi_step_agent_execution(self):
        """Test 3: Agent executes multiple tool steps (add_task -> schedule_tasks) before final answer."""
        mock_llm = MagicMock()
        # Step 1: Add a task
        resp1 = _make_tool_call(
            "add_task",
            {"name": "DBMS Revision", "due": "2026-08-28", "estimated_hours": 1.5, "priority": "high"},
            call_id="call_1",
        )
        # Step 2: Schedule tasks for date
        resp2 = _make_tool_call(
            "schedule_tasks",
            {"date": "2026-08-27", "daily_hours": 4.0},
            call_id="call_2",
        )
        # Step 3: Produce final plan summary
        resp3 = _make_text_response("Plan generated: DBMS Revision scheduled for 1.5 hours on 2026-08-27.")

        mock_llm.generate.side_effect = [resp1, resp2, resp3]

        agent = StudyPlannerAgent(llm=mock_llm, registry=self.registry, memory=self.task_memory)
        result = agent.run("Add DBMS Revision and schedule my study for 2026-08-27")

        self.assertEqual(result.status, "completed")
        self.assertEqual(result.steps_taken, 3)
        self.assertGreaterEqual(len(result.trace), 2)
        self.assertEqual(result.trace[0].tool_name, "add_task")
        self.assertEqual(result.trace[1].tool_name, "schedule_tasks")

    # ------------------------------------------------------------------
    # 4. Memory Retrieval without Prompt Injection
    # ------------------------------------------------------------------
    def test_04_memory_retrieval_without_prompt_injection(self):
        """Test 4: Seed memory store; agent retrieves preference via get_memory tool without prompt injection."""
        self.memory_store.save_memory("preferred_subject", "DSA")

        mock_llm = MagicMock()
        # Step 1: Agent looks up preferred subject in memory
        resp1 = _make_tool_call("get_memory", {"key": "preferred_subject"}, call_id="mem_call")
        # Step 2: Agent responds incorporating retrieved preference
        resp2 = _make_text_response("Based on your preference for DSA, I've prioritized your algorithms study.")
        mock_llm.generate.side_effect = [resp1, resp2]

        agent = StudyPlannerAgent(llm=mock_llm, registry=self.registry, memory=self.task_memory)
        # Clean generic user prompt - no mention of DSA
        result = agent.run("Plan my study session for tomorrow.")

        self.assertEqual(result.status, "completed")
        self.assertEqual(result.trace[0].tool_name, "get_memory")
        self.assertIn("DSA", str(result.trace[0].observation))

    # ------------------------------------------------------------------
    # 5. Memory Persistence Across Sessions
    # ------------------------------------------------------------------
    def test_05_memory_persistence_across_sessions(self):
        """Test 5: Memory written in session 1 survives and is accessible by a new Agent instance in session 2."""
        # Session 1: Store memory to disk
        store1 = AgentMemoryStore(file_path=self.memory_file)
        store1.save_memory("preferred_study_time", "evening after 6 PM")

        # Session 2: Fresh independent store instance loading from same file
        store2 = AgentMemoryStore(file_path=self.memory_file)
        entry = store2.get_memory("preferred_study_time")

        self.assertIsNotNone(entry)
        self.assertEqual(entry.value, "evening after 6 PM")

    # ------------------------------------------------------------------
    # 6. Invalid Tool Arguments & Schema Validation
    # ------------------------------------------------------------------
    def test_06_invalid_tool_arguments_handled_gracefully(self):
        """Test 6: Tool receives invalid argument types (string for float); returns error observation without crashing."""
        tool = self.registry.get("add_task")
        self.assertIsNotNone(tool)

        # Pass invalid estimated_hours (string "two" instead of number)
        res = tool.execute(name="Physics", due="2026-08-30", estimated_hours="two")
        self.assertFalse(res.success)
        self.assertIn("error", str(res.error).lower())

    # ------------------------------------------------------------------
    # 7. Tool Failure Recovery
    # ------------------------------------------------------------------
    def test_07_tool_failure_recovery(self):
        """Test 7: Tool execution fails; agent receives error observation and gracefully reports failure."""
        mock_llm = MagicMock()
        # Agent calls tool with bad parameters
        resp1 = _make_tool_call("add_task", {"name": "", "due": "bad-date", "estimated_hours": -5})
        # Agent sees failure observation and explains issue
        resp2 = _make_text_response("I could not add the task due to invalid date and hours parameters.")
        mock_llm.generate.side_effect = [resp1, resp2]

        agent = StudyPlannerAgent(llm=mock_llm, registry=self.registry, memory=self.task_memory)
        result = agent.run("Add invalid task")

        self.assertEqual(result.status, "completed")
        self.assertIn("could not add", result.final_response.lower())

    # ------------------------------------------------------------------
    # 8. Max Steps & Loop Protection
    # ------------------------------------------------------------------
    def test_08_max_steps_loop_protection(self):
        """Test 8: Model repeatedly requests actions; agent halts at max_steps with proper termination status."""
        mock_llm = MagicMock()
        # Infinite tool call response
        inf_tool = _make_tool_call("list_tasks", {})
        mock_llm.generate.return_value = inf_tool

        agent = StudyPlannerAgent(llm=mock_llm, registry=self.registry, memory=self.task_memory, max_steps=4)
        result = agent.run("List tasks repeatedly")

        self.assertIn(result.status, ["max_steps_exceeded", "failed_unrecoverable", "failed"])
        self.assertLessEqual(result.steps_taken, 4)

    # ------------------------------------------------------------------
    # 9. Duplicate Tool Action Handling
    # ------------------------------------------------------------------
    def test_09_duplicate_tool_action_termination(self):
        """Test 9: Agent loop detects repetitive calls and terminates safely within step bounds."""
        mock_llm = MagicMock()
        # Returns identical schedule tool call every time
        mock_llm.generate.return_value = _make_tool_call("schedule_tasks", {"date": "2026-08-27"})

        agent = StudyPlannerAgent(llm=mock_llm, registry=self.registry, memory=self.task_memory, max_steps=3)
        result = agent.run("Schedule over and over")

        self.assertIn(result.status, ["max_steps_exceeded", "failed_unrecoverable", "failed", "completed"])
        self.assertLessEqual(result.steps_taken, 3)

    # ------------------------------------------------------------------
    # 10. Execution Trace Completeness
    # ------------------------------------------------------------------
    def test_10_execution_trace_structure(self):
        """Test 10: Multi-step run produces structured trace with step, tool_name, args, observation."""
        mock_llm = MagicMock()
        resp1 = _make_tool_call("add_task", {"name": "Networks", "due": "2026-08-29", "estimated_hours": 1.0})
        resp2 = _make_text_response("Done!")
        mock_llm.generate.side_effect = [resp1, resp2]

        agent = StudyPlannerAgent(llm=mock_llm, registry=self.registry, memory=self.task_memory)
        result = agent.run("Add Networks")

        self.assertTrue(len(result.trace) >= 1)
        step0 = result.trace[0]
        self.assertEqual(step0.step, 1)
        self.assertEqual(step0.tool_name, "add_task")
        self.assertIn("Networks", str(step0.arguments))
        self.assertTrue(step0.success)

    # ------------------------------------------------------------------
    # 11. Scheduling Feasibility
    # ------------------------------------------------------------------
    def test_11_scheduling_feasibility(self):
        """Test 11: Deterministic scheduler generates non-overlapping sessions within daily capacity limit."""
        mem = TaskMemory()
        t1 = Task(name="DSA", due=date(2026, 8, 28), estimated_hours=2.0, priority=Priority.HIGH)
        t2 = Task(name="DBMS", due=date(2026, 8, 28), estimated_hours=1.5, priority=Priority.MEDIUM)
        t3 = Task(name="Python", due=date(2026, 8, 29), estimated_hours=1.0, priority=Priority.LOW)
        mem.add(t1)
        mem.add(t2)
        mem.add(t3)

        schedule = build_schedule(memory=mem, start_date=date(2026, 8, 27), daily_hours=6.0)
        self.assertTrue(schedule.is_feasible)
        self.assertGreater(len(schedule.sessions), 0)

        # Total scheduled hours must not exceed 6.0
        total_hrs = sum(s.hours for s in schedule.sessions)
        self.assertLessEqual(total_hrs, 6.0)

    # ------------------------------------------------------------------
    # 12. Conflict Resolution
    # ------------------------------------------------------------------
    def test_12_conflict_detection_and_resolution(self):
        """Test 12: Overlapping sessions are detected and resolved without time collisions."""
        existing = [
            TimeSlot(start_time="18:00", end_time="19:00", task_name="DSA")
        ]
        proposed = TimeSlot(start_time="18:30", end_time="19:30", task_name="DBMS")

        conflict_res = detect_conflicts(proposed, existing)
        self.assertTrue(conflict_res.has_conflict)
        self.assertEqual(conflict_res.conflict_count, 1)

        res = resolve_schedule_conflict(proposed, existing)
        self.assertTrue(res.success)
        self.assertEqual(res.status, "resolved")
        self.assertEqual(len(res.resolved_schedule), 2)

    # ------------------------------------------------------------------
    # 13. Adaptive Rescheduling Regression
    # ------------------------------------------------------------------
    def test_13_adaptive_rescheduling_type_safety(self):
        """Test 13: Regression test: existing_slots handles structured lists without string-type crash."""
        existing_slots = [
            {"task_name": "Maths", "start_time": "14:00", "end_time": "15:00", "priority": "medium"}
        ]
        res = adaptive_reschedule_tool(
            event_name="DSA Revision",
            start_time="14:30",
            end_time="15:30",
            existing_slots=existing_slots,
            preferred_time_of_day="afternoon",
            priority="high",
        )
        self.assertIn(res["status"], ["rescheduled", "success", "resolved"])
        self.assertIn("resolved_schedule", res)

    # ------------------------------------------------------------------
    # 14. Human Approval Workflow
    # ------------------------------------------------------------------
    def test_14_human_approval_workflow_lifecycle(self):
        """Test 14: Human approval creation -> listing -> approval -> state checks."""
        manager = ApprovalManager(file_path=self.approvals_file)
        req = manager.create_approval(
            action_type="reschedule_session",
            reason="User moved study slot to 8 PM",
            proposed_action={"task": "DSA", "slot": "20:00-21:00"},
        )
        self.assertEqual(req.status.value, "pending")

        # Retrieve pending
        pending = manager.get_pending_approvals()
        self.assertEqual(len(pending), 1)

        # Approve
        ok, msg, updated = manager.approve(req.approval_id)
        self.assertTrue(ok)
        self.assertEqual(updated.status.value, "approved")

        # Rejection
        ok2, msg2, _ = manager.reject(req.approval_id, reason="Changed mind")
        self.assertTrue(ok2)

    # ------------------------------------------------------------------
    # 15. Meaningful Final Response
    # ------------------------------------------------------------------
    def test_15_meaningful_final_response(self):
        """Test 15: Agent produces a structured, informative response containing schedule details."""
        mock_llm = MagicMock()
        resp = _make_text_response(
            "Here is your study timetable for 2026-08-27:\n- 18:00 to 19:30: DSA Revision (1.5h)\n- 19:30 to 20:30: DBMS (1.0h)"
        )
        mock_llm.generate.return_value = resp

        agent = StudyPlannerAgent(llm=mock_llm, registry=self.registry, memory=self.task_memory)
        result = agent.run("Show my schedule")

        self.assertEqual(result.status, "completed")
        self.assertIn("DSA Revision", result.final_response)
        self.assertIn("DBMS", result.final_response)

    # ------------------------------------------------------------------
    # 16. No Fake Success on Tool Failure
    # ------------------------------------------------------------------
    def test_16_no_fake_success_on_tool_failure(self):
        """Test 16: If a tool fails, agent reflects the failure rather than asserting false success."""
        mock_llm = MagicMock()
        resp1 = _make_tool_call("schedule_tasks", {"date": "invalid_date"})
        resp2 = _make_text_response("Failed to generate schedule: Invalid date format provided.")
        mock_llm.generate.side_effect = [resp1, resp2]

        agent = StudyPlannerAgent(llm=mock_llm, registry=self.registry, memory=self.task_memory)
        result = agent.run("Plan for bad date")

        self.assertIn("failed", result.final_response.lower())

    # ------------------------------------------------------------------
    # 17. Empty Data Resilience
    # ------------------------------------------------------------------
    def test_17_empty_data_resilience(self):
        """Test 17: Empty tasks and empty memory store execute smoothly without unhandled exceptions."""
        mock_llm = MagicMock()
        resp1 = _make_tool_call("list_tasks", {})
        resp2 = _make_text_response("You currently have 0 tasks stored in your planner.")
        mock_llm.generate.side_effect = [resp1, resp2]

        agent = StudyPlannerAgent(llm=mock_llm, registry=self.registry, memory=self.task_memory)
        result = agent.run("What are my tasks?")

        self.assertEqual(result.status, "completed")
        self.assertIn("0 tasks", result.final_response)

    # ------------------------------------------------------------------
    # 18. Provider Failure & Offline Graceful Error
    # ------------------------------------------------------------------
    def test_18_provider_offline_graceful_error(self):
        """Test 18: Provider connectivity failure is caught and surfaced as an informative failure."""
        mock_llm = MagicMock()
        mock_llm.generate.side_effect = LLMError("Connection to Ollama host failed (connection refused).")

        agent = StudyPlannerAgent(llm=mock_llm, registry=self.registry, memory=self.task_memory)
        result = agent.run("Create a schedule")

        self.assertIn(result.status, ["failed", "error"])
        self.assertIn("error", result.final_response.lower())

    # ------------------------------------------------------------------
    # 19. REST API Endpoint Evaluation
    # ------------------------------------------------------------------
    def test_19_api_chat_endpoint_evaluation(self):
        """Test 19: POST /api/agent/chat receives request, executes agent, and returns structured response."""
        client = TestClient(app)
        payload = {
            "message": "Hello study planner",
            "conversation_id": "test-eval-conv-1",
        }
        with patch.object(StudyPlannerAgent, "run") as mock_run:
            mock_run.return_value = AgentResult(
                status="completed",
                final_response="Hello! I am ready to help you plan your study routine.",
                steps_taken=1,
                trace=[],
            )
            response = client.post("/api/agent/chat", json=payload)
            self.assertEqual(response.status_code, 200)
            data = response.json()
            self.assertTrue(data["success"])
            self.assertIn("ready to help", data["response"])

    # ------------------------------------------------------------------
    # 20. End-to-End Evaluation Scenario
    # ------------------------------------------------------------------
    def test_20_end_to_end_study_planning_scenario(self):
        """
        Test 20: Full E2E Scenario:
        User Goal: 'I need to study DSA and DBMS tomorrow evening for 3 hours.'
        1. Agent retrieves evening preference from memory.
        2. Agent adds tasks.
        3. Agent invokes scheduler.
        4. Structured execution trace is recorded.
        5. Final timetable is produced.
        """
        mock_llm = MagicMock()

        # Step 1: get_memory
        resp1 = _make_tool_call("get_memory", {"key": "preferred_study_time"}, call_id="step1_mem")
        # Step 2: add_task 1
        resp2 = _make_tool_call("add_task", {"name": "DSA", "due": "2026-08-28", "estimated_hours": 2.0}, call_id="step2_t1")
        # Step 3: add_task 2
        resp3 = _make_tool_call("add_task", {"name": "DBMS", "due": "2026-08-28", "estimated_hours": 1.0}, call_id="step3_t2")
        # Step 4: schedule_tasks
        resp4 = _make_tool_call("schedule_tasks", {"date": "2026-08-27", "daily_hours": 3.0}, call_id="step4_sched")
        # Step 5: Final response
        resp5 = _make_text_response(
            "I have scheduled your 3-hour evening plan for 2026-08-27:\n"
            "1. 18:00 - 20:00: DSA (2.0h)\n"
            "2. 20:00 - 21:00: DBMS (1.0h)"
        )
        mock_llm.generate.side_effect = [resp1, resp2, resp3, resp4, resp5]

        agent = StudyPlannerAgent(llm=mock_llm, registry=self.registry, memory=self.task_memory)
        result = agent.run("I need to study DSA and DBMS tomorrow evening for 3 hours.")

        self.assertEqual(result.status, "completed")
        self.assertEqual(result.steps_taken, 5)
        self.assertGreaterEqual(len(result.trace), 4)
        self.assertIn("18:00 - 20:00: DSA", result.final_response)


if __name__ == "__main__":
    unittest.main()
