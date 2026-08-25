"""
main.py
=======
Main interactive entry point for the Study Planner Agent.

How to run:
    python main.py

Commands available in interactive mode:
    • Type any natural language prompt (e.g. "Add a 3 hour OS task due on 2026-08-30 with HIGH priority")
    • 'exit' or 'quit' to exit
    • 'status' to view configuration status
    • 'tasks' to view current tasks stored in memory
    • 'memories' to view persistent memory entries
"""

from __future__ import annotations

import sys

from src.agent import StudyPlannerAgent
from src.config.settings import settings
from src.memory import AgentMemoryStore, ConversationHistory, TaskMemory
from src.tools import create_default_registry


def print_banner() -> None:
    print("=" * 65)
    print("  📚 Study Planner Agent — Autonomous AI Study Assistant")
    print("=" * 65)
    print("Type your message below. Type 'exit' to quit, 'status' for config,\n'tasks' for current tasks, 'memories' for stored preferences.\n")


def print_status() -> None:
    print("\n--- Current Configuration ---")
    for key, value in settings.status().items():
        print(f"  {key:26}: {value}")
    print()


def print_tasks(task_memory: TaskMemory) -> None:
    tasks = task_memory.get_all()
    print("\n--- Current Tasks in Memory ---")
    if not tasks:
        print("  (No tasks added yet)")
    else:
        for idx, t in enumerate(tasks, 1):
            print(f"  {idx}. [{t.priority.value.upper()}] {t.name} (Due: {t.due}, {t.estimated_hours} hrs, Status: {t.status.value})")
    print()


def print_memories(memory_store: AgentMemoryStore) -> None:
    entries = memory_store.get_all()
    print("\n--- Persistent Memories ---")
    if not entries:
        print("  (No persistent preferences stored yet)")
    else:
        for idx, e in enumerate(entries, 1):
            print(f"  {idx}. [{e.key}] = {e.value}")
    print()


def run_interactive() -> None:
    print_banner()

    # Initialise shared application state
    task_memory = TaskMemory()
    memory_store = AgentMemoryStore()
    conversation = ConversationHistory()
    registry = create_default_registry(memory=task_memory, memory_store=memory_store)

    agent = StudyPlannerAgent(
        registry=registry,
        task_memory=task_memory,
        memory_store=memory_store,
        conversation=conversation,
    )

    while True:
        try:
            user_input = input("\n👤 You > ").strip()
        except (KeyboardInterrupt, EOFError):
            print("\n\nGoodbye! Happy studying! 🎓")
            break

        if not user_input:
            continue

        cmd = user_input.lower()
        if cmd in ("exit", "quit", "q"):
            print("\nGoodbye! Happy studying! 🎓")
            break
        elif cmd == "status":
            print_status()
            continue
        elif cmd == "tasks":
            print_tasks(task_memory)
            continue
        elif cmd == "memories":
            print_memories(memory_store)
            continue

        print("\n🤖 Agent thinking & planning...")
        result = agent.run(user_input)

        print("\n" + result.format_trace())
        print(f"\n🤖 Agent > {result.final_response}")


def main() -> None:
    if len(sys.argv) > 1:
        # One-off query mode from CLI arguments: python main.py "Add task OS"
        prompt = " ".join(sys.argv[1:])
        agent = StudyPlannerAgent()
        result = agent.run(prompt)
        print("\n" + result.format_trace())
        print(f"\nResponse: {result.final_response}")
    else:
        run_interactive()


if __name__ == "__main__":
    main()
