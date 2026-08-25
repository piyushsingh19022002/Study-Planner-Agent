"""
src/agent/result.py
====================
Structured result returned upon completion of the Agent loop.

What this module does
---------------------
- Defines AgentResult representing the final output of the StudyPlannerAgent.
- Provides format_trace() for displaying human-readable multi-step execution traces.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from src.agent.state import AgentStepTrace


@dataclass
class AgentResult:
    """
    Final result returned by the Agent after finishing its Plan -> Act -> Observe loop.

    Fields
    ------
    final_response : The natural language answer produced for the user
    status         : Execution status ('completed', 'max_steps_exceeded', 'error')
    steps_taken    : Total iteration steps executed
    trace          : Structured step execution trace list
    """
    final_response: str
    status: str
    steps_taken: int
    trace: list[AgentStepTrace] = field(default_factory=list)

    def format_trace(self) -> str:
        """
        Return a clean, human-readable multi-step execution trace string.
        """
        lines = [
            f"=== AGENT EXECUTION TRACE (Status: {self.status.upper()}, Steps: {self.steps_taken}) ==="
        ]
        for t in self.trace:
            lines.append(str(t))
        return "\n".join(lines)

    def __str__(self) -> str:
        return self.final_response
