"""
src/agent/agent.py
===================
StudyPlannerAgent — Orchestrates the Plan -> Act -> Observe loop
with Execution Safety Guards, Structured Tracing, Persistent Memory,
Multi-Turn Conversation Context, Tool Validation, and Retry Handling.

Architecture:
------------------------
                   StudyPlannerAgent
                          │
         ┌────────────────┼────────────────┐
         ↓                ↓                ↓
    LLMClient       ToolRegistry      Memory Layer
 (Groq / Ollama)  (execute_tool)  ┌───────────────────────────┐
        │                │        │ ConversationHistory       │ (multi-turn session/persisted)
        └────────┬───────┘        │ AgentMemoryStore (KV fact)│ (cross-session persistent)
                 ↓                └───────────────────────────┘
      [Safety Guarded Loop]
       - Max Steps Guard
       - Tool Validation & Type Normalization
       - Retry Limiter & Unrecoverable Error Guard
       - Duplicate Action & No-Progress Detection
       - Deterministic Date Consistency
       - Structured ExecutionTrace & Multi-Turn Context
"""

from __future__ import annotations

import json
from datetime import date, datetime, timedelta, timezone
from typing import Any

from src.agent.result import AgentResult
from src.agent.state import AgentState, AgentStepTrace
from src.agent.trace import ExecutionTrace, TraceEvent, TraceEventType
from src.config.settings import settings
from src.llm import LLMClient, LLMError, LLMResponse
from src.memory.conversation import ConversationHistory
from src.memory.store import AgentMemoryStore
from src.memory.task_memory import TaskMemory
from src.tools.base import ToolErrorType
from src.tools.registry import ToolRegistry, create_default_registry, validate_and_normalize_arguments


class StudyPlannerAgent:
    """
    Orchestrates user requests through the Plan -> Act -> Observe loop
    with safety limits, crash protection, persistent memory, structured tracing,
    and multi-turn conversation context.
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
        "- 'adaptive_reschedule': Adaptively adjust an existing schedule when a new event or constraint is introduced (event_name, start_time, end_time, is_fixed, priority, existing_slots [array], preferred_time_of_day)\n"
        "- 'save_memory': Save a user preference or constraint to persistent memory (key, value)\n"
        "- 'get_memory': Retrieve a specific stored user preference by key (key only)\n"
        "- 'delete_memory': Delete a stored memory by key\n"
        "- 'list_memories': List all stored memory entries\n\n"
        "CRITICAL RULES & WORKFLOWS:\n"
        "1. SCHEDULING WORKFLOW: When asked to create or generate a study schedule (e.g. 'Schedule DSA, DBMS, Python, Java tomorrow'):\n"
        "   - First call 'add_task' for each required task with appropriate name, due date (YYYY-MM-DD), and numeric estimated_hours.\n"
        "   - Next call 'schedule_tasks' to generate the day-by-day plan.\n"
        "   - If the user provided explicit times (e.g. 'DSA (6-7 PM), DBMS (7-8 PM)... within 6-10 PM window'), preserve and present these explicit times in the final schedule.\n"
        "   - Once the schedule is generated, immediately provide the complete final response to the user. Do NOT make unnecessary extra tool calls.\n"
        "2. ADAPTIVE RESCHEDULING & CONFLICTS:\n"
        "   - Only call 'adaptive_reschedule' when a new event conflicts with existing sessions or when the user explicitly requests moving/rescheduling tasks.\n"
        "   - If the requested tasks/sessions do not conflict, do NOT call 'adaptive_reschedule'.\n"
        "3. CURRENT PLAN RETRIEVAL: When the user asks 'Give me my current plan', 'Show my schedule', or similar:\n"
        "   - Call 'get_current_schedule' (or 'list_tasks') to read actual application state.\n"
        "   - Do NOT use 'get_memory' for schedules or tasks. Memory only holds user preferences.\n"
        "   - If no sessions are scheduled, tell the user clearly that no study sessions are currently scheduled.\n"
        "   - Once retrieved, provide your final response immediately without calling get_current_schedule again.\n"
        "4. SAVING PREFERENCES: Whenever the user states a study preference, habit, or recurring constraint "
        "(e.g. 'I prefer studying in the evening', 'My exam is Django'), call 'save_memory' "
        "to store the key/value pair. Do NOT call 'save_memory' repeatedly for the same preference.\n"
        "5. DATE CONSISTENCY: Always use the exact resolved dates provided in the Date Reference section for relative dates like 'today' or 'tomorrow'.\n"
        "6. Once all necessary tool calls are executed, provide a helpful and personalized final response to the user."
    )

    def __init__(
        self,
        llm: LLMClient | None = None,
        registry: ToolRegistry | None = None,
        memory: TaskMemory | None = None,
        task_memory: TaskMemory | None = None,
        memory_store: AgentMemoryStore | None = None,
        conversation: ConversationHistory | None = None,
        conversation_id: str | None = None,
        max_steps: int | None = None,
    ) -> None:
        """
        Initialise the Agent with execution safety limits, memory layers, tracing, and multi-turn context.

        Parameters
        ----------
        llm             : Provider-independent LLMClient (defaults to LLMClient())
        registry        : ToolRegistry (defaults to create_default_registry(task_memory, memory_store))
        memory          : In-memory TaskMemory for study tasks (alias for task_memory)
        task_memory     : In-memory TaskMemory for study tasks
        memory_store    : Persistent AgentMemoryStore for user preferences
        conversation    : Multi-turn ConversationHistory instance
        conversation_id : Optional ID for the conversation (used if conversation is not passed)
        max_steps       : Maximum iterations before safety stop (defaults to settings.max_agent_steps)
        """
        self.llm = llm if llm is not None else LLMClient()
        self.task_memory = task_memory if task_memory is not None else (memory if memory is not None else TaskMemory())
        self.memory_store = memory_store if memory_store is not None else AgentMemoryStore()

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
        1. Base agent instructions and tool guidelines
        2. Deterministic Date Reference (Today, Tomorrow, Day of week)
        3. Relevant persistent memory context (filtered for current request)
        4. Recent conversation history (if any messages exist in current session)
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

    def run(self, user_input: str, conversation_id: str | None = None) -> AgentResult:
        """
        Execute the Plan -> Act -> Observe loop for the given user request.

        Multi-Turn Context:
        -------------------
        Maintains conversation history under `self.conversation_id` across turns.

        Memory-Aware Planning:
        ----------------------
        Retrieves relevant user preferences before making planning decisions.

        Execution Safety & Retry Control:
        ---------------------------------
        - Detects duplicate / no-op actions and halts loops.
        - Limits failed tool retries to at most 1 correction attempt.
        - Preserves relative date consistency.

        Structured Tracing:
        -------------------
        Records a complete, serializable ExecutionTrace tracking lifecycle events.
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
        u_lower = user_input.lower()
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

        state = AgentState(user_input=user_input, max_steps=self.max_steps, status="running")
        current_context = user_input
        tool_schemas = self.registry.get_schemas() if self.registry.list_tools() else None

        # Tracking for loop detection and retry control
        executed_successful_actions: set[str] = set()
        failed_tool_attempts: dict[str, int] = {}
        duplicate_action_counts: dict[str, int] = {}
        previous_observation_blocks: list[str] = []
        last_retrieved_schedule_output: str | None = None

        while state.current_step < state.max_steps:
            state.current_step += 1

            # Build fresh system prompt with latest memory, dates, and conversation context
            system_prompt = self._build_system_prompt(relevant_memories=relevant_entries)

            # ----------------------------------------------------------
            # 1. PLAN — Ask LLM for next decision
            # ----------------------------------------------------------
            try:
                llm_response: LLMResponse = self.llm.generate(
                    system_prompt=system_prompt,
                    user_prompt=current_context,
                    tools=tool_schemas,
                )
            except LLMError as exc:
                state.status = "error"
                state.final_response = f"Agent execution error: {exc}"
                state.add_trace_step(
                    AgentStepTrace(
                        step=state.current_step,
                        decision="error",
                        response=str(exc),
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
                        error=str(exc),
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

            # Check if LLM produced a final response or requested tools
            if not llm_response.has_tool_calls:
                final_text = str(llm_response).strip() or "Task processed successfully."
                state.status = "completed"
                state.final_response = final_text
                state.add_trace_step(
                    AgentStepTrace(
                        step=state.current_step,
                        decision="final",
                        response=final_text,
                    )
                )
                # Store assistant message in conversation history
                self.conversation.add_message(role="assistant", content=final_text)

                # Record decision and final response in structured trace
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

            # Record tool calls decision event in structured trace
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

            # ----------------------------------------------------------
            # 2. ACT & 3. OBSERVE — Execute requested tools with safety guards
            # ----------------------------------------------------------
            step_observations: list[str] = []

            for tool_call in llm_response.tool_calls:
                # Malformed tool-call safety checks
                raw_name = getattr(tool_call, "name", None)
                if not raw_name or not isinstance(raw_name, str):
                    tool_name = "unknown"
                else:
                    tool_name = raw_name.strip()

                raw_args = getattr(tool_call, "arguments", None)
                if isinstance(raw_args, dict):
                    arguments = raw_args
                else:
                    arguments = {}

                # Create action fingerprint
                try:
                    args_key = json.dumps(arguments, sort_keys=True, default=str)
                except Exception:
                    args_key = str(arguments)
                action_sig = f"{tool_name}:{args_key}"

                # ------------------------------------------------------
                # Duplicate Action Detection & Early Termination
                # ------------------------------------------------------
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
                        # Agent is stuck repeating identical action — STOP on NO_PROGRESS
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
                            state.final_response = (
                                f"Here is your current study plan:\n{last_retrieved_schedule_output}"
                            )
                        elif tool_name == "schedule_tasks":
                            state.status = "no_progress"
                            state.final_response = "No study sessions could be scheduled because no tasks are available in the planner."
                        elif tool_name == "save_memory":
                            state.status = "no_progress"
                            state.final_response = f"Your preference has already been stored."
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
                        f"Tool: '{tool_name}' | Arguments: {args_key} | "
                        f"Success: True | Result: {obs_content}"
                    )
                    continue

                # Check argument normalization & emit tool_argument_normalized trace event if needed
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

                # Record TOOL_CALL event in structured trace
                exec_trace.add_event(
                    TraceEvent(
                        event=TraceEventType.TOOL_CALL,
                        step=state.current_step,
                        tool=tool_name,
                        arguments=arguments,
                    )
                )

                # Execute tool safely via ToolRegistry
                tool_result = self.registry.execute_tool(tool_name, arguments)
                obs_content = tool_result.to_message_content()

                # Record TOOL_RESULT or TOOL_ERROR / TOOL_VALIDATION_FAILED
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

                    # Track failures per tool to prevent indefinite retry
                    fail_key = f"{tool_name}:{tool_result.error_type}"
                    failed_count = failed_tool_attempts.get(fail_key, 0) + 1
                    failed_tool_attempts[fail_key] = failed_count

                    if failed_count > 2:
                        # Too many retries for the same error on this tool -> Stop cleanly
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
                        state.final_response = (
                            f"I couldn't complete your request because the '{tool_name}' tool "
                            f"repeatedly failed with error: {tool_result.error}"
                        )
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
                                details={
                                    "retry_attempt": failed_count,
                                    "error": tool_result.error,
                                },
                            )
                        )

                step_observations.append(
                    f"Tool: '{tool_name}' | Arguments: {args_key} | "
                    f"Success: {tool_result.success} | Result: {obs_content}"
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

            # Check if observations are repeating identically across steps (No-progress check)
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
                    state.final_response = (
                        "Execution stopped because no further progress could be made from the current state."
                    )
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

        # ----------------------------------------------------------
        # SAFETY TERMINATION: Maximum steps reached (prevents infinite loop)
        # ----------------------------------------------------------
        state.status = "max_steps_exceeded"
        state.final_response = (
            f"Agent stopped because the maximum number of steps ({self.max_steps}) was reached."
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
