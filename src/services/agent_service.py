"""
src/services/agent_service.py
=============================
Service layer bridging the REST API to the Study Planner Agent,
Task Memory, Schedulers, Approval Manager, and Tracing subsystem.

Ensures thin route handlers by encapsulating multi-turn session resolution,
agent execution, trace caching, and direct tool delegation.
"""

from __future__ import annotations

import uuid
from datetime import date, datetime, timezone
from typing import Any

from src.agent import StudyPlannerAgent
from src.agent.trace import ExecutionTrace
from src.approval.manager import ApprovalManager
from src.approval.models import ApprovalActionType, ApprovalRequest, ApprovalStatus
from src.config.settings import settings
from src.llm import LLMClient
from src.memory.conversation import ConversationHistory
from src.memory.store import AgentMemoryStore
from src.memory.task_memory import TaskMemory
from src.models.task import Priority, Task
from src.scheduler.scheduler import build_schedule
from src.tools.registry import create_default_registry


class AgentService:
    """
    Singleton / dependency service orchestrating Study Planner Agent operations for the REST API.
    """

    def __init__(
        self,
        task_memory: TaskMemory | None = None,
        memory_store: AgentMemoryStore | None = None,
        approval_manager: ApprovalManager | None = None,
        llm: LLMClient | None = None,
    ) -> None:
        self.task_memory = task_memory if task_memory is not None else TaskMemory()
        self.memory_store = memory_store if memory_store is not None else AgentMemoryStore(file_path=settings.memory_file_path)
        self.approval_manager = approval_manager if approval_manager is not None else ApprovalManager(file_path=settings.approvals_file_path)
        self.llm = llm if llm is not None else LLMClient()

        # In-memory session tracking for active multi-turn conversations
        self._conversations: dict[str, ConversationHistory] = {}
        # In-memory execution trace storage for trace inspections
        self._traces: dict[str, ExecutionTrace] = {}

    def get_or_create_conversation(self, conversation_id: str | None = None) -> ConversationHistory:
        """Retrieve existing ConversationHistory by ID or create a fresh one."""
        if not conversation_id or not conversation_id.strip():
            cid = str(uuid.uuid4())
            conv = ConversationHistory(conversation_id=cid, max_messages=settings.conversation_max_messages)
            self._conversations[cid] = conv
            return conv

        cid = conversation_id.strip()
        if cid not in self._conversations:
            self._conversations[cid] = ConversationHistory(conversation_id=cid, max_messages=settings.conversation_max_messages)
        return self._conversations[cid]

    def chat(self, message: str, conversation_id: str | None = None) -> dict[str, Any]:
        """
        Execute an agent reasoning turn for the given user message.

        Parameters
        ----------
        message         : Natural language prompt from the user
        conversation_id : Optional conversation session identifier

        Returns
        -------
        dict containing success, response, status, conversation_id, trace_id, pending_approval
        """
        conv = self.get_or_create_conversation(conversation_id)
        registry = create_default_registry(
            memory=self.task_memory,
            memory_store=self.memory_store,
            approval_manager=self.approval_manager,
        )

        agent = StudyPlannerAgent(
            llm=self.llm,
            registry=registry,
            task_memory=self.task_memory,
            memory_store=self.memory_store,
            approval_manager=self.approval_manager,
            conversation=conv,
        )

        result = agent.run(message)

        # Cache the execution trace for trace API lookups
        trace_id = None
        if result.execution_trace:
            trace_id = result.execution_trace.trace_id
            self._traces[trace_id] = result.execution_trace

        pending_app = None
        if result.pending_approval is not None:
            pending_app = (
                result.pending_approval.to_dict()
                if hasattr(result.pending_approval, "to_dict")
                else result.pending_approval
            )

        return {
            "success": result.status != "error",
            "response": result.final_response,
            "status": result.status,
            "conversation_id": conv.conversation_id,
            "trace_id": trace_id,
            "pending_approval": pending_app,
        }

    def get_schedule(self, target_date: date | str | None = None) -> dict[str, Any]:
        """
        Query and build current study schedule from TaskMemory.
        """
        start_d = date.today()
        if target_date is not None:
            if isinstance(target_date, str):
                try:
                    start_d = date.fromisoformat(target_date.strip())
                except ValueError:
                    start_d = date.today()
            elif isinstance(target_date, date):
                start_d = target_date

        sched_res = build_schedule(
            self.task_memory,
            start_date=start_d,
            daily_hours=settings.default_daily_hours,
        )

        sessions_data = []
        for s in sched_res.sessions:
            if target_date is None or s.date == start_d:
                # Look up task in memory for priority if available
                p_val = "medium"
                if s.task_id in self.task_memory:
                    try:
                        p_val = self.task_memory.get(s.task_id).priority.value
                    except Exception:
                        pass

                sessions_data.append({
                    "task_id": s.task_id,
                    "task_name": s.task_name,
                    "date": s.date.isoformat(),
                    "hours": s.hours,
                    "priority": p_val,
                })

        return {
            "date": start_d.isoformat(),
            "feasible": sched_res.is_feasible,
            "sessions": sessions_data,
            "warnings": sched_res.warnings,
        }

    def list_tasks(self) -> list[dict[str, Any]]:
        """Return all study tasks stored in TaskMemory."""
        tasks = self.task_memory.get_all()
        return [
            {
                "id": t.id,
                "name": t.name,
                "due": t.due.isoformat(),
                "estimated_hours": t.estimated_hours,
                "priority": t.priority.value,
                "status": t.status.value,
            }
            for t in tasks
        ]

    def create_task(
        self,
        name: str,
        due: str | date,
        estimated_hours: float,
        priority: str = "medium",
    ) -> dict[str, Any]:
        """Create and store a study task in TaskMemory."""
        due_d = date.fromisoformat(due.strip()) if isinstance(due, str) else due
        p_enum = Priority.MEDIUM
        for p in Priority:
            if p.value.lower() == str(priority).strip().lower():
                p_enum = p
                break

        task = Task(
            name=name.strip(),
            due=due_d,
            estimated_hours=float(estimated_hours),
            priority=p_enum,
        )
        self.task_memory.add(task)
        return {
            "id": task.id,
            "name": task.name,
            "due": task.due.isoformat(),
            "estimated_hours": task.estimated_hours,
            "priority": task.priority.value,
            "status": task.status.value,
        }

    def list_approvals(self, conversation_id: str | None = None) -> list[dict[str, Any]]:
        """List active pending approval requests."""
        pending = self.approval_manager.get_pending_approvals(conversation_id=conversation_id)
        return [p.to_dict() for p in pending]

    def approve_action(self, approval_id: str) -> tuple[bool, str, dict[str, Any] | None]:
        """
        Approve and execute a pending approval request.
        """
        req = self.approval_manager.get_approval(approval_id)
        if not req:
            return False, f"Approval request '{approval_id}' not found.", None

        ok, msg, approved_req = self.approval_manager.approve(approval_id)
        if not ok or approved_req is None:
            return False, msg, req.to_dict()

        # Execute stored proposal deterministically
        registry = create_default_registry(
            memory=self.task_memory,
            memory_store=self.memory_store,
            approval_manager=self.approval_manager,
        )
        agent = StudyPlannerAgent(
            llm=self.llm,
            registry=registry,
            task_memory=self.task_memory,
            memory_store=self.memory_store,
            approval_manager=self.approval_manager,
        )

        exec_msg = agent._execute_stored_proposal(approved_req)
        self.approval_manager.mark_executed(approval_id)

        return True, f"Approval '{approval_id}' approved and executed successfully. {exec_msg}", approved_req.to_dict()

    def reject_action(self, approval_id: str, reason: str | None = None) -> tuple[bool, str, dict[str, Any] | None]:
        """
        Reject a pending approval request.
        """
        ok, msg, req = self.approval_manager.reject(approval_id, reason=reason)
        if not ok:
            return False, msg, None
        return True, f"Approval '{approval_id}' rejected. Existing schedule remains unchanged.", req.to_dict() if req else None

    def get_trace(self, trace_id: str) -> dict[str, Any] | None:
        """
        Retrieve structured execution trace metadata by trace_id (excluding hidden reasoning).
        """
        trace = self._traces.get(trace_id)
        if not trace:
            return None
        return trace.to_dict()

    def list_memories(self) -> list[dict[str, Any]]:
        """Return safe, non-sensitive persistent memory entries."""
        entries = self.memory_store.get_all()
        return [
            {
                "key": e.key,
                "value": e.value,
                "created_at": getattr(e, "created_at", None),
            }
            for e in entries
        ]

    def clear(self) -> None:
        """Clear state for clean testing."""
        self._conversations.clear()
        self._traces.clear()
        self.approval_manager.clear()


# Shared singleton instance for default application use
default_agent_service = AgentService()
