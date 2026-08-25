"""
src/tools/registry.py
=====================
ToolRegistry manages tool registration, schema extraction, argument validation,
and safe tool execution.

Exposes:
    validate_arguments      - Validates tool kwargs against JSON Schema
    ToolRegistry            - Container for registering and executing tools
    create_default_registry - Factory pre-registering application tools
"""

from __future__ import annotations

from datetime import date
from typing import Any, Callable

from src.memory.store import AgentMemoryStore
from src.memory.task_memory import TaskMemory
from src.models.task import Priority
from src.tools.base import Tool, ToolResult
from src.tools.schedule_tool import schedule_tasks
from src.tools.task_tool import add_task


def validate_arguments(schema: dict[str, Any], arguments: dict[str, Any]) -> str | None:
    """
    Validate `arguments` against JSON Schema `schema`.

    Returns None if valid, or a descriptive error string if validation fails.

    Checks handled:
      1. Missing required parameters
      2. Unexpected parameters not listed in properties
      3. Incorrect data types (string, number, integer, boolean, etc.)
    """
    if not isinstance(arguments, dict):
        return f"Arguments must be a dictionary, got {type(arguments).__name__}."

    properties = schema.get("properties", {})
    required = schema.get("required", [])

    # 1. Required parameters check
    for req_field in required:
        if req_field not in arguments or arguments[req_field] is None:
            return f"Missing required argument: '{req_field}'."

    # 2. Unexpected parameters check
    allowed_fields = set(properties.keys())
    if allowed_fields:
        for key in arguments:
            if key not in allowed_fields:
                return (
                    f"Unexpected argument: '{key}'. "
                    f"Allowed arguments for this tool: {sorted(allowed_fields)}."
                )

    # 3. Type checks
    type_map = {
        "string": (str,),
        "number": (int, float),
        "integer": (int,),
        "boolean": (bool,),
        "array": (list, tuple),
        "object": (dict,),
    }

    for key, val in arguments.items():
        if key in properties:
            expected_type = properties[key].get("type")
            if expected_type in type_map:
                valid_types = type_map[expected_type]
                # Reject bool when int/float expected
                if expected_type in ("integer", "number") and isinstance(val, bool):
                    return f"Invalid type for argument '{key}': expected {expected_type}, got boolean."
                if not isinstance(val, valid_types):
                    return f"Invalid type for argument '{key}': expected {expected_type}, got {type(val).__name__}."

    return None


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
        Guards against invalid tool names, non-dict arguments, and execution errors.
        """
        if not isinstance(name, str) or not name.strip():
            return ToolResult(
                tool_name=str(name) if name is not None else "unknown",
                success=False,
                error="Invalid tool call: tool name must be a non-empty string.",
            )

        clean_name = name.strip()
        tool = self.get(clean_name)
        if not tool:
            return ToolResult(
                tool_name=clean_name,
                success=False,
                error=f"Tool '{clean_name}' is not registered in the ToolRegistry.",
            )

        if not isinstance(arguments, dict):
            return ToolResult(
                tool_name=clean_name,
                success=False,
                error=f"Invalid arguments for tool '{clean_name}': expected a dictionary, got {type(arguments).__name__}.",
            )

        # Validate arguments against schema
        err = validate_arguments(tool.parameters, arguments)
        if err:
            return ToolResult(
                tool_name=clean_name,
                success=False,
                error=err,
            )

        # Execute registered Python function safely
        return tool.execute(**arguments)


def create_default_registry(
    memory: TaskMemory | None = None,
    memory_store: AgentMemoryStore | None = None,
) -> ToolRegistry:
    """
    Factory creating a ToolRegistry pre-populated with application tools.

    Tools registered:
        - add_task       : Add a study task to TaskMemory
        - schedule_tasks : Generate a study schedule from pending tasks
        - save_memory    : Persist a key/value preference to AgentMemoryStore
        - get_memory     : Retrieve a stored memory entry
        - delete_memory  : Remove a stored memory entry
        - list_memories  : List all stored memory entries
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
        return str(res)

    # Register add_task tool
    registry.register(
        Tool(
            name="add_task",
            description=(
                "Add a new study task to the planner. Required arguments: "
                "name (str), due (YYYY-MM-DD date string), estimated_hours (number). "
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
                        "description": "Total study hours required e.g. 2.0 or 6.0",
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
                "Generate a study schedule from pending tasks stored in memory. "
                "Optional arguments: start_date (YYYY-MM-DD string), daily_hours (number)."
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
                        "description": "Maximum study hours per day e.g. 3.0 or 4.0",
                    },
                },
                "required": [],
            },
            func=_schedule_tasks_wrapper,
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

    # Register memory tools (Commit 12)
    if memory_store is not None:
        from src.tools.memory_tools import create_memory_tools  # local import to avoid circular
        for mem_tool in create_memory_tools(memory_store):
            registry.register(mem_tool)

    return registry
