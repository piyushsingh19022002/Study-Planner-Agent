"""
src/agent/agent.py
===================
StudyPlannerAgent — Orchestrates the Plan -> Act -> Observe loop
with Execution Safety Guards, Conversation History, and Persistent Memory.

Architecture (Commit 13)
------------------------
                   StudyPlannerAgent
                          │
         ┌────────────────┼────────────────┐
         ↓                ↓                ↓
    LLMClient       ToolRegistry      Memory Layer
 (Groq / Ollama)  (execute_tool)  ┌──────────────────┐
        │                │        │ ConversationHistory│ (session)
        └────────┬───────┘        │ AgentMemoryStore  │ (persistent)
                 ↓                └──────────────────┘
      [Safety Guarded Loop]
       - Max Steps Guard
       - Malformed Call Guard
       - Exception Safe Execution
"""

from __future__ import annotations

import json
from typing import Any

from src.agent.result import AgentResult
from src.agent.state import AgentState, AgentStepTrace
from src.config.settings import settings
from src.llm import LLMClient, LLMError, LLMResponse
from src.memory.conversation import ConversationHistory
from src.memory.store import AgentMemoryStore
from src.memory.task_memory import TaskMemory
from src.tools.registry import ToolRegistry, create_default_registry


class StudyPlannerAgent:
    """
    Orchestrates user requests through the Plan -> Act -> Observe loop
    with safety limits, crash protection, and memory support.
    """

    BASE_SYSTEM_PROMPT = (
        "You are an autonomous Study Planner Agent.\n"
        "Your goal is to help students manage study tasks, remember study preferences across sessions, and generate personalized study schedules.\n\n"
        "You have access to the following tools via the Tool Registry:\n"
        "- 'add_task': Add a study task to the planner (name, due, estimated_hours, priority)\n"
        "- 'schedule_tasks': Generate an optimal study schedule from pending tasks in memory\n"
        "- 'save_memory': Save a user preference or useful constraint to persistent memory\n"
        "- 'get_memory': Retrieve a specific stored memory by key\n"
        "- 'delete_memory': Delete a stored memory by key\n"
        "- 'list_memories': List all stored memory entries\n\n"
        "CRITICAL RULES:\n"
        "1. SAVING PREFERENCES: Whenever the user states a study preference, habit, constraint, or recurring fact "
        "(e.g. 'I prefer studying DSA for 2 hours every evening', 'I study 3 hours daily'), you MUST call 'save_memory' "
        "to store each key/value pair (e.g. preferred_subject='DSA', daily_study_duration='2 hours', preferred_study_time='evening') "
        "BEFORE providing your final answer. Do NOT just verbally acknowledge preferences in text.\n"
        "2. USING SAVED PREFERENCES: When the user asks for a study plan or schedule (e.g. 'Create my study plan for today'), "
        "always refer to and incorporate the stored preferences in Persistent Memory into your response.\n"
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
        max_steps: int | None = None,
    ) -> None:
        """
        Initialise the Agent with execution safety limits and memory layers.

        Parameters
        ----------
        llm           : Provider-independent LLMClient (defaults to LLMClient())
        registry      : ToolRegistry (defaults to create_default_registry(task_memory, memory_store))
        memory        : In-memory TaskMemory for study tasks (alias for task_memory)
        task_memory   : In-memory TaskMemory for study tasks
        memory_store  : Persistent AgentMemoryStore for user preferences
        conversation  : Short-term ConversationHistory (session-scoped)
        max_steps     : Maximum iterations before safety stop (defaults to settings.max_agent_steps)
        """
        self.llm = llm if llm is not None else LLMClient()
        self.task_memory = task_memory if task_memory is not None else (memory if memory is not None else TaskMemory())
        self.memory_store = memory_store if memory_store is not None else AgentMemoryStore()
        self.conversation = conversation if conversation is not None else ConversationHistory()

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
    def memory(self) -> TaskMemory:
        """Backward compatibility alias for task_memory."""
        return self.task_memory

    def _build_system_prompt(self) -> str:
        """
        Build an enriched system prompt including:
        1. Base agent instructions and tool guidelines
        2. Persistent memory context (if any entries exist in storage)
        3. Recent conversation history (if any messages exist in current session)
        """
        parts = [self.BASE_SYSTEM_PROMPT]

        # 1. Retrieve and inject persistent memory
        mem_entries = self.memory_store.get_all()
        if mem_entries:
            mem_lines = [f"- {e.key} = {e.value}" for e in mem_entries]
            parts.append(
                f"\n--- Persistent Memory ({len(mem_entries)} entries loaded from storage) ---\n"
                "The user has the following saved preferences from previous sessions:\n"
                + "\n".join(mem_lines)
                + "\nAlways use these preferences when creating tasks, schedules, or study plans."
            )

        # 2. Retrieve and inject short-term session conversation history
        conv_messages = self.conversation.get_messages()
        if conv_messages:
            conv_lines = [f"[{m.role}]: {m.content}" for m in conv_messages]
            parts.append(
                f"\n--- Recent Conversation History ({len(conv_messages)} messages) ---\n"
                + "\n".join(conv_lines)
            )

        return "\n".join(parts)

    def run(self, user_input: str) -> AgentResult:
        """
        Execute the Plan -> Act -> Observe loop for the given user request.

        Safety Features:
        ----------------
        1. Max steps safety guard: Stops execution if current_step >= max_steps.
        2. Malformed tool-call handling: Captures missing names and non-dict arguments.
        3. Unknown tool handling: Captures unregistered tools as error observations.
        4. Tool execution error handling: Catches runtime exceptions without crashing.
        5. Provider independence: Works seamlessly across Groq and Ollama.

        Returns
        -------
        AgentResult
            Structured result containing final_response, status, steps_taken, trace, and retrieved_memories.
        """
        # Record user message in session conversation history
        self.conversation.add_message(role="user", content=user_input)

        # Snapshot retrieved persistent memories at the start of this run
        retrieved_memories = {e.key: e.value for e in self.memory_store.get_all()}

        state = AgentState(user_input=user_input, max_steps=self.max_steps, status="running")
        current_context = user_input
        tool_schemas = self.registry.get_schemas() if self.registry.list_tools() else None

        while state.current_step < state.max_steps:
            state.current_step += 1

            # Build fresh system prompt with latest memory and conversation context
            system_prompt = self._build_system_prompt()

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
                return AgentResult(
                    final_response=state.final_response,
                    status=state.status,
                    steps_taken=state.current_step,
                    trace=state.trace,
                    retrieved_memories=retrieved_memories,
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
                self.conversation.add_message(role="assistant", content=final_text)
                return AgentResult(
                    final_response=state.final_response,
                    status=state.status,
                    steps_taken=state.current_step,
                    trace=state.trace,
                    retrieved_memories=retrieved_memories,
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

                # Execute tool safely via ToolRegistry
                tool_result = self.registry.execute_tool(tool_name, arguments)
                obs_content = tool_result.to_message_content()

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
        return AgentResult(
            final_response=state.final_response,
            status=state.status,
            steps_taken=state.current_step,
            trace=state.trace,
            retrieved_memories=retrieved_memories,
        )
