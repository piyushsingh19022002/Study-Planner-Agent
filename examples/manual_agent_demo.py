"""
examples/manual_agent_demo.py
==============================
Manual demo script for StudyPlannerAgent demonstrating:
  1. Memory retrieval & context injection
  2. Plan -> Act -> Observe loop
  3. Multi-step tool calls (add_task, schedule_tasks, save_memory)
  4. Memory persistence across sessions

HOW TO RUN
----------
1. Configure your .env file (LLM_PROVIDER=groq or LLM_PROVIDER=ollama or LLM_PROVIDER=auto).
2. Run from project root:
       python examples/manual_agent_demo.py
"""

from __future__ import annotations

from src.agent import StudyPlannerAgent
from src.config.settings import settings
from src.memory import AgentMemoryStore, ConversationHistory, TaskMemory
from src.tools import create_default_registry


def main() -> None:
    print("=" * 70)
    print("Study Planner Agent — Plan -> Act -> Observe + Persistent Memory Demo")
    print("=" * 70)

    print("\nConfiguration Status:")
    for k, v in settings.status().items():
        print(f"  {k:26}: {v}")

    # Set up TaskMemory, AgentMemoryStore, ToolRegistry, and Agent
    task_memory = TaskMemory()
    memory_store = AgentMemoryStore()
    conversation = ConversationHistory()
    registry = create_default_registry(memory=task_memory, memory_store=memory_store)

    agent = StudyPlannerAgent(
        registry=registry,
        task_memory=task_memory,
        memory_store=memory_store,
        conversation=conversation,
        max_steps=5,
    )

    print(f"\nPersistent Memory File: {memory_store.file_path}")
    print(f"Loaded Stored Entries:  {memory_store.count()}")
    for e in memory_store.get_all():
        print(f"  • [{e.key}] = {e.value}")

    user_prompt = (
        "Add 'Arrays & Hashing' as a 2-hour DSA study task due on 2026-08-28 with HIGH priority, "
        "and then generate my study schedule starting from 2026-08-25."
    )

    print(f"\n[USER PROMPT]\n\"{user_prompt}\"\n")
    print("Running Agent Loop...\n")

    try:
        result = agent.run(user_prompt)

        print("\n" + result.format_trace())
        print("\n" + "=" * 70)
        print("FINAL RESPONSE:")
        print(f"  {result.final_response}")
        print("=" * 70)

        print("\nTaskMemory State:")
        tasks = task_memory.get_all()
        for t in tasks:
            print(f"  • Task: '{t.name}' | Due: {t.due} | Hours: {t.estimated_hours} | Priority: {t.priority.value}")

        print("\nAgentMemoryStore State:")
        memories = memory_store.get_all()
        for m in memories:
            print(f"  • [{m.key}] = {m.value}")

    except Exception as exc:
        print(f"\n❌ Execution Error: {exc}")


if __name__ == "__main__":
    main()
