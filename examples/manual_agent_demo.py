"""
examples/manual_agent_demo.py
==============================
Manual demo script for StudyPlannerAgent demonstrating the Plan -> Act -> Observe loop.

Demonstrates:
  USER
   ↓
  STEP 1: PLAN -> ACT (add_task) -> OBSERVE
   ↓
  STEP 2: PLAN AGAIN -> ACT (schedule_tasks) -> OBSERVE
   ↓
  STEP 3: PLAN AGAIN -> FINAL RESPONSE
   ↓
  PRINT STRUCTURED EXECUTION TRACE

HOW TO RUN
----------
1. Configure your .env file (e.g. LLM_PROVIDER=groq or LLM_PROVIDER=ollama or LLM_PROVIDER=auto).
2. Run from project root:
       python examples/manual_agent_demo.py
"""

from src.agent import StudyPlannerAgent
from src.config.settings import settings
from src.memory import TaskMemory
from src.tools import create_default_registry


def main() -> None:
    print("=" * 70)
    print("Study Planner Agent — Plan -> Act -> Observe Loop Demo")
    print("=" * 70)

    print("\nConfiguration Status:")
    for k, v in settings.status().items():
        print(f"  {k}: {v}")

    # Set up TaskMemory, ToolRegistry, and Agent
    memory = TaskMemory()
    registry = create_default_registry(memory)

    agent = StudyPlannerAgent(
        registry=registry,
        memory=memory,
        max_steps=5,
    )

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
        tasks = memory.get_all()
        for t in tasks:
            print(f"  • Task: '{t.name}' | Due: {t.due} | Hours: {t.estimated_hours} | Priority: {t.priority.value}")

    except Exception as exc:
        print(f"\n❌ Execution Error: {exc}")


if __name__ == "__main__":
    main()
