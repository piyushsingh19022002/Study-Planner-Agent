"""
src/agent/agent.py
===================
StudyPlannerAgent — Orchestrates the Plan -> Act -> Observe loop.

Architecture
------------
                   StudyPlannerAgent
                          │
            ┌─────────────┴─────────────┐
            ↓                           ↓
       LLMClient                   ToolRegistry
   (generate prompt +           (execute_tool: add_task,
     tool definitions)            schedule_tasks, etc.)
            │                           │
            └─────────────┬─────────────┘
                          ↓
                      Observation
                          ↓
                      PLAN AGAIN
"""

from __future__ import annotations

import json
from typing import Any

from src.agent.result import AgentResult
from src.agent.state import AgentState, AgentStepTrace
from src.config.settings import settings
from src.llm import LLMClient, LLMError, LLMResponse, LLMToolCall
from src.memory.task_memory import TaskMemory
from src.tools.registry import ToolRegistry, create_default_registry


class StudyPlannerAgent:
    """
    Orchestrates user requests through the Plan -> Act -> Observe loop.
    """

    DEFAULT_SYSTEM_PROMPT = (
        "You are an autonomous Study Planner Agent.\n"
        "Your goal is to help students manage study tasks and generate study schedules.\n"
        "You have access to tools such as 'add_task' and 'schedule_tasks'.\n"
        "Use the tools whenever necessary to fulfill the user request.\n"
        "Once all necessary tools have executed, provide a clear final natural language response to the user."
    )

    def __init__(
        self,
        llm: LLMClient | None = None,
        registry: ToolRegistry | None = None,
        memory: TaskMemory | None = None,
        max_steps: int | None = None,
    ) -> None:
        """
        Initialise the Agent.

        Parameters
        ----------
        llm       : Provider-independent LLMClient instance (defaults to LLMClient())
        registry  : ToolRegistry instance (defaults to create_default_registry(memory))
        memory    : TaskMemory instance
        max_steps : Maximum iterations allowed before stopping (defaults to settings.max_agent_steps)
        """
        self.llm = llm if llm is not None else LLMClient()
        self.memory = memory if memory is not None else TaskMemory()
        self.registry = registry if registry is not None else create_default_registry(self.memory)

        if max_steps is not None and max_steps > 0:
            self.max_steps = max_steps
        else:
            self.max_steps = settings.max_agent_steps

    def run(self, user_input: str) -> AgentResult:
        """
        Execute the Plan -> Act -> Observe loop for the given user request.

        Flow
        ----
        1. PLAN : Ask LLM what to do next (with available tool schemas).
        2. ACT  : If LLM requests a tool, execute it via ToolRegistry.
        3. OBSERVE : Record tool result and append observation to context.
        4. Repeat until LLM provides a final text response, max_steps is reached, or an unrecoverable error occurs.

        Returns
        -------
        AgentResult
            Structured result containing final_response, status, steps_taken, and trace.
        """
        state = AgentState(user_input=user_input, max_steps=self.max_steps, status="running")

        current_context = user_input
        tool_schemas = self.registry.get_schemas() if self.registry.list_tools() else None

        while state.current_step < state.max_steps:
            state.current_step += 1

            # --------------------------------------------------------------
            # 1. PLAN — Ask LLM for next decision
            # --------------------------------------------------------------
            try:
                llm_response: LLMResponse = self.llm.generate(
                    system_prompt=self.DEFAULT_SYSTEM_PROMPT,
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
                )

            # Check if LLM provided a final response or requested a tool
            if not llm_response.has_tool_calls:
                # ----------------------------------------------------------
                # STOP CONDITION 1: Final response produced by LLM
                # ----------------------------------------------------------
                final_text = str(llm_response).strip()
                if not final_text:
                    final_text = "Task processed successfully."

                state.status = "completed"
                state.final_response = final_text
                state.add_trace_step(
                    AgentStepTrace(
                        step=state.current_step,
                        decision="final",
                        response=final_text,
                    )
                )
                return AgentResult(
                    final_response=state.final_response,
                    status=state.status,
                    steps_taken=state.current_step,
                    trace=state.trace,
                )

            # --------------------------------------------------------------
            # 2. ACT & 3. OBSERVE — Execute requested tool(s) and record result
            # --------------------------------------------------------------
            step_observations: list[str] = []

            for tool_call in llm_response.tool_calls:
                tool_name = tool_call.name
                arguments = tool_call.arguments

                # ACT: Execute registered tool via ToolRegistry (never uses eval/exec)
                tool_result = self.registry.execute_tool(tool_name, arguments)

                # OBSERVE: Capture observation
                obs_content = tool_result.to_message_content()
                step_observations.append(
                    f"Tool: '{tool_name}' | Arguments: {json.dumps(arguments)} | "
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

            # Update context for next iteration (PLAN AGAIN)
            obs_block = "\n".join(step_observations)
            current_context = (
                f"{current_context}\n\n"
                f"--- Observation (Step {state.current_step}) ---\n"
                f"{obs_block}\n\n"
                f"What should the Agent do next? If no more actions are needed, provide the final response."
            )

        # ------------------------------------------------------------------
        # STOP CONDITION 2: Maximum steps reached
        # ------------------------------------------------------------------
        state.status = "max_steps_exceeded"
        state.final_response = (
            f"Agent stopped because the maximum number of steps ({self.max_steps}) was reached."
        )
        return AgentResult(
            final_response=state.final_response,
            status=state.status,
            steps_taken=state.current_step,
            trace=state.trace,
        )
