"""
src/agent/state.py
===================
Agent state tracking and structured step execution traces.

What this module does
---------------------
- Defines AgentStepTrace for recording structured decisions, tool calls, and observations.
- Defines AgentState to maintain iteration count, execution status, history, and trace.
- Excludes private chain-of-thought — only records structured actions and observations.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class AgentStepTrace:
    """
    Structured record of a single iteration step in the Plan -> Act -> Observe loop.

    Fields
    ------
    step        : Iteration step number (1-indexed)
    decision    : Type of decision ('tool_call', 'final', 'error')
    tool_name   : Name of the executed tool (if decision is 'tool_call')
    arguments   : Keyword arguments passed to the tool (if decision is 'tool_call')
    observation : Captured string result or error from the tool execution
    success     : True if the tool execution succeeded, False if it failed
    response    : Final response or error message (if decision is 'final' or 'error')
    """
    step: int
    decision: str
    tool_name: str | None = None
    arguments: dict[str, Any] | None = None
    observation: str | None = None
    success: bool | None = None
    response: str | None = None

    def __str__(self) -> str:
        if self.decision == "tool_call":
            status_str = "SUCCESS" if self.success else "FAILED"
            if self.tool_name == "save_memory" and self.arguments:
                k = self.arguments.get("key", "")
                v = self.arguments.get("value", "")
                return (
                    f"STEP {self.step} [ACT: save_memory]\n"
                    f"  MEMORY ACTION: save_memory\n"
                    f"  MEMORY SAVED: {k} = {v}\n"
                    f"  Observation ({status_str}): {self.observation}"
                )
            return (
                f"STEP {self.step} [ACT: {self.tool_name}]\n"
                f"  Arguments: {self.arguments}\n"
                f"  Observation ({status_str}): {self.observation}"
            )
        elif self.decision == "final":
            return f"STEP {self.step} [FINAL RESPONSE]\n  Response: {self.response}"
        else:
            return f"STEP {self.step} [ERROR]\n  Error: {self.response}"


@dataclass
class AgentState:
    """
    Explicit state maintained across Agent loop iterations.

    Fields
    ------
    user_input     : Original prompt from the user
    max_steps      : Maximum allowed iterations before loop terminates
    current_step   : Current iteration step count
    status         : Current status ('running', 'completed', 'max_steps_exceeded', 'error')
    final_response : Final natural language answer generated for the user
    trace          : List of structured AgentStepTrace objects
    history        : Conversation / observation history items
    """
    user_input: str
    max_steps: int = 10
    current_step: int = 0
    status: str = "initialized"
    final_response: str | None = None
    trace: list[AgentStepTrace] = field(default_factory=list)
    history: list[dict[str, str]] = field(default_factory=list)

    def add_trace_step(self, step_trace: AgentStepTrace) -> None:
        """Append a step trace to the state history."""
        self.trace.append(step_trace)
