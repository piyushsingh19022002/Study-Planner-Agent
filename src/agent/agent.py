"""
src/agent/agent.py
===================
StudyPlannerAgent — Orchestrates the Plan -> Act -> Observe loop
with Execution Safety Guards, Structured Tracing, Persistent Memory,
and Multi-Turn Conversation Context (Commit 16).

Architecture (Commit 16)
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
       - Malformed Call Guard
       - Exception Safe Execution
       - Structured ExecutionTrace & Multi-Turn Context
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from src.agent.result import AgentResult
from src.agent.state import AgentState, AgentStepTrace
from src.agent.trace import ExecutionTrace, TraceEvent, TraceEventType
from src.config.settings import settings
from src.llm import LLMClient, LLMError, LLMResponse
from src.memory.conversation import ConversationHistory
from src.memory.store import AgentMemoryStore
from src.memory.task_memory import TaskMemory
from src.tools.registry import ToolRegistry, create_default_registry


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
        "- 'add_task': Add a study task to the planner (name, due, estimated_hours, priority)\n"
        "- 'schedule_tasks': Generate an optimal study schedule from pending tasks in memory\n"
        "- 'resolve_schedule_conflict': Detect and resolve time conflicts between proposed and existing study sessions\n"
        "- 'save_memory': Save a user preference or useful constraint to persistent memory\n"
        "- 'get_memory': Retrieve a specific stored memory by key\n"
        "- 'delete_memory': Delete a stored memory by key\n"
        "- 'list_memories': List all stored memory entries\n\n"
        "CRITICAL RULES:\n"
        "1. SAVING PREFERENCES: Whenever the user states a study preference, habit, constraint, or recurring fact "
        "(e.g. 'I prefer studying DSA for 2 hours every evening', 'I study 3 hours daily'), you MUST call 'save_memory' "
        "to store each key/value pair (e.g. preferred_subject='DSA', daily_study_duration='2 hours', preferred_study_time='evening') "
        "BEFORE providing your final answer. Do NOT just verbally acknowledge preferences in text.\n"
        "2. USING SAVED PREFERENCES & CONVERSATION CONTEXT: When the user asks for a study plan or schedule (e.g. 'Create my study plan for today'), "
        "always incorporate the stored preferences in Persistent Memory AND any context given in earlier conversation turns into your response.\n"
        "3. Once all necessary tool calls are executed, provide a helpful and personalized final response to the user."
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
        2. Relevant persistent memory context (filtered for current request)
        3. Recent conversation history (if any messages exist in current session)
        """
        parts = [self.BASE_SYSTEM_PROMPT]

        # 1. Retrieve and inject relevant persistent memory context (Commit 15)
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

        # 2. Retrieve and inject short-term session conversation history (Commit 16)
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

        Multi-Turn Context (Commit 16):
        -------------------------------
        Maintains conversation history under `self.conversation_id` across turns.

        Memory-Aware Planning (Commit 15):
        -----------------------------------
        Retrieves relevant user preferences before making planning decisions.

        Structured Tracing:
        -------------------
        Records a complete, serializable ExecutionTrace tracking:
        - EXECUTION_STARTED & CONVERSATION_LOADED & MEMORY_RETRIEVED
        - DECISION (tool calls vs final response)
        - TOOL_CALL & TOOL_RESULT / TOOL_ERROR
        - FINAL_RESPONSE & MESSAGE_STORED
        - TERMINATED (completed, max_steps_reached, error)

        Returns
        -------
        AgentResult
            Structured result containing final_response, status, steps_taken,
            legacy trace, retrieved_memories, execution_trace, and conversation_id.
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

        # Safely retrieve relevant persistent memories for this specific request (Commit 15)
        try:
            max_rel = getattr(settings, "memory_max_relevant", 5)
            relevant_entries = self.memory_store.retrieve_relevant(user_input, limit=max_rel)
        except Exception:
            # Memory retrieval failure must never crash the Agent
            relevant_entries = []

        retrieved_memories = {e.key: e.value for e in relevant_entries}

        # Initialise Structured Execution Trace (Commit 14 + 15 + 16)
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

        state = AgentState(user_input=user_input, max_steps=self.max_steps, status="running")
        current_context = user_input
        tool_schemas = self.registry.get_schemas() if self.registry.list_tools() else None

        while state.current_step < state.max_steps:
            state.current_step += 1

            # Build fresh system prompt with latest memory and conversation context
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
                # Store assistant message in conversation history (Commit 16)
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

                # Record TOOL_RESULT or TOOL_ERROR event in structured trace
                if tool_result.success:
                    exec_trace.add_event(
                        TraceEvent(
                            event=TraceEventType.TOOL_RESULT,
                            step=state.current_step,
                            tool=tool_name,
                            result=tool_result.result,
                            status="success",
                        )
                    )
                else:
                    exec_trace.add_event(
                        TraceEvent(
                            event=TraceEventType.TOOL_ERROR,
                            step=state.current_step,
                            tool=tool_name,
                            error=tool_result.error,
                            status="error",
                        )
                    )

                try:
                    args_json = json.dumps(arguments, default=str)
                except Exception:
                    args_json = str(arguments)

                step_observations.append(
                    f"Tool: '{tool_name}' | Arguments: {args_json} | "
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
