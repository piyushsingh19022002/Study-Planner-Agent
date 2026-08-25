"""
src/tools/memory_tools.py
==========================
Memory tools exposed to the LLM via the Tool Registry.

Tools provided
--------------
    save_memory(key, value)      — Store a key/value preference in persistent memory
    get_memory(key)              — Retrieve a single stored memory by key
    delete_memory(key)           — Remove a stored memory entry by key
    list_memories()              — List all currently stored memory entries

Security model
--------------
- The LLM calls these tools by name through the ToolRegistry.
- The application validates arguments before calling any function.
- The LLM NEVER writes directly to a file path — all writes go through
  AgentMemoryStore which controls the JSON file location and format.
"""

from __future__ import annotations

from src.memory.store import AgentMemoryStore
from src.tools.base import Tool


def create_memory_tools(memory_store: AgentMemoryStore) -> list[Tool]:
    """
    Create and return the list of memory-related Tool objects.

    Parameters
    ----------
    memory_store : The AgentMemoryStore instance to operate on.

    Returns
    -------
    list[Tool]
        Tool definitions for save_memory, get_memory, delete_memory, list_memories.
    """

    def _save_memory(key: str, value: str) -> str:
        existing = memory_store.get_memory(key=key)
        if existing is not None and str(existing.value).strip() == str(value).strip():
            return f"Memory already contains this value: [{existing.key}] = {existing.value}. No update needed."
        entry = memory_store.save_memory(key=key, value=value)
        return f"Memory saved: [{entry.key}] = {entry.value}"

    def _get_memory(key: str) -> str:
        entry = memory_store.get_memory(key=key)
        if entry is None:
            return f"No memory found for key '{key}'."
        return f"[{entry.key}] = {entry.value}"

    def _delete_memory(key: str) -> str:
        removed = memory_store.delete_memory(key=key)
        if removed:
            return f"Memory entry '{key}' deleted successfully."
        return f"No memory entry found for key '{key}'."

    def _list_memories() -> str:
        entries = memory_store.get_all()
        if not entries:
            return "No memories stored yet."
        lines = [f"{i+1}. [{e.key}] = {e.value}" for i, e in enumerate(entries)]
        return "Stored Memories:\n" + "\n".join(lines)

    return [
        Tool(
            name="save_memory",
            description=(
                "Save a user preference, habit, constraint, or recurring fact to persistent memory so it is remembered across sessions. "
                "You MUST call this tool whenever the user tells you a preference, study habit, preferred subject, study duration, or preferred time of day. "
                "Examples: save_memory(key='preferred_subject', value='DSA'), save_memory(key='daily_study_duration', value='2 hours'), save_memory(key='preferred_study_time', value='evening'). "
                "Do NOT use memory to store complete schedules or tasks."
            ),
            parameters={
                "type": "object",
                "properties": {
                    "key": {
                        "type": "string",
                        "description": "Category or attribute name, e.g. 'preferred_subject', 'daily_study_duration', 'preferred_study_time', 'target_exam'",
                    },
                    "value": {
                        "type": "string",
                        "description": "The preference value to remember, e.g. 'DSA', '2 hours', 'evening', 'Gate 2026'",
                    },
                },
                "required": ["key", "value"],
            },
            func=_save_memory,
        ),
        Tool(
            name="get_memory",
            description=(
                "Retrieve a single stored user preference or constraint by key from persistent storage (e.g. 'preferred_subject', 'daily_study_duration', 'target_exam'). "
                "Only accepts a 'key' parameter. Do NOT use get_memory for retrieving schedules or task lists; use 'get_current_schedule' or 'list_tasks' instead. "
                "Example: get_memory(key='preferred_subject')"
            ),
            parameters={
                "type": "object",
                "properties": {
                    "key": {
                        "type": "string",
                        "description": "The preference key to look up, e.g. 'preferred_subject', 'target_exam'",
                    },
                },
                "required": ["key"],
            },
            func=_get_memory,
        ),
        Tool(
            name="delete_memory",
            description="Delete a stored memory entry by key from persistent storage.",
            parameters={
                "type": "object",
                "properties": {
                    "key": {
                        "type": "string",
                        "description": "The key of the memory entry to delete",
                    },
                },
                "required": ["key"],
            },
            func=_delete_memory,
        ),
        Tool(
            name="list_memories",
            description="List all currently stored persistent memory entries.",
            parameters={
                "type": "object",
                "properties": {},
                "required": [],
            },
            func=_list_memories,
        ),
    ]
