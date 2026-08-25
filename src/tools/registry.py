"""
src/tools/registry.py
=====================
ToolRegistry manages tool registration, schema extraction, argument validation,
safe type normalization, and execution.

Exposes:
    validate_arguments               - Validates tool kwargs against JSON Schema
    validate_and_normalize_arguments - Validates and safely normalizes tool kwargs
    ToolRegistry                     - Container for registering and executing tools
    create_default_registry          - Factory pre-registering application tools
"""

from __future__ import annotations

import json
from datetime import date
from typing import Any, Callable

from src.memory.store import AgentMemoryStore
from src.memory.task_memory import TaskMemory
from src.models.task import Priority
from src.tools.base import Tool, ToolErrorType, ToolResult
from src.tools.schedule_tool import schedule_tasks
from src.tools.task_tool import add_task


def validate_and_normalize_arguments(
    schema: dict[str, Any],
    arguments: dict[str, Any],
) -> tuple[dict[str, Any] | None, str | None, str | None]:
    """
    Validate and safely normalize `arguments` against JSON Schema `schema`.

    Returns
    -------
    tuple[dict[str, Any] | None, str | None, str | None]
        (normalized_arguments, error_message, error_type)
        If valid: (normalized_dict, None, None)
        If invalid: (None, error_description, error_type)

    Checks & Normalizations handled:
      1. Dict type check (VALIDATION_ERROR)
      2. Missing required parameters check (MISSING_ARGUMENT)
      3. Unexpected parameters not listed in schema (UNKNOWN_ARGUMENT)
      4. Safe type normalization:
         - number: '6' -> 6.0, '1.5' -> 1.5, int -> float/int, reject 'abc' (TYPE_ERROR)
         - integer: '6' -> 6, float(6.0) -> 6, reject '6.5', reject 'abc' (TYPE_ERROR)
         - string: int/float/bool -> str(val) (TYPE_ERROR for complex)
         - boolean: 'true'/'false' -> True/False
         - array / object: validate container types
    """
    if not isinstance(arguments, dict):
        return (
            None,
            f"Arguments must be a dictionary, got {type(arguments).__name__}.",
            ToolErrorType.VALIDATION_ERROR,
        )

    properties = schema.get("properties", {})
    required = schema.get("required", [])

    # 1. Required parameters check
    for req_field in required:
        if req_field not in arguments or arguments[req_field] is None:
            return (
                None,
                f"Missing required argument: '{req_field}'.",
                ToolErrorType.MISSING_ARGUMENT,
            )

    # 2. Unexpected parameters check
    allowed_fields = set(properties.keys())
    if allowed_fields:
        for key in arguments:
            if key not in allowed_fields:
                return (
                    None,
                    f"Unexpected argument: '{key}'. "
                    f"Allowed arguments for this tool: {sorted(allowed_fields)}.",
                    ToolErrorType.UNKNOWN_ARGUMENT,
                )

    # 3. Type normalization & validation
    normalized_args: dict[str, Any] = dict(arguments)

    for key, val in arguments.items():
        if key in properties:
            expected_type = properties[key].get("type")
            if not expected_type:
                continue

            if expected_type == "number":
                if isinstance(val, bool):
                    return (
                        None,
                        f"Invalid type for argument '{key}': expected number, got boolean.",
                        ToolErrorType.TYPE_ERROR,
                    )
                if isinstance(val, (int, float)):
                    normalized_args[key] = val
                elif isinstance(val, str):
                    try:
                        num_val = float(val.strip())
                        normalized_args[key] = int(num_val) if num_val.is_integer() else num_val
                    except ValueError:
                        return (
                            None,
                            f"Invalid type for argument '{key}': expected number, got str '{val}'.",
                            ToolErrorType.TYPE_ERROR,
                        )
                else:
                    return (
                        None,
                        f"Invalid type for argument '{key}': expected number, got {type(val).__name__}.",
                        ToolErrorType.TYPE_ERROR,
                    )

            elif expected_type == "integer":
                if isinstance(val, bool):
                    return (
                        None,
                        f"Invalid type for argument '{key}': expected integer, got boolean.",
                        ToolErrorType.TYPE_ERROR,
                    )
                if isinstance(val, int):
                    normalized_args[key] = val
                elif isinstance(val, float):
                    if val.is_integer():
                        normalized_args[key] = int(val)
                    else:
                        return (
                            None,
                            f"Invalid type for argument '{key}': expected integer, got non-integer float {val}.",
                            ToolErrorType.TYPE_ERROR,
                        )
                elif isinstance(val, str):
                    try:
                        num_val = float(val.strip())
                        if num_val.is_integer():
                            normalized_args[key] = int(num_val)
                        else:
                            return (
                                None,
                                f"Invalid type for argument '{key}': expected integer, got float '{val}'.",
                                ToolErrorType.TYPE_ERROR,
                            )
                    except ValueError:
                        return (
                            None,
                            f"Invalid type for argument '{key}': expected integer, got str '{val}'.",
                            ToolErrorType.TYPE_ERROR,
                        )
                else:
                    return (
                        None,
                        f"Invalid type for argument '{key}': expected integer, got {type(val).__name__}.",
                        ToolErrorType.TYPE_ERROR,
                    )

            elif expected_type == "string":
                if isinstance(val, str):
                    normalized_args[key] = val
                elif isinstance(val, (int, float, bool)):
                    normalized_args[key] = str(val)
                else:
                    return (
                        None,
                        f"Invalid type for argument '{key}': expected string, got {type(val).__name__}.",
                        ToolErrorType.TYPE_ERROR,
                    )

            elif expected_type == "boolean":
                if isinstance(val, bool):
                    normalized_args[key] = val
                elif isinstance(val, str):
                    v_clean = val.strip().lower()
                    if v_clean in ("true", "1", "yes"):
                        normalized_args[key] = True
                    elif v_clean in ("false", "0", "no"):
                        normalized_args[key] = False
                    else:
                        return (
                            None,
                            f"Invalid type for argument '{key}': expected boolean, got str '{val}'.",
                            ToolErrorType.TYPE_ERROR,
                        )
                else:
                    return (
                        None,
                        f"Invalid type for argument '{key}': expected boolean, got {type(val).__name__}.",
                        ToolErrorType.TYPE_ERROR,
                    )

            elif expected_type == "array":
                if isinstance(val, (list, tuple)):
                    normalized_args[key] = list(val)
                elif isinstance(val, str):
                    try:
                        parsed = json.loads(val.strip())
                        if isinstance(parsed, list):
                            normalized_args[key] = parsed
                        else:
                            return (
                                None,
                                f"Invalid type for argument '{key}': expected array, got str '{val}'.",
                                ToolErrorType.TYPE_ERROR,
                            )
                    except Exception:
                        return (
                            None,
                            f"Invalid type for argument '{key}': expected array, got str '{val}'.",
                            ToolErrorType.TYPE_ERROR,
                        )
                else:
                    return (
                        None,
                        f"Invalid type for argument '{key}': expected array, got {type(val).__name__}.",
                        ToolErrorType.TYPE_ERROR,
                    )

            elif expected_type == "object":
                if isinstance(val, dict):
                    normalized_args[key] = val
                elif isinstance(val, str):
                    try:
                        parsed = json.loads(val.strip())
                        if isinstance(parsed, dict):
                            normalized_args[key] = parsed
                        else:
                            return (
                                None,
                                f"Invalid type for argument '{key}': expected object, got str '{val}'.",
                                ToolErrorType.TYPE_ERROR,
                            )
                    except Exception:
                        return (
                            None,
                            f"Invalid type for argument '{key}': expected object, got str '{val}'.",
                            ToolErrorType.TYPE_ERROR,
                        )
                else:
                    return (
                        None,
                        f"Invalid type for argument '{key}': expected object, got {type(val).__name__}.",
                        ToolErrorType.TYPE_ERROR,
                    )

    return (normalized_args, None, None)


def validate_arguments(schema: dict[str, Any], arguments: dict[str, Any]) -> str | None:
    """
    Validate `arguments` against JSON Schema `schema`.

    Returns None if valid, or a descriptive error string if validation fails.
    Maintained for backward compatibility.
    """
    _, err, _ = validate_and_normalize_arguments(schema, arguments)
    return err


class ToolRegistry:
    """
    Registry for managing tools available to the LLM.

    Maintains a mapping of tool_name -> Tool.
    Exposes safe lookup, registration, schema extraction, and tool execution.
    """

    def __init__(self) -> None:
        self._tools: dict[str, Tool] = {}

    def register(self, tool: Tool) -> None:
        """Register a Tool instance."""
        if not isinstance(tool, Tool):
            raise TypeError(f"Expected a Tool instance, got {type(tool).__name__}.")
        self._tools[tool.name] = tool

    def get(self, name: str) -> Tool | None:
        """Retrieve a Tool by name, or None if not registered."""
        return self._tools.get(name)

    def get_tool(self, name: str) -> Tool | None:
        """Alias for get(name)."""
        return self.get(name)

    def has_tool(self, name: str) -> bool:
        """Return True if a tool is registered under `name`."""
        return name in self._tools

    def list_tools(self) -> list[Tool]:
        """Return a list of all registered Tool instances."""
        return list(self._tools.values())

    def get_schemas(self) -> list[dict[str, Any]]:
        """Return a list of OpenAI/Groq/Ollama-compatible tool schemas."""
        return [tool.to_openai_tool() for tool in self._tools.values()]

    def execute_tool(self, name: str, arguments: dict[str, Any]) -> ToolResult:
        """
        Safely look up, validate arguments for, and execute a tool by name.

        SECURITY: NEVER uses eval() or exec(). Only registered functions can execute.
        Guards against invalid tool names, non-dict arguments, type mismatches,
        and execution errors.
        """
        if not isinstance(name, str) or not name.strip():
            return ToolResult(
                tool_name=str(name) if name is not None else "unknown",
                success=False,
                error="Invalid tool call: tool name must be a non-empty string.",
                error_type=ToolErrorType.VALIDATION_ERROR,
            )

        clean_name = name.strip()
        tool = self.get(clean_name)
        if not tool:
            return ToolResult(
                tool_name=clean_name,
                success=False,
                error=f"Tool '{clean_name}' is not registered in the ToolRegistry.",
                error_type=ToolErrorType.UNKNOWN_ARGUMENT,
            )

        if not isinstance(arguments, dict):
            return ToolResult(
                tool_name=clean_name,
                success=False,
                error=f"Invalid arguments for tool '{clean_name}': expected a dictionary, got {type(arguments).__name__}.",
                error_type=ToolErrorType.VALIDATION_ERROR,
            )

        # Validate & normalize arguments against schema
        norm_args, err, err_type = validate_and_normalize_arguments(tool.parameters, arguments)
        if err:
            return ToolResult(
                tool_name=clean_name,
                success=False,
                error=err,
                error_type=err_type,
            )

        # Execute registered Python function safely with normalized arguments
        return tool.execute(**(norm_args or {}))


def create_default_registry(
    memory: TaskMemory | None = None,
    memory_store: AgentMemoryStore | None = None,
    approval_manager: Any | None = None,
) -> ToolRegistry:
    """
    Factory function creating a ToolRegistry pre-registered with default tools.

    Parameters
    ----------
    memory           : TaskMemory instance (defaults to a fresh TaskMemory)
    memory_store     : AgentMemoryStore instance (for persistent key-value preferences)
    approval_manager : ApprovalManager instance (for human approval workflow)

    Tools registered:
        - add_task                 : Add a study task to TaskMemory
        - schedule_tasks           : Generate a study schedule from pending tasks
        - get_current_schedule     : Retrieve current schedule from actual state
        - list_tasks               : List all study tasks in planner memory
        - resolve_schedule_conflict: Conflict resolution for sessions
        - adaptive_reschedule      : Dynamic schedule adjustment
        - save_memory              : Persist a key/value preference
        - get_memory               : Retrieve a stored memory entry
        - delete_memory            : Remove a stored memory entry
        - list_memories            : List all stored memory entries
        - request_approval         : Create a pending approval request
        - approve_action           : Approve a pending action
        - reject_action            : Reject a pending action
        - get_pending_approvals    : List pending approval requests
    """
    registry = ToolRegistry()
    task_mem = memory if memory is not None else TaskMemory()

    # Helper wrapper for add_task
    def _add_task_wrapper(
        name: str,
        due: str | date,
        estimated_hours: float | int,
        priority: str | Priority = Priority.MEDIUM,
    ):
        # Convert ISO date string if passed e.g. "2026-08-28"
        if isinstance(due, str):
            due = date.fromisoformat(due.strip())

        # Convert priority string if passed e.g. "HIGH"
        if isinstance(priority, str):
            priority_str = priority.strip().upper()
            try:
                priority = Priority[priority_str]
            except KeyError:
                try:
                    priority = Priority(priority.strip().lower())
                except ValueError:
                    raise ValueError(
                        f"Invalid priority '{priority}'. Must be 'HIGH', 'MEDIUM', or 'LOW'."
                    )

        t = add_task(
            name=name,
            due=due,
            estimated_hours=float(estimated_hours),
            priority=priority,
        )
        task_mem.add(t)
        return (
            f"Task '{t.name}' added successfully with ID '{t.id}' "
            f"(due {t.due}, {t.estimated_hours} hrs, priority {t.priority.value})."
        )

    # Helper wrapper for schedule_tasks
    def _schedule_tasks_wrapper(
        start_date: str | date | None = None,
        daily_hours: float | int = 4.0,
    ):
        if start_date is None:
            start_date_obj = date.today()
        elif isinstance(start_date, str):
            start_date_obj = date.fromisoformat(start_date.strip())
        else:
            start_date_obj = start_date

        res = schedule_tasks(
            memory=task_mem,
            start_date=start_date_obj,
            daily_hours=float(daily_hours),
        )
        if not res.sessions:
            if len(task_mem) == 0:
                return (
                    "Schedule result: 0 sessions generated. There are no study tasks in the planner. "
                    "Please create tasks using 'add_task' first."
                )
            else:
                return str(res) + "\nNote: 0 study sessions could be scheduled from existing tasks."
        return str(res)

    # Helper wrapper for get_current_schedule (state-driven current plan)
    def _get_current_schedule_wrapper(
        start_date: str | date | None = None,
        daily_hours: float | int = 4.0,
    ):
        if start_date is None:
            start_date_obj = date.today()
        elif isinstance(start_date, str):
            start_date_obj = date.fromisoformat(start_date.strip())
        else:
            start_date_obj = start_date

        res = schedule_tasks(
            memory=task_mem,
            start_date=start_date_obj,
            daily_hours=float(daily_hours),
        )
        if not res.sessions:
            return "No study sessions are currently scheduled. (0 tasks available in planner)"
        return str(res)

    # Helper wrapper for list_tasks (state-driven task listing)
    def _list_tasks_wrapper(status: str | None = None):
        tasks = task_mem.get_all()
        if not tasks:
            return "No study tasks currently exist in the planner."
        if status:
            st_clean = status.strip().lower()
            tasks = [t for t in tasks if t.status.value.lower() == st_clean]
            if not tasks:
                return f"No study tasks found with status '{status}'."
        lines = [
            f"{i+1}. [{t.priority.value.upper()}] {t.name} (Due: {t.due}, {t.estimated_hours} hrs, Status: {t.status.value}, ID: {t.id})"
            for i, t in enumerate(tasks)
        ]
        return "Current Tasks in Planner:\n" + "\n".join(lines)

    # Register add_task tool
    registry.register(
        Tool(
            name="add_task",
            description=(
                "Add a new study task to the planner. Required arguments: "
                "name (str), due (YYYY-MM-DD date string), estimated_hours (number e.g. 2 or 1.5). "
                "Optional argument: priority ('HIGH', 'MEDIUM', 'LOW')."
            ),
            parameters={
                "type": "object",
                "properties": {
                    "name": {
                        "type": "string",
                        "description": "Short description of task e.g. 'DBMS Exam revision', 'Arrays DSA'",
                    },
                    "due": {
                        "type": "string",
                        "description": "Deadline in YYYY-MM-DD format e.g. '2026-08-28'",
                    },
                    "estimated_hours": {
                        "type": "number",
                        "description": "Total study hours required as a number e.g. 2.0 or 1.0",
                    },
                    "priority": {
                        "type": "string",
                        "description": "Priority: 'HIGH', 'MEDIUM', or 'LOW'",
                    },
                },
                "required": ["name", "due", "estimated_hours"],
            },
            func=_add_task_wrapper,
        )
    )

    # Register schedule_tasks tool
    registry.register(
        Tool(
            name="schedule_tasks",
            description=(
                "Generate an optimized day-by-day study schedule from pending tasks stored in memory. "
                "Optional arguments: start_date (YYYY-MM-DD string), daily_hours (number e.g. 4.0 or 2.0)."
            ),
            parameters={
                "type": "object",
                "properties": {
                    "start_date": {
                        "type": "string",
                        "description": "Start date for schedule in YYYY-MM-DD format e.g. '2026-08-25'",
                    },
                    "daily_hours": {
                        "type": "number",
                        "description": "Maximum study hours per day as a number e.g. 3.0 or 4.0",
                    },
                },
                "required": [],
            },
            func=_schedule_tasks_wrapper,
        )
    )

    # Register get_current_schedule tool
    registry.register(
        Tool(
            name="get_current_schedule",
            description=(
                "Retrieve the user's current study plan and scheduled sessions from actual application state. "
                "Use this whenever the user asks 'Give me my current plan', 'Show my schedule', or 'What is my plan?'. "
                "Optional arguments: start_date (YYYY-MM-DD string), daily_hours (number)."
            ),
            parameters={
                "type": "object",
                "properties": {
                    "start_date": {
                        "type": "string",
                        "description": "Optional start date in YYYY-MM-DD format",
                    },
                    "daily_hours": {
                        "type": "number",
                        "description": "Optional daily study capacity in hours",
                    },
                },
                "required": [],
            },
            func=_get_current_schedule_wrapper,
        )
    )

    # Register list_tasks tool
    registry.register(
        Tool(
            name="list_tasks",
            description=(
                "List all study tasks currently stored in planner memory. "
                "Use this to inspect existing tasks, due dates, hours, and status. "
                "Optional argument: status ('pending', 'completed', 'all')."
            ),
            parameters={
                "type": "object",
                "properties": {
                    "status": {
                        "type": "string",
                        "description": "Optional filter by status ('pending', 'completed', 'all')",
                    },
                },
                "required": [],
            },
            func=_list_tasks_wrapper,
        )
    )

    # Register resolve_schedule_conflict tool (Commit 16)
    from src.tools.conflict_tool import resolve_conflict_tool
    registry.register(
        Tool(
            name="resolve_schedule_conflict",
            description=(
                "Detect schedule time conflicts for a proposed study session and compute an intelligent resolution. "
                "Required arguments: task_name (str), start_time (str e.g. '18:30' or '6:30 PM'), end_time (str e.g. '19:30' or '7:30 PM'). "
                "Optional arguments: priority ('HIGH', 'MEDIUM', 'LOW'), existing_slots (list of slot dicts), preferred_time_of_day (str)."
            ),
            parameters={
                "type": "object",
                "properties": {
                    "task_name": {
                        "type": "string",
                        "description": "Name of proposed task e.g. 'DBMS revision'",
                    },
                    "start_time": {
                        "type": "string",
                        "description": "Proposed start time e.g. '18:30' or '6:30 PM'",
                    },
                    "end_time": {
                        "type": "string",
                        "description": "Proposed end time e.g. '19:30' or '7:30 PM'",
                    },
                    "priority": {
                        "type": "string",
                        "description": "Priority level ('HIGH', 'MEDIUM', 'LOW')",
                    },
                    "existing_slots": {
                        "type": "array",
                        "description": "List of currently scheduled session dicts",
                    },
                    "preferred_time_of_day": {
                        "type": "string",
                        "description": "User preference e.g. 'evening', 'morning'",
                    },
                },
                "required": ["task_name", "start_time", "end_time"],
            },
            func=resolve_conflict_tool,
        )
    )

    # Register adaptive_reschedule tool (Commit 17)
    from src.tools.reschedule_tool import adaptive_reschedule_tool
    registry.register(
        Tool(
            name="adaptive_reschedule",
            description=(
                "Adaptively insert a new task or fixed event into the schedule by shifting affected flexible tasks to valid non-overlapping slots. "
                "Required arguments: event_name (str), start_time (str e.g. '18:30' or '6:30 PM'), end_time (str e.g. '19:30' or '7:30 PM'). "
                "Optional arguments: is_fixed (bool), priority ('HIGH', 'MEDIUM', 'LOW'), existing_slots (list of slot dicts), preferred_time_of_day (str)."
            ),
            parameters={
                "type": "object",
                "properties": {
                    "event_name": {
                        "type": "string",
                        "description": "Name of event or task e.g. 'College Class', 'DSA Study'",
                    },
                    "start_time": {
                        "type": "string",
                        "description": "Start time e.g. '18:30' or '6:30 PM'",
                    },
                    "end_time": {
                        "type": "string",
                        "description": "End time e.g. '19:30' or '7:30 PM'",
                    },
                    "is_fixed": {
                        "type": "boolean",
                        "description": "True if event is fixed and cannot be moved automatically",
                    },
                    "priority": {
                        "type": "string",
                        "description": "Priority level ('HIGH', 'MEDIUM', 'LOW')",
                    },
                    "existing_slots": {
                        "type": "array",
                        "description": "List of currently scheduled session dicts",
                    },
                    "preferred_time_of_day": {
                        "type": "string",
                        "description": "User preference e.g. 'evening', 'morning'",
                    },
                },
                "required": ["event_name", "start_time", "end_time"],
            },
            func=adaptive_reschedule_tool,
        )
    )

    # Register memory tools (Commit 12)
    if memory_store is not None:
        from src.tools.memory_tools import create_memory_tools  # local import to avoid circular
        for mem_tool in create_memory_tools(memory_store):
            registry.register(mem_tool)

    # Register human approval tools (Commit 18)
    if approval_manager is not None:
        from src.tools.approval_tools import create_approval_tools
        for app_tool in create_approval_tools(approval_manager):
            registry.register(app_tool)

    return registry
