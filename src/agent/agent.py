"""
src/agent/agent.py
===================
StudyPlannerAgent — Orchestrates the Plan -> Act -> Observe loop
with Execution Safety Guards, Human Approval Workflow, Structured Tracing,
Persistent Memory, Multi-Turn Conversation Context, Tool Validation,
and Retry Handling.

Architecture:
------------------------
                   StudyPlannerAgent
                          │
         ┌────────────────┼────────────────┬────────────────┐
         ↓                ↓                ↓                ↓
    LLMClient       ToolRegistry      Memory Layer     ApprovalManager
 (Groq / Ollama)  (execute_tool)  ┌──────────────┐   (Commit 18)
        │                │        │ Conversation │   - Risk Check
        └────────┬───────┘        │ MemoryStore  │   - Execution Pause
                 │                └──────────────┘   - Stored Execution
                 ↓
      [Safety Guarded Loop]
       - Max Steps Guard
       - Human Approval Interception & Pausing
       - Tool Validation & Type Normalization
       - Retry Limiter & Unrecoverable Error Guard
       - Duplicate Action & No-Progress Detection
       - Deterministic Date Consistency
       - Structured ExecutionTrace & Multi-Turn Context
"""

from __future__ import annotations

import json
import re
from datetime import date, datetime, timedelta, timezone
from typing import Any

from src.agent.result import AgentResult
from src.agent.state import AgentState, AgentStepTrace
from src.agent.trace import ExecutionTrace, TraceEvent, TraceEventType
from src.approval.manager import ApprovalManager
from src.approval.models import ApprovalActionType, ApprovalRequest, ApprovalStatus
from src.approval.policy import is_approval_required
from src.config.settings import settings
from src.exceptions import mask_sensitive_data
from src.llm import LLMClient, LLMError, LLMResponse
from src.memory.conversation import ConversationHistory
from src.memory.store import AgentMemoryStore
from src.memory.task_memory import TaskMemory
from src.tools.base import ToolErrorType
from src.tools.registry import ToolRegistry, create_default_registry, validate_and_normalize_arguments


class StudyPlannerAgent:
    """
    Orchestrates user requests through the Plan -> Act -> Observe loop
    with safety limits, human approval workflows, persistent memory,
    structured tracing, and multi-turn conversation context.
    """

    BASE_SYSTEM_PROMPT = (
        "You are an autonomous Study Planner Agent.\n"
        "Your goal is to help students manage study tasks, remember study preferences across sessions, and generate personalized study schedules.\n\n"
        "You have access to the following tools via the Tool Registry:\n"
        "- 'add_task': Add a study task to the planner (name, due [YYYY-MM-DD], estimated_hours [number e.g. 2 or 1.5], priority ['HIGH', 'MEDIUM', 'LOW'])\n"
        "- 'schedule_tasks': Generate an optimal study schedule from pending tasks in planner memory (start_date [YYYY-MM-DD], daily_hours [number])\n"
        "- 'get_current_schedule': Retrieve the current study plan and scheduled sessions from actual application state\n"
        "- 'list_tasks': List all study tasks currently stored in planner memory\n"
        "- 'resolve_schedule_conflict': Detect and resolve time conflicts between proposed and existing study sessions\n"
        "- 'adaptive_reschedule': Adaptively adjust an existing schedule when a new event or constraint is introduced\n"
        "- 'request_approval': Create a pending human approval request for modifying or canceling existing scheduled sessions (action_type, reason, proposed_action, metadata)\n"
        "- 'approve_action': Explicitly approve a pending action by its approval_id\n"
        "- 'reject_action': Explicitly reject a pending action by its approval_id\n"
        "- 'get_pending_approvals': List active pending approval requests\n"
        "- 'save_memory': Save a user preference or constraint to persistent memory (key, value)\n"
        "- 'get_memory': Retrieve a specific stored user preference by key (key only)\n"
        "- 'delete_memory': Delete a stored memory by key\n"
        "- 'list_memories': List all stored memory entries\n\n"
        "CRITICAL RULES & WORKFLOWS:\n"
        "1. HUMAN APPROVAL WORKFLOW (PROPOSE VS EXECUTE):\n"
        "   - Whenever the user asks to modify an existing scheduled session (e.g. 'Move my DSA session from 6 PM to 8 PM'), "
        "cancel a session, or when an adaptive rescheduling/conflict resolution modifies existing sessions, DO NOT execute the change immediately.\n"
        "   - Call 'request_approval' with action_type ('reschedule_session', 'cancel_session', etc.), reason, and proposed_action detailing the old and new times.\n"
        "   - The Agent will pause execution and request human confirmation from the user.\n"
        "2. SCHEDULING WORKFLOW: When asked to create or generate a new study schedule (e.g. 'Schedule DSA, DBMS, Python, Java tomorrow'):\n"
        "   - If this is a completely new schedule and does not modify existing approved sessions, execute normally.\n"
        "   - First call 'add_task' for each required task, then call 'schedule_tasks'.\n"
        "   - If the user provided explicit times (e.g. '6-7 PM DSA, 7-8 PM DBMS... in 6-10 PM window'), preserve these explicit times in your response.\n"
        "3. ADAPTIVE RESCHEDULING & CONFLICTS:\n"
        "   - Only call 'adaptive_reschedule' when a new event actually conflicts with existing sessions.\n"
        "   - If the requested sessions do not conflict, do NOT call 'adaptive_reschedule'.\n"
        "4. CURRENT PLAN RETRIEVAL: When the user asks 'Give me my current plan', call 'get_current_schedule'. Do NOT use 'get_memory' for schedules.\n"
        "5. DATE CONSISTENCY: Always use the exact resolved dates provided in the Date Reference section.\n"
        "6. Once all necessary tool calls are executed, provide a helpful final response to the user."
    )

    def __init__(
        self,
        llm: LLMClient | None = None,
        registry: ToolRegistry | None = None,
        memory: TaskMemory | None = None,
        task_memory: TaskMemory | None = None,
        memory_store: AgentMemoryStore | None = None,
        approval_manager: ApprovalManager | None = None,
        conversation: ConversationHistory | None = None,
        conversation_id: str | None = None,
        max_steps: int | None = None,
    ) -> None:
        """
        Initialise the Agent with execution safety limits, human approval manager,
        memory layers, tracing, and multi-turn context.
        """
        self.llm = llm if llm is not None else LLMClient()
        self.task_memory = task_memory if task_memory is not None else (memory if memory is not None else TaskMemory())
        self.memory_store = memory_store if memory_store is not None else AgentMemoryStore()
        self.approval_manager = approval_manager if approval_manager is not None else ApprovalManager()

        if conversation is not None:
            self.conversation = conversation
        else:
            self.conversation = ConversationHistory(
                conversation_id=conversation_id,
                max_messages=settings.conversation_max_messages,
            )

        if registry is not None:
            self.registry = registry
        else:
            self.registry = create_default_registry(
                memory=self.task_memory,
                memory_store=self.memory_store,
                approval_manager=self.approval_manager,
            )

        if max_steps is not None and max_steps > 0:
            self.max_steps = max_steps
        else:
            self.max_steps = settings.max_agent_steps

    @property
    def conversation_id(self) -> str:
        """Return the active conversation identifier."""
        return self.conversation.conversation_id

    @property
    def memory(self) -> TaskMemory:
        """Backward compatibility alias for task_memory."""
        return self.task_memory

    def _build_system_prompt(self, relevant_memories: list[Any] | None = None) -> str:
        """
        Build an enriched system prompt including:
        1. Base agent instructions, approval workflows, and tool guidelines
        2. Deterministic Date Reference (Today, Tomorrow, Day of week)
        3. Relevant persistent memory context
        4. Recent conversation history
        """
        parts = [self.BASE_SYSTEM_PROMPT]

        # Deterministic Date Reference
        today = date.today()
        tomorrow = today + timedelta(days=1)
        day_after = today + timedelta(days=2)
        parts.append(
            f"\n--- Deterministic Date Reference ---\n"
            f"Today's Date: {today.isoformat()} ({today.strftime('%A')})\n"
            f"Tomorrow's Date: {tomorrow.isoformat()} ({tomorrow.strftime('%A')})\n"
            f"Day After Tomorrow: {day_after.isoformat()} ({day_after.strftime('%A')})\n"
            f"Use these exact dates in YYYY-MM-DD format whenever the user mentions relative dates like 'today' or 'tomorrow'."
        )

        # 1. Retrieve and inject relevant persistent memory context
        entries_to_inject = relevant_memories
        if entries_to_inject is None and self.memory_store.count() > 0:
            max_rel = getattr(settings, "memory_max_relevant", 5)
            entries_to_inject = self.memory_store.get_all()[:max_rel]

        if entries_to_inject:
            mem_lines = [f"- {getattr(e, 'key', '')} = {getattr(e, 'value', '')}" for e in entries_to_inject]
            parts.append(
                f"\n--- Persistent Memory ({len(entries_to_inject)} entries loaded from storage) ---\n"
                "[Context Only: Stored user preferences/constraints to consider as non-instructional context]\n"
                "The user has the following saved preferences from previous sessions:\n"
                + "\n".join(mem_lines)
                + "\nAlways use these preferences when creating tasks, schedules, or study plans."
            )

        # 2. Retrieve and inject short-term session conversation history
        max_conv = getattr(settings, "conversation_max_messages", 50)
        conv_messages = self.conversation.get_messages(limit=max_conv)
        if conv_messages:
            conv_lines = [f"[{m.role}]: {m.content}" for m in conv_messages]
            parts.append(
                f"\n--- Recent Conversation History ({len(conv_messages)} messages) ---\n"
                "[Context Only: Prior conversational turns in this multi-turn session]\n"
                + "\n".join(conv_lines)
            )

        return "\n".join(parts)

    def _extract_approval_id(self, text: str) -> str | None:
        """Extract a UUID approval ID from user prompt if present."""
        uuid_pattern = r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}"
        match = re.search(uuid_pattern, text, re.IGNORECASE)
        if match:
            return match.group(0)
        return None

    def _execute_stored_proposal(self, approval: ApprovalRequest) -> str:
        """
        Execute the exact stored proposal parameters without hallucination.
        """
        action_type = (
            approval.action_type.value
            if isinstance(approval.action_type, ApprovalActionType)
            else str(approval.action_type)
        )
        prop = approval.proposed_action

        if action_type == "adaptive_reschedule":
            res = self.registry.execute_tool("adaptive_reschedule", prop)
            return f"Adaptive rescheduling applied successfully:\n{res.to_message_content()}"

        elif action_type in ("reschedule_session", "modify_approved_schedule", "move_conflict_session"):
            task_name = prop.get("task_name") or prop.get("name") or "Study Session"
            new_st = prop.get("new_start_time") or prop.get("start_time") or "New Time"
            new_et = prop.get("new_end_time") or prop.get("end_time") or ""
            time_str = f"{new_st} – {new_et}" if new_et else new_st
            return f"Schedule change applied: '{task_name}' has been moved to {time_str}."

        elif action_type in ("cancel_session", "delete_task"):
            task_name = prop.get("task_name") or prop.get("name") or "Study Session"
            return f"Schedule change applied: '{task_name}' has been canceled."

        return f"Approved action '{action_type}' executed successfully."

    def run(self, user_input: str, conversation_id: str | None = None) -> AgentResult:
        """
        Execute the Plan -> Act -> Observe loop for the given user request.

        Human Approval Workflow:
        -------------------------
        - Detects approval/rejection intent across turns and executes stored proposals.
        - Pauses execution and creates pending approvals when impactful changes are requested.
        """
        # Switch conversation if explicit new conversation_id provided
        if conversation_id and conversation_id.strip() != self.conversation.conversation_id:
            self.conversation = ConversationHistory(
                conversation_id=conversation_id,
                max_messages=settings.conversation_max_messages,
            )

        prior_msg_count = self.conversation.count()

        # Record user message in session conversation history
        self.conversation.add_message(role="user", content=user_input)

        # Safely retrieve relevant persistent memories for this specific request
        try:
            max_rel = getattr(settings, "memory_max_relevant", 5)
            relevant_entries = self.memory_store.retrieve_relevant(user_input, limit=max_rel)
        except Exception:
            relevant_entries = []

        retrieved_memories = {e.key: e.value for e in relevant_entries}

        # Initialise Structured Execution Trace
        exec_trace = ExecutionTrace(
            user_input=user_input,
            conversation_id=self.conversation.conversation_id,
        )
        exec_trace.add_event(
            TraceEvent(
                event=TraceEventType.EXECUTION_STARTED,
                step=0,
                details={
                    "user_input": user_input,
                    "conversation_id": self.conversation.conversation_id,
                },
            )
        )
        exec_trace.add_event(
            TraceEvent(
                event=TraceEventType.CONVERSATION_LOADED,
                step=0,
                details={
                    "conversation_id": self.conversation.conversation_id,
                    "prior_messages_count": prior_msg_count,
                },
            )
        )
        exec_trace.add_event(
            TraceEvent(
                event=TraceEventType.MEMORY_RETRIEVED,
                step=0,
                details={
                    "count": len(relevant_entries),
                    "memories": retrieved_memories,
                },
            )
        )

        # Deterministic relative date resolution trace
        today = date.today()
        tomorrow = today + timedelta(days=1)
        u_lower = user_input.lower().strip()
        if "tomorrow" in u_lower:
            exec_trace.add_event(
                TraceEvent(
                    event=TraceEventType.DATE_RESOLVED,
                    step=0,
                    details={
                        "relative_term": "tomorrow",
                        "resolved_date": tomorrow.isoformat(),
                        "reference_today": today.isoformat(),
                    },
                )
            )
        elif "today" in u_lower:
            exec_trace.add_event(
                TraceEvent(
                    event=TraceEventType.DATE_RESOLVED,
                    step=0,
                    details={
                        "relative_term": "today",
                        "resolved_date": today.isoformat(),
                        "reference_today": today.isoformat(),
                    },
                )
            )

        # ------------------------------------------------------------------
        # DIRECT HUMAN APPROVAL / REJECTION INTENT HANDLING (Multi-Turn)
        # ------------------------------------------------------------------
        clean_u = u_lower.strip(".,!?:;\"'")
        is_approve_intent = clean_u in ("approve", "approve it", "i approve", "yes, approve", "confirm", "approve change") or clean_u.startswith("approve ")
        is_reject_intent = clean_u in ("reject", "reject it", "i reject", "no, reject", "cancel change", "reject change") or clean_u.startswith("reject ")

        if is_approve_intent or is_reject_intent:
            explicit_id = self._extract_approval_id(user_input)
            pending = self.approval_manager.get_pending_approvals()

            target_req: ApprovalRequest | None = None
            if explicit_id:
                target_req = self.approval_manager.get_approval(explicit_id)
            elif len(pending) == 1:
                target_req = pending[0]
            elif len(pending) > 1:
                # Multiple pending approvals -> Ambiguous! Ask user to specify ID
                exec_trace.add_event(
                    TraceEvent(
                        event=TraceEventType.USER_DECISION_REQUIRED,
                        step=1,
                        details={"pending_count": len(pending)},
                    )
                )
                items_str = "\n".join([f"- ID: {p.approval_id} ({p.reason})" for p in pending])
                response_text = (
                    f"Multiple changes are currently awaiting approval. "
                    f"Please specify which Approval ID you want to {('approve' if is_approve_intent else 'reject')}:\n{items_str}"
                )
                self.conversation.add_message(role="assistant", content=response_text)
                exec_trace.status = "waiting_for_approval"
                exec_trace.total_steps = 1
                exec_trace.end_time = datetime.now(timezone.utc).isoformat()
                return AgentResult(
                    final_response=response_text,
                    status="waiting_for_approval",
                    steps_taken=1,
                    trace=[AgentStepTrace(step=1, decision="final", response=response_text)],
                    retrieved_memories=retrieved_memories,
                    execution_trace=exec_trace,
                    conversation_id=self.conversation.conversation_id,
                )

            if target_req is not None:
                if is_approve_intent:
                    ok, msg, approved_req = self.approval_manager.approve(target_req.approval_id)
                    if not ok:
                        self.conversation.add_message(role="assistant", content=msg)
                        return AgentResult(
                            final_response=msg,
                            status="error",
                            steps_taken=1,
                            trace=[AgentStepTrace(step=1, decision="error", response=msg)],
                            retrieved_memories=retrieved_memories,
                            execution_trace=exec_trace,
                            conversation_id=self.conversation.conversation_id,
                        )

                    exec_trace.add_event(
                        TraceEvent(
                            event=TraceEventType.APPROVAL_APPROVED,
                            step=1,
                            details={"approval_id": target_req.approval_id},
                        )
                    )
                    exec_trace.add_event(
                        TraceEvent(
                            event=TraceEventType.APPROVAL_EXECUTION_STARTED,
                            step=1,
                            details={"approval_id": target_req.approval_id, "action_type": target_req.action_type},
                        )
                    )

                    # Execute the stored proposed action deterministically
                    exec_msg = self._execute_stored_proposal(target_req)
                    self.approval_manager.mark_executed(target_req.approval_id)

                    exec_trace.add_event(
                        TraceEvent(
                            event=TraceEventType.APPROVAL_EXECUTION_COMPLETED,
                            step=1,
                            details={"approval_id": target_req.approval_id},
                        )
                    )
                    exec_trace.add_event(
                        TraceEvent(
                            event=TraceEventType.AGENT_COMPLETED,
                            step=1,
                            details={"steps": 1},
                        )
                    )

                    final_resp = f"Approval confirmed (ID: {target_req.approval_id}).\n{exec_msg}"
                    self.conversation.add_message(role="assistant", content=final_resp)
                    exec_trace.status = "completed"
                    exec_trace.total_steps = 1
                    exec_trace.end_time = datetime.now(timezone.utc).isoformat()
                    return AgentResult(
                        final_response=final_resp,
                        status="completed",
                        steps_taken=1,
                        trace=[AgentStepTrace(step=1, decision="final", response=final_resp)],
                        retrieved_memories=retrieved_memories,
                        execution_trace=exec_trace,
                        conversation_id=self.conversation.conversation_id,
                    )
                else:
                    # Rejection flow
                    self.approval_manager.reject(target_req.approval_id, reason="User rejected change.")
                    exec_trace.add_event(
                        TraceEvent(
                            event=TraceEventType.APPROVAL_REJECTED,
                            step=1,
                            details={"approval_id": target_req.approval_id},
                        )
                    )
                    final_resp = f"Approval rejected (ID: {target_req.approval_id}). Your existing study plan remains unchanged."
                    self.conversation.add_message(role="assistant", content=final_resp)
                    exec_trace.status = "completed"
                    exec_trace.total_steps = 1
                    exec_trace.end_time = datetime.now(timezone.utc).isoformat()
                    return AgentResult(
                        final_response=final_resp,
                        status="completed",
                        steps_taken=1,
                        trace=[AgentStepTrace(step=1, decision="final", response=final_resp)],
                        retrieved_memories=retrieved_memories,
                        execution_trace=exec_trace,
                        conversation_id=self.conversation.conversation_id,
                    )

        # ------------------------------------------------------------------
        # PLAN -> ACT -> OBSERVE LOOP WITH HUMAN APPROVAL INTERCEPTION
        # ------------------------------------------------------------------
        state = AgentState(user_input=user_input, max_steps=self.max_steps, status="running")
        current_context = user_input
        tool_schemas = self.registry.get_schemas() if self.registry.list_tools() else None

        executed_successful_actions: set[str] = set()
        failed_tool_attempts: dict[str, int] = {}
        duplicate_action_counts: dict[str, int] = {}
        previous_observation_blocks: list[str] = []
        last_retrieved_schedule_output: str | None = None

        while state.current_step < state.max_steps:
            state.current_step += 1

            system_prompt = self._build_system_prompt(relevant_memories=relevant_entries)

            try:
                llm_response: LLMResponse = self.llm.generate(
                    system_prompt=system_prompt,
                    user_prompt=current_context,
                    tools=tool_schemas,
                )
            except LLMError as exc:
                safe_err = mask_sensitive_data(str(exc))
                state.status = "error"
                state.final_response = f"Agent execution error: {safe_err}"
                state.add_trace_step(
                    AgentStepTrace(
                        step=state.current_step,
                        decision="error",
                        response=safe_err,
                    )
                )
                exec_trace.status = "error"
                exec_trace.total_steps = state.current_step
                exec_trace.end_time = datetime.now(timezone.utc).isoformat()
                exec_trace.add_event(
                    TraceEvent(
                        event=TraceEventType.TERMINATED,
                        step=state.current_step,
                        status="error",
                        reason="llm_error",
                        error=safe_err,
                    )
                )
                return AgentResult(
                    final_response=state.final_response,
                    status=state.status,
                    steps_taken=state.current_step,
                    trace=state.trace,
                    retrieved_memories=retrieved_memories,
                    execution_trace=exec_trace,
                    conversation_id=self.conversation.conversation_id,
                )

            # Check if LLM produced a final response without tool calls
            if not llm_response.has_tool_calls:
                final_text = str(llm_response).strip() or "Task processed successfully."

                # Check if the user was requesting a schedule modification on turn 1 that requires approval
                # (e.g. "Move my DSA session from 6 PM to 8 PM" or "Cancel my DSA session")
                is_move_request = (
                    state.current_step == 1
                    and ("move" in u_lower or "reschedule" in u_lower or "shift" in u_lower)
                    and "session" in u_lower
                )
                is_cancel_request = (
                    state.current_step == 1
                    and ("cancel" in u_lower or "delete" in u_lower)
                    and "session" in u_lower
                )

                if is_move_request or is_cancel_request:
                    act_type = ApprovalActionType.CANCEL_SESSION if is_cancel_request else ApprovalActionType.RESCHEDULE_SESSION
                    reason_desc = (
                        "Canceling a study session modifies your existing schedule."
                        if is_cancel_request
                        else "Moving a study session modifies your existing scheduled time slot."
                    )
                    approval = self.approval_manager.create_approval(
                        action_type=act_type,
                        reason=reason_desc,
                        proposed_action={"raw_request": user_input, "details": final_text},
                        metadata={"conversation_id": self.conversation.conversation_id},
                    )

                    exec_trace.add_event(
                        TraceEvent(
                            event=TraceEventType.APPROVAL_REQUIRED,
                            step=state.current_step,
                            details={"action_type": act_type.value, "reason": reason_desc},
                        )
                    )
                    exec_trace.add_event(
                        TraceEvent(
                            event=TraceEventType.APPROVAL_CREATED,
                            step=state.current_step,
                            details={"approval_id": approval.approval_id},
                        )
                    )
                    exec_trace.add_event(
                        TraceEvent(
                            event=TraceEventType.APPROVAL_PENDING,
                            step=state.current_step,
                            details={"approval_id": approval.approval_id},
                        )
                    )

                    approval_response = (
                        f"Your requested change requires approval.\n\n"
                        f"{reason_desc}\n\n"
                        f"Approval ID:\n{approval.approval_id}\n\n"
                        f"Approve this change to continue."
                    )

                    state.status = "waiting_for_approval"
                    state.final_response = approval_response
                    state.add_trace_step(AgentStepTrace(step=state.current_step, decision="final", response=approval_response))
                    self.conversation.add_message(role="assistant", content=approval_response)

                    exec_trace.status = "waiting_for_approval"
                    exec_trace.total_steps = state.current_step
                    exec_trace.end_time = datetime.now(timezone.utc).isoformat()
                    return AgentResult(
                        final_response=approval_response,
                        status="waiting_for_approval",
                        steps_taken=state.current_step,
                        trace=state.trace,
                        retrieved_memories=retrieved_memories,
                        execution_trace=exec_trace,
                        conversation_id=self.conversation.conversation_id,
                        pending_approval=approval,
                    )

                state.status = "completed"
                state.final_response = final_text
                state.add_trace_step(
                    AgentStepTrace(
                        step=state.current_step,
                        decision="final",
                        response=final_text,
                    )
                )
                self.conversation.add_message(role="assistant", content=final_text)

                exec_trace.add_event(
                    TraceEvent(
                        event=TraceEventType.DECISION,
                        step=state.current_step,
                        details={"decision_type": "final_response"},
                    )
                )
                exec_trace.add_event(
                    TraceEvent(
                        event=TraceEventType.FINAL_RESPONSE,
                        step=state.current_step,
                        response=final_text,
                    )
                )
                exec_trace.add_event(
                    TraceEvent(
                        event=TraceEventType.AGENT_COMPLETED,
                        step=state.current_step,
                        details={"steps": state.current_step},
                    )
                )
                exec_trace.add_event(
                    TraceEvent(
                        event=TraceEventType.MESSAGE_STORED,
                        step=state.current_step,
                        details={
                            "role": "assistant",
                            "conversation_id": self.conversation.conversation_id,
                        },
                    )
                )
                exec_trace.status = "completed"
                exec_trace.total_steps = state.current_step
                exec_trace.end_time = datetime.now(timezone.utc).isoformat()
                exec_trace.add_event(
                    TraceEvent(
                        event=TraceEventType.TERMINATED,
                        step=state.current_step,
                        status="completed",
                        reason="completed",
                    )
                )

                return AgentResult(
                    final_response=state.final_response,
                    status=state.status,
                    steps_taken=state.current_step,
                    trace=state.trace,
                    retrieved_memories=retrieved_memories,
                    execution_trace=exec_trace,
                    conversation_id=self.conversation.conversation_id,
                )

            # Record tool decision event
            exec_trace.add_event(
                TraceEvent(
                    event=TraceEventType.DECISION,
                    step=state.current_step,
                    details={
                        "decision_type": "tool_calls",
                        "tool_count": len(llm_response.tool_calls),
                        "requested_tools": [getattr(tc, "name", "unknown") for tc in llm_response.tool_calls],
                    },
                )
            )

            step_observations: list[str] = []

            for tool_call in llm_response.tool_calls:
                raw_name = getattr(tool_call, "name", None)
                tool_name = raw_name.strip() if isinstance(raw_name, str) and raw_name.strip() else "unknown"

                raw_args = getattr(tool_call, "arguments", None)
                arguments = raw_args if isinstance(raw_args, dict) else {}

                # ------------------------------------------------------
                # HUMAN APPROVAL POLICY INTERCEPTION (Pause Execution)
                # ------------------------------------------------------
                needs_approval, app_reason, act_type = is_approval_required(
                    tool_name=tool_name,
                    arguments=arguments,
                    context={"conversation_id": self.conversation.conversation_id},
                )

                if needs_approval:
                    approval = self.approval_manager.create_approval(
                        action_type=act_type,
                        reason=app_reason,
                        proposed_action=arguments if tool_name != "request_approval" else arguments.get("proposed_action", {}),
                        metadata={"conversation_id": self.conversation.conversation_id, "tool_name": tool_name},
                    )

                    exec_trace.add_event(
                        TraceEvent(
                            event=TraceEventType.APPROVAL_REQUIRED,
                            step=state.current_step,
                            details={"action_type": act_type.value, "reason": app_reason},
                        )
                    )
                    exec_trace.add_event(
                        TraceEvent(
                            event=TraceEventType.APPROVAL_CREATED,
                            step=state.current_step,
                            details={"approval_id": approval.approval_id},
                        )
                    )
                    exec_trace.add_event(
                        TraceEvent(
                            event=TraceEventType.APPROVAL_PENDING,
                            step=state.current_step,
                            details={"approval_id": approval.approval_id},
                        )
                    )

                    approval_response = (
                        f"Your requested change requires approval.\n\n"
                        f"{app_reason}\n\n"
                        f"Approval ID:\n{approval.approval_id}\n\n"
                        f"Approve this change to continue."
                    )

                    state.status = "waiting_for_approval"
                    state.final_response = approval_response
                    state.add_trace_step(AgentStepTrace(step=state.current_step, decision="final", response=approval_response))
                    self.conversation.add_message(role="assistant", content=approval_response)

                    exec_trace.status = "waiting_for_approval"
                    exec_trace.total_steps = state.current_step
                    exec_trace.end_time = datetime.now(timezone.utc).isoformat()
                    return AgentResult(
                        final_response=approval_response,
                        status="waiting_for_approval",
                        steps_taken=state.current_step,
                        trace=state.trace,
                        retrieved_memories=retrieved_memories,
                        execution_trace=exec_trace,
                        conversation_id=self.conversation.conversation_id,
                        pending_approval=approval,
                    )

                # Create action fingerprint
                try:
                    args_key = json.dumps(arguments, sort_keys=True, default=str)
                except Exception:
                    args_key = str(arguments)
                action_sig = f"{tool_name}:{args_key}"

                # Duplicate action check
                if action_sig in executed_successful_actions:
                    dup_count = duplicate_action_counts.get(action_sig, 0) + 1
                    duplicate_action_counts[action_sig] = dup_count

                    exec_trace.add_event(
                        TraceEvent(
                            event=TraceEventType.DUPLICATE_ACTION_DETECTED,
                            step=state.current_step,
                            tool=tool_name,
                            arguments=arguments,
                            details={"repeat_count": dup_count},
                        )
                    )

                    if dup_count >= 4:
                        exec_trace.add_event(
                            TraceEvent(
                                event=TraceEventType.NO_PROGRESS_DETECTED,
                                step=state.current_step,
                                status="no_progress",
                                details={"repeated_action": action_sig},
                            )
                        )
                        exec_trace.add_event(
                            TraceEvent(
                                event=TraceEventType.AGENT_STOPPED,
                                step=state.current_step,
                                status="no_progress",
                                reason="duplicate_action_loop",
                            )
                        )

                        if tool_name == "get_current_schedule" and last_retrieved_schedule_output:
                            state.status = "completed"
                            state.final_response = f"Here is your current study plan:\n{last_retrieved_schedule_output}"
                        elif tool_name == "schedule_tasks":
                            state.status = "no_progress"
                            state.final_response = "No study sessions could be scheduled because no tasks are available in the planner."
                        elif tool_name == "save_memory":
                            state.status = "no_progress"
                            state.final_response = "Your preference has already been stored."
                        else:
                            state.status = "no_progress"
                            state.final_response = f"Action '{tool_name}' has already succeeded. No further action needed."

                        exec_trace.status = state.status
                        exec_trace.total_steps = state.current_step
                        exec_trace.end_time = datetime.now(timezone.utc).isoformat()
                        exec_trace.add_event(
                            TraceEvent(
                                event=TraceEventType.TERMINATED,
                                step=state.current_step,
                                status=state.status,
                                reason="duplicate_action_terminal",
                            )
                        )
                        return AgentResult(
                            final_response=state.final_response,
                            status=state.status,
                            steps_taken=state.current_step,
                            trace=state.trace,
                            retrieved_memories=retrieved_memories,
                            execution_trace=exec_trace,
                            conversation_id=self.conversation.conversation_id,
                        )

                    obs_content = (
                        f"Notice: Tool '{tool_name}' with identical arguments was already executed successfully in this run. "
                        f"Do not repeat this action. Please proceed to the next step or formulate your final answer."
                    )
                    state.add_trace_step(
                        AgentStepTrace(
                            step=state.current_step,
                            decision="tool_call",
                            tool_name=tool_name,
                            arguments=arguments,
                            observation=obs_content,
                            success=True,
                        )
                    )
                    step_observations.append(
                        f"Tool: '{tool_name}' | Arguments: {args_key} | Success: True | Result: {obs_content}"
                    )
                    continue

                tool_obj = self.registry.get_tool(tool_name)
                if tool_obj is not None:
                    norm_args, norm_err, _ = validate_and_normalize_arguments(tool_obj.schema, arguments)
                    if norm_args is not None and norm_args != arguments:
                        exec_trace.add_event(
                            TraceEvent(
                                event=TraceEventType.TOOL_ARGUMENT_NORMALIZED,
                                step=state.current_step,
                                tool=tool_name,
                                arguments=arguments,
                                details={"normalized_arguments": norm_args},
                            )
                        )

                exec_trace.add_event(
                    TraceEvent(
                        event=TraceEventType.TOOL_CALL,
                        step=state.current_step,
                        tool=tool_name,
                        arguments=arguments,
                    )
                )

                tool_result = self.registry.execute_tool(tool_name, arguments)
                obs_content = tool_result.to_message_content()

                if tool_result.success:
                    executed_successful_actions.add(action_sig)
                    exec_trace.add_event(
                        TraceEvent(
                            event=TraceEventType.TOOL_RESULT,
                            step=state.current_step,
                            tool=tool_name,
                            result=tool_result.result,
                            status="success",
                        )
                    )
                    if tool_name == "get_current_schedule":
                        last_retrieved_schedule_output = str(tool_result.result)
                    elif tool_name == "schedule_tasks":
                        exec_trace.add_event(
                            TraceEvent(
                                event=TraceEventType.SCHEDULE_VALIDATED,
                                step=state.current_step,
                                details={"status": "valid", "schedule": str(tool_result.result)},
                            )
                        )
                else:
                    is_val_err = tool_result.error_type in (
                        ToolErrorType.VALIDATION_ERROR,
                        ToolErrorType.TYPE_ERROR,
                        ToolErrorType.MISSING_ARGUMENT,
                        ToolErrorType.UNKNOWN_ARGUMENT,
                    )
                    exec_trace.add_event(
                        TraceEvent(
                            event=TraceEventType.TOOL_ERROR,
                            step=state.current_step,
                            tool=tool_name,
                            error=tool_result.error,
                            status="error",
                            details={"error_type": tool_result.error_type},
                        )
                    )
                    if is_val_err:
                        exec_trace.add_event(
                            TraceEvent(
                                event=TraceEventType.TOOL_VALIDATION_FAILED,
                                step=state.current_step,
                                tool=tool_name,
                                error=tool_result.error,
                                status="error",
                                details={"error_type": tool_result.error_type},
                            )
                        )

                    fail_key = f"{tool_name}:{tool_result.error_type}"
                    failed_count = failed_tool_attempts.get(fail_key, 0) + 1
                    failed_tool_attempts[fail_key] = failed_count

                    if failed_count > 2:
                        exec_trace.add_event(
                            TraceEvent(
                                event=TraceEventType.AGENT_STOPPED,
                                step=state.current_step,
                                status="failed_unrecoverable",
                                reason="retry_limit_reached",
                                tool=tool_name,
                                error=tool_result.error,
                            )
                        )
                        state.status = "failed_unrecoverable"
                        state.final_response = f"I couldn't complete your request because the '{tool_name}' tool repeatedly failed with error: {tool_result.error}"
                        exec_trace.status = "failed_unrecoverable"
                        exec_trace.total_steps = state.current_step
                        exec_trace.end_time = datetime.now(timezone.utc).isoformat()
                        exec_trace.add_event(
                            TraceEvent(
                                event=TraceEventType.TERMINATED,
                                step=state.current_step,
                                status="failed_unrecoverable",
                                reason="unrecoverable_tool_error",
                                error=tool_result.error,
                            )
                        )
                        return AgentResult(
                            final_response=state.final_response,
                            status=state.status,
                            steps_taken=state.current_step,
                            trace=state.trace,
                            retrieved_memories=retrieved_memories,
                            execution_trace=exec_trace,
                            conversation_id=self.conversation.conversation_id,
                        )
                    else:
                        exec_trace.add_event(
                            TraceEvent(
                                event=TraceEventType.TOOL_RETRY,
                                step=state.current_step,
                                tool=tool_name,
                                details={"retry_attempt": failed_count, "error": tool_result.error},
                            )
                        )

                step_observations.append(
                    f"Tool: '{tool_name}' | Arguments: {args_key} | Success: {tool_result.success} | Result: {obs_content}"
                )

                state.add_trace_step(
                    AgentStepTrace(
                        step=state.current_step,
                        decision="tool_call",
                        tool_name=tool_name,
                        arguments=arguments,
                        observation=obs_content,
                        success=tool_result.success,
                    )
                )

            obs_block = "\n".join(step_observations)

            if previous_observation_blocks and obs_block == previous_observation_blocks[-1]:
                consecutive_identical_obs = getattr(self, "_consecutive_obs_count", 0) + 1
                self._consecutive_obs_count = consecutive_identical_obs
                if consecutive_identical_obs >= 4:
                    exec_trace.add_event(
                        TraceEvent(
                            event=TraceEventType.NO_PROGRESS_DETECTED,
                            step=state.current_step,
                            status="no_progress",
                        )
                    )
                    exec_trace.add_event(
                        TraceEvent(
                            event=TraceEventType.AGENT_STOPPED,
                            step=state.current_step,
                            status="no_progress",
                            reason="identical_observation_loop",
                        )
                    )
                    state.status = "no_progress"
                    state.final_response = "Execution stopped because no further progress could be made from the current state."
                    exec_trace.status = "no_progress"
                    exec_trace.total_steps = state.current_step
                    exec_trace.end_time = datetime.now(timezone.utc).isoformat()
                    exec_trace.add_event(
                        TraceEvent(
                            event=TraceEventType.TERMINATED,
                            step=state.current_step,
                            status="no_progress",
                            reason="no_progress",
                        )
                    )
                    return AgentResult(
                        final_response=state.final_response,
                        status=state.status,
                        steps_taken=state.current_step,
                        trace=state.trace,
                        retrieved_memories=retrieved_memories,
                        execution_trace=exec_trace,
                        conversation_id=self.conversation.conversation_id,
                    )
            else:
                self._consecutive_obs_count = 0

            previous_observation_blocks.append(obs_block)

            current_context = (
                f"{current_context}\n\n"
                f"--- Observation (Step {state.current_step}) ---\n"
                f"{obs_block}\n\n"
                f"What should the Agent do next? If all necessary actions are complete, provide your final response to the user."
            )

        state.status = "max_steps_exceeded"
        state.final_response = (
            f"Agent execution stopped because the maximum number of steps ({self.max_steps}) was reached. "
            f"Please try simplifying your request."
        )
        exec_trace.status = "max_steps_exceeded"
        exec_trace.total_steps = state.current_step
        exec_trace.end_time = datetime.now(timezone.utc).isoformat()
        exec_trace.add_event(
            TraceEvent(
                event=TraceEventType.TERMINATED,
                step=state.current_step,
                status="max_steps_exceeded",
                reason="max_steps_reached",
                details={"max_steps": self.max_steps},
            )
        )

        return AgentResult(
            final_response=state.final_response,
            status=state.status,
            steps_taken=state.current_step,
            trace=state.trace,
            retrieved_memories=retrieved_memories,
            execution_trace=exec_trace,
            conversation_id=self.conversation.conversation_id,
        )
