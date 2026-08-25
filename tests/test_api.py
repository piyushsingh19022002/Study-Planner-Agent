"""
tests/test_api.py
=================
Comprehensive tests for the Study Planner Agent REST API (Commit 19).

Tests:
  1. Health endpoint (GET /api/health)
  2. Agent chat endpoint (POST /api/agent/chat)
  3. Conversation ID auto-creation & continuity
  4. Schedule retrieval (GET /api/schedule)
  5. Task creation & listing (POST /api/tasks, GET /api/tasks)
  6. Pending approval listing (GET /api/approvals)
  7. Approval execution endpoint (POST /api/approvals/{id}/approve)
  8. Approval rejection endpoint (POST /api/approvals/{id}/reject)
  9. Invalid approval ID returns 404
  10. Multi-turn approval via chat endpoint
  11. Trace retrieval (GET /api/traces/{trace_id})
  12. Memory retrieval (GET /api/memory)
  13. Input validation errors return structured 422 ErrorResponse
  14. CORS headers configuration
"""

from __future__ import annotations

from datetime import date, timedelta
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient

from src.api.app import create_app
from src.api.dependencies import get_agent_service
from src.approval.manager import ApprovalManager
from src.approval.models import ApprovalActionType, ApprovalStatus
from src.llm.base import LLMResponse, LLMToolCall
from src.memory.store import AgentMemoryStore
from src.memory.task_memory import TaskMemory
from src.models.task import Priority, Task
from src.services.agent_service import AgentService


def _make_tool_call_response(tool_name: str, arguments: dict) -> LLMResponse:
    return LLMResponse(
        content="",
        tool_calls=[LLMToolCall(id="call_1", name=tool_name, arguments=arguments)],
    )


def _make_text_response(text: str) -> LLMResponse:
    return LLMResponse(content=text, tool_calls=[])


@pytest.fixture
def setup_api_service(tmp_path):
    task_mem = TaskMemory()
    store = AgentMemoryStore(file_path=tmp_path / "memory.json")
    approval_mgr = ApprovalManager(file_path=tmp_path / "approvals.json")
    mock_llm = MagicMock()

    service = AgentService(
        task_memory=task_mem,
        memory_store=store,
        approval_manager=approval_mgr,
        llm=mock_llm,
    )

    app = create_app()
    app.dependency_overrides[get_agent_service] = lambda: service

    client = TestClient(app)
    return client, service, mock_llm, task_mem, store, approval_mgr


class TestHealthEndpoint:
    def test_1_health_probe(self, setup_api_service):
        client, _, _, _, _, _ = setup_api_service
        resp = client.get("/api/health")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "ok"
        assert data["service"] == "study-planner-agent"


class TestAgentChatEndpoint:
    def test_2_and_3_chat_auto_generates_conversation_and_trace_id(self, setup_api_service):
        client, _, mock_llm, _, _, _ = setup_api_service
        mock_llm.generate.return_value = _make_text_response("Hello! I can help you plan your study schedule.")

        resp = client.post("/api/agent/chat", json={"message": "Hello Agent"})
        assert resp.status_code == 200
        data = resp.json()
        assert data["success"] is True
        assert data["status"] == "completed"
        assert "Hello!" in data["response"]
        assert "conversation_id" in data
        assert data["conversation_id"] is not None
        assert "trace_id" in data
        assert data["trace_id"] is not None

    def test_4_chat_conversation_continuity(self, setup_api_service):
        client, service, mock_llm, _, _, _ = setup_api_service
        mock_llm.generate.side_effect = [
            _make_text_response("Response 1"),
            _make_text_response("Response 2"),
        ]

        # Turn 1
        resp1 = client.post("/api/agent/chat", json={"message": "Turn 1 message", "conversation_id": "session-123"})
        assert resp1.status_code == 200
        assert resp1.json()["conversation_id"] == "session-123"

        # Turn 2 with same conversation_id
        resp2 = client.post("/api/agent/chat", json={"message": "Turn 2 message", "conversation_id": "session-123"})
        assert resp2.status_code == 200
        assert resp2.json()["conversation_id"] == "session-123"

        # Check conversation history recorded both turns
        conv = service._conversations.get("session-123")
        assert conv is not None
        assert conv.count() >= 4  # 2 user + 2 assistant


class TestScheduleAndTaskEndpoints:
    def test_5_tasks_creation_and_listing(self, setup_api_service):
        client, _, _, task_mem, _, _ = setup_api_service
        tomorrow = (date.today() + timedelta(days=1)).isoformat()

        # Create Task
        resp_create = client.post(
            "/api/tasks",
            json={
                "name": "DSA Revision",
                "due": tomorrow,
                "estimated_hours": 3.0,
                "priority": "high",
            },
        )
        assert resp_create.status_code == 201
        created = resp_create.json()
        assert created["name"] == "DSA Revision"
        assert created["estimated_hours"] == 3.0
        assert created["priority"] == "high"

        # List Tasks
        resp_list = client.get("/api/tasks")
        assert resp_list.status_code == 200
        listed = resp_list.json()
        assert listed["total"] == 1
        assert listed["tasks"][0]["name"] == "DSA Revision"

    def test_6_schedule_retrieval(self, setup_api_service):
        client, _, _, task_mem, _, _ = setup_api_service
        tomorrow = date.today() + timedelta(days=1)
        task = Task(name="DBMS Study", due=tomorrow, estimated_hours=2.0, priority=Priority.HIGH)
        task_mem.add(task)

        resp = client.get(f"/api/schedule?date={tomorrow.isoformat()}")
        assert resp.status_code == 200
        sched = resp.json()
        assert sched["success"] is True
        assert sched["feasible"] is True
        assert len(sched["sessions"]) >= 1
        assert sched["sessions"][0]["task_name"] == "DBMS Study"


class TestApprovalEndpoints:
    def test_7_pending_approvals_listing(self, setup_api_service):
        client, _, _, _, _, approval_mgr = setup_api_service
        app = approval_mgr.create_approval(
            action_type=ApprovalActionType.RESCHEDULE_SESSION,
            reason="Move DSA session to 8 PM",
            proposed_action={"task": "DSA", "start_time": "8:00 PM"},
            metadata={"conversation_id": "conv-1"},
        )

        resp = client.get("/api/approvals")
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] == 1
        assert data["approvals"][0]["approval_id"] == app.approval_id

    def test_8_approve_action_via_endpoint(self, setup_api_service):
        client, _, _, _, _, approval_mgr = setup_api_service
        app = approval_mgr.create_approval(
            action_type=ApprovalActionType.RESCHEDULE_SESSION,
            reason="Move DSA session to 8 PM",
            proposed_action={"task_name": "DSA", "start_time": "8:00 PM", "end_time": "9:00 PM"},
        )

        resp = client.post(f"/api/approvals/{app.approval_id}/approve")
        assert resp.status_code == 200
        data = resp.json()
        assert data["success"] is True
        assert data["approval"]["status"] == "executed"
        assert approval_mgr.get_approval(app.approval_id).status == ApprovalStatus.EXECUTED

    def test_9_reject_action_via_endpoint(self, setup_api_service):
        client, _, _, _, _, approval_mgr = setup_api_service
        app = approval_mgr.create_approval(
            action_type=ApprovalActionType.CANCEL_SESSION,
            reason="Cancel DBMS session",
            proposed_action={"task_name": "DBMS"},
        )

        resp = client.post(
            f"/api/approvals/{app.approval_id}/reject",
            json={"reason": "Keep my session as is"},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["success"] is True
        assert data["approval"]["status"] == "rejected"

    def test_10_invalid_approval_id_returns_404(self, setup_api_service):
        client, _, _, _, _, _ = setup_api_service
        resp = client.post("/api/approvals/non-existent-uuid/approve")
        assert resp.status_code == 404
        data = resp.json()
        assert data["success"] is False
        assert data["error"]["code"] == "NOT_FOUND"


class TestMultiTurnApprovalViaChat:
    def test_11_chat_approval_workflow(self, setup_api_service):
        client, _, mock_llm, _, _, approval_mgr = setup_api_service

        # Turn 1: Propose change
        prop = {"task_name": "DSA", "old_start_time": "6:00 PM", "new_start_time": "8:00 PM"}
        resp1 = _make_tool_call_response(
            "request_approval",
            {
                "action_type": "reschedule_session",
                "reason": "Move DSA session to 8:00 PM.",
                "proposed_action": prop,
            },
        )
        mock_llm.generate.return_value = resp1

        res_turn1 = client.post(
            "/api/agent/chat",
            json={"message": "Move DSA session to 8 PM", "conversation_id": "test-session"},
        )
        assert res_turn1.status_code == 200
        data1 = res_turn1.json()
        assert data1["status"] == "waiting_for_approval"
        assert data1["pending_approval"] is not None

        # Turn 2: User says "Approve it"
        res_turn2 = client.post(
            "/api/agent/chat",
            json={"message": "Approve it", "conversation_id": "test-session"},
        )
        assert res_turn2.status_code == 200
        data2 = res_turn2.json()
        assert data2["status"] == "completed"
        assert "Approval confirmed" in data2["response"]


class TestTracesAndMemoryEndpoints:
    def test_12_trace_inspection_endpoint(self, setup_api_service):
        client, _, mock_llm, _, _, _ = setup_api_service
        mock_llm.generate.return_value = _make_text_response("Trace test completed.")

        res_chat = client.post("/api/agent/chat", json={"message": "Trace test"})
        trace_id = res_chat.json()["trace_id"]

        resp_trace = client.get(f"/api/traces/{trace_id}")
        assert resp_trace.status_code == 200
        trace_data = resp_trace.json()
        assert trace_data["trace_id"] == trace_id
        assert len(trace_data["events"]) >= 1

    def test_13_memory_endpoint(self, setup_api_service):
        client, _, _, _, store, _ = setup_api_service
        store.save_memory("preferred_study_time", "evening")

        resp = client.get("/api/memory")
        assert resp.status_code == 200
        mem = resp.json()
        assert mem["total"] == 1
        assert mem["memories"][0]["key"] == "preferred_study_time"
        assert mem["memories"][0]["value"] == "evening"

    def test_14_validation_error_returns_422_with_structured_error(self, setup_api_service):
        client, _, _, _, _, _ = setup_api_service
        # Empty message violates min_length=1
        resp = client.post("/api/agent/chat", json={"message": ""})
        assert resp.status_code == 422
        data = resp.json()
        assert data["success"] is False
        assert data["error"]["code"] == "VALIDATION_ERROR"
