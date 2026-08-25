"""
src/agent/trace.py
===================
Structured Agent Execution Tracing.

What this module does
---------------------
- Defines TraceEventType: Standard event type constants.
- Defines TraceEvent: A discrete, structured record of an agent lifecycle event.
- Defines ExecutionTrace: A complete, serializable trace of an entire agent run.

Event Types:
  - execution_started   : User request received, execution begun
  - conversation_loaded : Prior conversation history retrieved
  - memory_retrieved    : Relevant persistent memories retrieved
  - decision            : LLM produced a decision (tool calls vs final text)
  - tool_call           : Tool invoked with validated arguments
  - tool_result         : Tool executed successfully with structured output
  - tool_error          : Tool failed due to invalid args, missing tool, or exception
  - final_response      : Agent generated the final natural language answer
  - message_stored      : Final assistant message stored to conversation history
  - terminated          : Execution ended (completed, max_steps_reached, error)
"""

from __future__ import annotations

import json
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any


class TraceEventType:
    """Standard event type constants for execution traces."""
    EXECUTION_STARTED = "execution_started"
    CONVERSATION_LOADED = "conversation_loaded"
    MEMORY_RETRIEVED = "memory_retrieved"
    DATE_RESOLVED = "date_resolved"
    DECISION = "decision"
    TOOL_CALL = "tool_call"
    TOOL_RESULT = "tool_result"
    TOOL_ERROR = "tool_error"
    TOOL_VALIDATION_FAILED = "tool_validation_failed"
    TOOL_RETRY = "tool_retry"
    DUPLICATE_ACTION_DETECTED = "duplicate_action_detected"
    NO_PROGRESS_DETECTED = "no_progress_detected"
    CONFLICT_DETECTED = "conflict_detected"
    RESOLUTION_APPLIED = "resolution_applied"
    RESOLUTION_REJECTED = "resolution_rejected"
    USER_DECISION_REQUIRED = "user_decision_required"
    RESCHEDULING_STARTED = "rescheduling_started"
    AFFECTED_TASKS_IDENTIFIED = "affected_tasks_identified"
    CANDIDATE_SLOTS_GENERATED = "candidate_slots_generated"
    RESCHEDULING_APPLIED = "rescheduling_applied"
    RESCHEDULING_FAILED = "rescheduling_failed"
    RESCHEDULING_DEPTH_LIMIT_REACHED = "rescheduling_depth_limit_reached"
    FINAL_RESPONSE = "final_response"
    MESSAGE_STORED = "message_stored"
    TOOL_ARGUMENT_NORMALIZED = "tool_argument_normalized"
    SCHEDULE_VALIDATED = "schedule_validated"
    APPROVAL_REQUIRED = "approval_required"
    APPROVAL_CREATED = "approval_created"
    APPROVAL_PENDING = "approval_pending"
    APPROVAL_APPROVED = "approval_approved"
    APPROVAL_REJECTED = "approval_rejected"
    APPROVAL_EXPIRED = "approval_expired"
    APPROVAL_EXECUTION_STARTED = "approval_execution_started"
    APPROVAL_EXECUTION_COMPLETED = "approval_execution_completed"
    APPROVAL_EXECUTION_FAILED = "approval_execution_failed"
    AGENT_COMPLETED = "agent_completed"
    AGENT_STOPPED = "agent_stopped"
    TERMINATED = "terminated"


@dataclass
class TraceEvent:
    """
    A single structured event in the Agent execution trace.

    Fields
    ------
    event     : Event identifier (from TraceEventType)
    step      : Execution loop iteration step number (1-indexed, 0 for start)
    timestamp : ISO-8601 UTC timestamp of event creation
    tool      : Name of tool (if tool-related event)
    arguments : Keyword arguments passed to tool (if tool_call)
    result    : Return value of tool (if tool_result)
    error     : Error description (if tool_error or error termination)
    response  : Final natural language response (if final_response)
    status    : Execution or tool status ('success', 'error', 'running', etc.)
    reason    : Termination reason ('completed', 'max_steps_reached', 'error')
    details   : Optional additional metadata dictionary
    """
    event: str
    step: int = 0
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    tool: str | None = None
    arguments: dict[str, Any] | None = None
    result: Any | None = None
    error: str | None = None
    response: str | None = None
    status: str | None = None
    reason: str | None = None
    details: dict[str, Any] | None = None

    def to_dict(self) -> dict[str, Any]:
        """
        Convert event to a clean, serializable dictionary.
        Only includes non-None fields to keep serialized payloads compact.
        """
        d: dict[str, Any] = {
            "event": self.event,
            "step": self.step,
            "timestamp": self.timestamp,
        }
        if self.tool is not None:
            d["tool"] = self.tool
        if self.arguments is not None:
            d["arguments"] = self.arguments
        if self.result is not None:
            d["result"] = self.result
        if self.error is not None:
            d["error"] = self.error
        if self.response is not None:
            d["response"] = self.response
        if self.status is not None:
            d["status"] = self.status
        if self.reason is not None:
            d["reason"] = self.reason
        if self.details is not None:
            d["details"] = self.details
        return d


@dataclass
class ExecutionTrace:
    """
    Complete structured execution trace for an entire Agent run.

    Provides programmatic inspection, filtering, and JSON serialization
    ready for future REST APIs or frontend trace viewers.
    """
    user_input: str
    execution_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    conversation_id: str | None = None
    events: list[TraceEvent] = field(default_factory=list)
    status: str = "running"
    total_steps: int = 0
    start_time: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    end_time: str | None = None

    @property
    def trace_id(self) -> str:
        """Alias for execution_id."""
        return self.execution_id

    def add_event(self, event: TraceEvent) -> None:
        """Append a trace event to this execution trace."""
        self.events.append(event)

    def get_events_by_type(self, event_type: str) -> list[TraceEvent]:
        """Return a list of events matching `event_type`."""
        return [e for e in self.events if e.event == event_type]

    def get_tool_calls(self) -> list[TraceEvent]:
        """Return all 'tool_call' events."""
        return self.get_events_by_type(TraceEventType.TOOL_CALL)

    def get_tool_results(self) -> list[TraceEvent]:
        """Return all 'tool_result' events."""
        return self.get_events_by_type(TraceEventType.TOOL_RESULT)

    def get_tool_errors(self) -> list[TraceEvent]:
        """Return all 'tool_error' events."""
        return self.get_events_by_type(TraceEventType.TOOL_ERROR)

    def get_tool_validation_errors(self) -> list[TraceEvent]:
        """Return all 'tool_validation_failed' events."""
        return self.get_events_by_type(TraceEventType.TOOL_VALIDATION_FAILED)

    def to_dict(self) -> dict[str, Any]:
        """
        Serialize the complete execution trace to a dictionary.
        Ready for JSON payloads and frontend consumption.
        """
        return {
            "trace_id": self.execution_id,
            "execution_id": self.execution_id,
            "conversation_id": self.conversation_id,
            "user_input": self.user_input,
            "status": self.status,
            "total_steps": self.total_steps,
            "start_time": self.start_time,
            "end_time": self.end_time,
            "events": [e.to_dict() for e in self.events],
        }

    def to_json(self, indent: int = 2) -> str:
        """Serialize the complete execution trace to a JSON formatted string."""
        return json.dumps(self.to_dict(), indent=indent, default=str)
