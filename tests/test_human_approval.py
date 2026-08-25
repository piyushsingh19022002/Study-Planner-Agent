"""
tests/test_human_approval.py
============================
Comprehensive tests for the Human Approval Workflow (Commit 18).

Covers:
  1. New schedule does not require approval.
  2. Modifying an existing schedule creates PENDING approval.
  3. Pending approval pauses Agent execution (status: waiting_for_approval).
  4. Approving executes the stored action and transitions to EXECUTED.
  5. Rejecting preserves existing schedule and transitions to REJECTED.
  6. Duplicate approval request returns existing pending approval.
  7. Invalid approval ID is rejected.
  8. Already executed approval cannot execute again.
  9. Expired approval cannot execute.
  10. Approval survives across conversation turns.
  11. Multiple pending approvals require explicit selection.
  12. Adaptive rescheduling triggers approval when modifying an existing session.
  13. User Scenarios (Modification, Rejection, Adaptive Rescheduling).
"""

from __future__ import annotations

import time
from datetime import date, datetime, timedelta, timezone
from unittest.mock import MagicMock

import pytest

from src.agent.agent import StudyPlannerAgent
from src.agent.trace import TraceEventType
from src.approval.manager import ApprovalManager
from src.approval.models import ApprovalActionType, ApprovalRequest, ApprovalStatus
from src.approval.policy import is_approval_required
from src.llm.base import LLMResponse, LLMToolCall
from src.memory.conversation import ConversationHistory
from src.memory.store import AgentMemoryStore
from src.memory.task_memory import TaskMemory
from src.models.task import Priority
from src.tools.registry import create_default_registry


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


class TestApprovalModelsAndPolicy:
    """Unit tests for models, expiration, and deterministic policy."""

    def test_approval_request_lifecycle(self):
        req = ApprovalRequest(
            action_type=ApprovalActionType.RESCHEDULE_SESSION,
            reason="User moved session",
            proposed_action={"task_name": "DSA", "start_time": "8:00 PM"},
        )
        assert req.status == ApprovalStatus.PENDING
        assert req.is_pending is True
        assert req.is_expired is False

        # Expiration test
        req.expires_at = (datetime.now(timezone.utc) - timedelta(seconds=10)).isoformat()
        assert req.is_expired is True
        assert req.is_pending is False

    def test_policy_requires_approval_for_modifications(self):
        # 1. New task / schedule -> NO approval
        req_app, _, _ = is_approval_required("add_task", {"name": "DSA", "due": "2026-08-26", "estimated_hours": 1})
        assert req_app is False

        req_app, _, _ = is_approval_required("schedule_tasks", {"daily_hours": 4.0})
        assert req_app is False

        # 2. Adaptive reschedule with existing slots -> Approval REQUIRED
        req_app, _, act_type = is_approval_required(
            "adaptive_reschedule",
            {
                "event_name": "College",
                "start_time": "6:30 PM",
                "end_time": "7:30 PM",
                "existing_slots": [{"task_name": "DSA", "start_time": "6:00 PM", "end_time": "7:00 PM"}],
            }
        )
        assert req_app is True
        assert act_type == ApprovalActionType.ADAPTIVE_RESCHEDULE

        # 3. Direct request_approval -> Approval REQUIRED
        req_app, _, _ = is_approval_required(
            "request_approval",
            {"action_type": "reschedule_session", "reason": "Moving DSA", "proposed_action": {}}
        )
        assert req_app is True


class TestApprovalManager:
    """Unit tests for ApprovalManager lifecycle and duplicate prevention."""

    def test_6_duplicate_approval_prevention(self, tmp_path):
        mgr = ApprovalManager(file_path=tmp_path / "approvals.json")
        prop = {"task_name": "DSA", "old_time": "6-7 PM", "new_time": "8-9 PM"}

        app1 = mgr.create_approval(
            action_type=ApprovalActionType.RESCHEDULE_SESSION,
            reason="Move DSA session",
            proposed_action=prop,
        )

        app2 = mgr.create_approval(
            action_type=ApprovalActionType.RESCHEDULE_SESSION,
            reason="Move DSA session again",
            proposed_action=prop,
        )

        assert app1.approval_id == app2.approval_id
        assert mgr.count() == 1

    def test_7_invalid_approval_id_rejected(self):
        mgr = ApprovalManager()
        ok, msg, req = mgr.approve("invalid-id-1234")
        assert ok is False
        assert req is None
        assert "not found" in msg

    def test_8_already_executed_cannot_reexecute(self):
        mgr = ApprovalManager()
        app = mgr.create_approval(
            action_type="reschedule_session",
            reason="Move",
            proposed_action={"task": "DSA"},
        )
        mgr.approve(app.approval_id)
        mgr.mark_executed(app.approval_id)

        # Attempt to approve or execute again
        ok, msg, _ = mgr.approve(app.approval_id)
        assert ok is False
        assert "already been executed" in msg

    def test_9_expired_approval_cannot_execute(self):
        mgr = ApprovalManager()
        app = mgr.create_approval(
            action_type="reschedule_session",
            reason="Move",
            proposed_action={"task": "DSA"},
            expires_in_seconds=1,
        )
        # Manually backdate expiration
        app.expires_at = (datetime.now(timezone.utc) - timedelta(seconds=5)).isoformat()

        ok, msg, _ = mgr.approve(app.approval_id)
        assert ok is False
        assert "expired" in msg


class TestAgentHumanApprovalWorkflow:
    """Agent loop integration tests for approval pause, resume, and execution."""

    @pytest.fixture
    def setup_agent(self, tmp_path):
        task_mem = TaskMemory()
        store = AgentMemoryStore(file_path=tmp_path / "memory.json")
        approval_mgr = ApprovalManager(file_path=tmp_path / "approvals.json")
        conv = ConversationHistory()
        registry = create_default_registry(
            memory=task_mem, memory_store=store, approval_manager=approval_mgr
        )
        mock_llm = MagicMock()

        agent = StudyPlannerAgent(
            llm=mock_llm,
            registry=registry,
            task_memory=task_mem,
            memory_store=store,
            approval_manager=approval_mgr,
            conversation=conv,
            max_steps=10,
        )
        return agent, mock_llm, registry, task_mem, store, approval_mgr

    def test_1_new_schedule_does_not_require_approval(self, setup_agent):
        agent, mock_llm, _, task_mem, _, approval_mgr = setup_agent
        today = date.today()
        tomorrow_str = (today + timedelta(days=1)).isoformat()

        resp1 = _make_tool_call_response("add_task", {"name": "DSA", "due": tomorrow_str, "estimated_hours": 2})
        resp2 = _make_tool_call_response("schedule_tasks", {"start_date": tomorrow_str, "daily_hours": 2})
        resp3 = _make_text_response("Schedule created for DSA tomorrow.")
        mock_llm.generate.side_effect = [resp1, resp2, resp3]

        result = agent.run("Schedule 2 hours of DSA tomorrow")
        assert result.status == "completed"
        assert approval_mgr.count() == 0

    def test_2_and_3_modifying_existing_schedule_creates_pending_approval_and_pauses(self, setup_agent):
        agent, mock_llm, _, task_mem, _, approval_mgr = setup_agent

        # LLM calls request_approval tool for moving DSA session
        prop = {"task_name": "DSA", "old_start_time": "6:00 PM", "old_end_time": "7:00 PM", "new_start_time": "8:00 PM", "new_end_time": "9:00 PM"}
        resp1 = _make_tool_call_response(
            "request_approval",
            {
                "action_type": "reschedule_session",
                "reason": "Move DSA session from 6:00 PM to 8:00 PM.",
                "proposed_action": prop,
            }
        )
        mock_llm.generate.return_value = resp1

        result = agent.run("Move my DSA session from 6 PM to 8 PM.")

        # 1. State must pause at waiting_for_approval
        assert result.status == "waiting_for_approval"
        # 2. Steps taken must be small (paused immediately)
        assert result.steps_taken <= 2
        # 3. Pending approval request created
        assert approval_mgr.count() == 1
        pending = approval_mgr.get_pending_approvals()
        assert len(pending) == 1
        assert pending[0].status == ApprovalStatus.PENDING
        assert "Approval ID" in result.final_response

    def test_4_and_10_multi_turn_approval_execution(self, setup_agent):
        agent, mock_llm, _, _, _, approval_mgr = setup_agent

        # Turn 1: User asks to move session -> Agent pauses with PENDING approval
        prop = {"task_name": "DSA", "old_start_time": "6:00 PM", "old_end_time": "7:00 PM", "new_start_time": "8:00 PM", "new_end_time": "9:00 PM"}
        resp1 = _make_tool_call_response(
            "request_approval",
            {
                "action_type": "reschedule_session",
                "reason": "Move DSA session to 8:00 PM.",
                "proposed_action": prop,
            }
        )
        mock_llm.generate.return_value = resp1

        res1 = agent.run("Move my DSA session to 8–9 PM.")
        assert res1.status == "waiting_for_approval"
        pending_list = approval_mgr.get_pending_approvals()
        assert len(pending_list) == 1
        app_id = pending_list[0].approval_id

        # Turn 2: User says "Approve it." -> Agent resumes and executes stored proposal!
        res2 = agent.run("Approve it.")
        assert res2.status == "completed"
        assert "Approval confirmed" in res2.final_response
        assert "8:00 PM" in res2.final_response

        # Check approval record transitioned to EXECUTED
        req = approval_mgr.get_approval(app_id)
        assert req.status == ApprovalStatus.EXECUTED

    def test_5_rejection_flow_preserves_schedule(self, setup_agent):
        agent, mock_llm, _, _, _, approval_mgr = setup_agent

        # Turn 1: Create pending approval
        prop = {"task_name": "DSA", "old_start_time": "6:00 PM", "new_start_time": "8:00 PM"}
        resp1 = _make_tool_call_response(
            "request_approval",
            {
                "action_type": "reschedule_session",
                "reason": "Move DSA session to 8:00 PM.",
                "proposed_action": prop,
            }
        )
        mock_llm.generate.return_value = resp1

        agent.run("Move DSA to 8–9 PM.")

        # Turn 2: User rejects
        res2 = agent.run("Reject it.")
        assert res2.status == "completed"
        assert "Approval rejected" in res2.final_response
        assert "remains unchanged" in res2.final_response

        pending = approval_mgr.get_pending_approvals()
        assert len(pending) == 0

    def test_11_multiple_pending_approvals_require_explicit_selection(self, setup_agent):
        agent, mock_llm, _, _, _, approval_mgr = setup_agent

        # Create two distinct pending approvals
        app1 = approval_mgr.create_approval(
            action_type="reschedule_session",
            reason="Move DSA to 8 PM",
            proposed_action={"task": "DSA", "time": "8 PM"},
        )
        app2 = approval_mgr.create_approval(
            action_type="cancel_session",
            reason="Cancel DBMS session",
            proposed_action={"task": "DBMS"},
        )

        # Ambiguous "Approve it."
        res = agent.run("Approve it.")
        assert res.status == "waiting_for_approval"
        assert "Multiple changes are currently awaiting approval" in res.final_response
        assert app1.approval_id in res.final_response
        assert app2.approval_id in res.final_response

        # Explicit approval with ID
        res_explicit = agent.run(f"Approve {app1.approval_id}")
        assert res_explicit.status == "completed"
        assert "Approval confirmed" in res_explicit.final_response
        assert approval_mgr.get_approval(app1.approval_id).status == ApprovalStatus.EXECUTED
        assert approval_mgr.get_approval(app2.approval_id).status == ApprovalStatus.PENDING

    def test_12_adaptive_rescheduling_conflict_triggers_approval(self, setup_agent):
        agent, mock_llm, registry, _, _, approval_mgr = setup_agent

        # Adaptive reschedule that moves existing DSA session
        existing_slots = [
            {"task_name": "DSA", "start_time": "6:00 PM", "end_time": "7:00 PM", "priority": "HIGH", "is_fixed": False}
        ]

        resp = _make_tool_call_response(
            "adaptive_reschedule",
            {
                "event_name": "College Class",
                "start_time": "6:30 PM",
                "end_time": "7:30 PM",
                "is_fixed": True,
                "existing_slots": existing_slots,
            }
        )
        mock_llm.generate.return_value = resp

        res = agent.run("Add College Class from 6:30 to 7:30 PM and resolve conflicts.")
        assert res.status == "waiting_for_approval"
        assert approval_mgr.count() == 1
        pending = approval_mgr.get_pending_approvals()[0]
        assert pending.action_type == ApprovalActionType.ADAPTIVE_RESCHEDULE.value

    def test_required_scenario_1_move_session_and_approve(self, setup_agent):
        """Section 26: Create DSA 6-7 PM, ask to move to 8-9 PM, verify WAITING_FOR_APPROVAL, then approve."""
        agent, mock_llm, _, task_mem, _, approval_mgr = setup_agent

        # Step 1: LLM proposes moving DSA
        prop = {"task_name": "DSA", "old_start_time": "6:00 PM", "old_end_time": "7:00 PM", "new_start_time": "8:00 PM", "new_end_time": "9:00 PM"}
        resp1 = _make_tool_call_response(
            "request_approval",
            {
                "action_type": "reschedule_session",
                "reason": "Move DSA session from 6:00-7:00 PM to 8:00-9:00 PM.",
                "proposed_action": prop,
            }
        )
        mock_llm.generate.return_value = resp1

        res1 = agent.run("Move my DSA session to 8–9 PM.")
        assert res1.status == "waiting_for_approval"
        assert approval_mgr.count() == 1
        pending = approval_mgr.get_pending_approvals()[0]
        assert pending.status == ApprovalStatus.PENDING

        # Step 2: User approves
        res2 = agent.run("Approve it.")
        assert res2.status == "completed"
        assert pending.status == ApprovalStatus.EXECUTED
        assert "8:00 PM – 9:00 PM" in res2.final_response

    def test_required_scenario_2_move_session_and_reject(self, setup_agent):
        """Section 27: Create DSA 6-7 PM, ask to move to 8-9 PM, reject it, verify REJECTED and unchanged."""
        agent, mock_llm, _, _, _, approval_mgr = setup_agent

        prop = {"task_name": "DSA", "old_start_time": "6:00 PM", "old_end_time": "7:00 PM", "new_start_time": "8:00 PM", "new_end_time": "9:00 PM"}
        resp1 = _make_tool_call_response(
            "request_approval",
            {
                "action_type": "reschedule_session",
                "reason": "Move DSA session to 8:00 PM.",
                "proposed_action": prop,
            }
        )
        mock_llm.generate.return_value = resp1

        res1 = agent.run("Move DSA to 8–9 PM.")
        assert res1.status == "waiting_for_approval"
        pending = approval_mgr.get_pending_approvals()[0]

        res2 = agent.run("Reject it.")
        assert res2.status == "completed"
        assert pending.status == ApprovalStatus.REJECTED
        assert "remains unchanged" in res2.final_response

    def test_required_scenario_3_conflict_adaptive_rescheduling_approval(self, setup_agent):
        """Section 30: Conflict creates adaptive reschedule approval request, halts at WAITING_FOR_APPROVAL, executes on approve."""
        agent, mock_llm, registry, _, _, approval_mgr = setup_agent

        existing_slots = [
            {"task_name": "DSA", "start_time": "6:00 PM", "end_time": "7:00 PM", "priority": "HIGH", "is_fixed": False}
        ]

        resp = _make_tool_call_response(
            "adaptive_reschedule",
            {
                "event_name": "College Class",
                "start_time": "6:30 PM",
                "end_time": "7:30 PM",
                "is_fixed": True,
                "existing_slots": existing_slots,
            }
        )
        mock_llm.generate.return_value = resp

        # Turn 1: Conflict resolution halts at WAITING_FOR_APPROVAL
        res1 = agent.run("Add College Class (6:30-7:30 PM) and resolve conflicts.")
        assert res1.status == "waiting_for_approval"
        pending = approval_mgr.get_pending_approvals()[0]
        assert pending.status == ApprovalStatus.PENDING

        # Turn 2: User approves -> executes stored adaptive rescheduling
        res2 = agent.run("Approve it.")
        assert res2.status == "completed"
        assert pending.status == ApprovalStatus.EXECUTED
        assert "Adaptive rescheduling applied successfully" in res2.final_response
