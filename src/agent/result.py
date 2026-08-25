"""
src/agent/result.py
====================
Structured result returned upon completion of the Agent loop.

What this module does
---------------------
- Defines AgentResult representing the final output of the StudyPlannerAgent.
- Holds both legacy AgentStepTrace list (for terminal rendering) and
  modern ExecutionTrace (for JSON serialization & API/frontend integration).
- Exposes conversation_id for multi-turn conversation tracking.
- Provides format_trace() for displaying human-readable multi-step execution traces,
  including any persistent memories retrieved before execution.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any

from src.agent.state import AgentStepTrace
from src.agent.trace import ExecutionTrace


@dataclass
class AgentResult:
    """
    Final result returned by the Agent after finishing its Plan -> Act -> Observe loop.

    Fields
    ------
    final_response     : The natural language answer produced for the user
    status             : Execution status ('completed', 'max_steps_exceeded', 'error')
    steps_taken        : Total iteration steps executed
    trace              : Structured step execution trace list (AgentStepTrace)
    retrieved_memories : Key/value pairs loaded from persistent memory at start of run
    execution_trace    : Full ExecutionTrace model containing structured TraceEvents
    conversation_id    : Identifier of the active multi-turn conversation
    """
    final_response: str
    status: str
    steps_taken: int
    trace: list[AgentStepTrace] = field(default_factory=list)
    retrieved_memories: dict[str, str] = field(default_factory=dict)
    execution_trace: ExecutionTrace | None = None
    conversation_id: str | None = None
    pending_approval: Any | None = None

    def format_trace(self) -> str:
        """
        Return a clean, human-readable multi-step execution trace string.
        Includes retrieved persistent memory context when available.
        """
        lines = []

        if self.retrieved_memories:
            lines.append("MEMORY RETRIEVED:")
            for k, v in self.retrieved_memories.items():
                lines.append(f"  {k} = {v}")
            lines.append("")

        lines.append(
            f"=== AGENT EXECUTION TRACE (Status: {self.status.upper()}, Steps: {self.steps_taken}) ==="
        )
        for t in self.trace:
            lines.append(str(t))
        return "\n".join(lines)

    def to_dict(self) -> dict[str, Any]:
        """Serialize AgentResult to dictionary."""
        d: dict[str, Any] = {
            "conversation_id": self.conversation_id,
            "final_response": self.final_response,
            "status": self.status,
            "steps_taken": self.steps_taken,
            "retrieved_memories": self.retrieved_memories,
        }
        if self.pending_approval is not None:
            if hasattr(self.pending_approval, "to_dict"):
                d["pending_approval"] = self.pending_approval.to_dict()
            else:
                d["pending_approval"] = self.pending_approval
        if self.execution_trace is not None:
            d["execution_trace"] = self.execution_trace.to_dict()
        return d

    def to_json(self, indent: int = 2) -> str:
        """Serialize AgentResult to JSON."""
        return json.dumps(self.to_dict(), indent=indent, default=str)

    def __str__(self) -> str:
        return self.final_response
