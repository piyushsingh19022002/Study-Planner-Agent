"""
examples/manual_tool_calling_test.py
=====================================
Manual smoke test for LLM Tool Calling.

Demonstrates end-to-end tool calling with real Groq or Ollama providers:
1. User asks a natural language question (e.g. "Add Arrays as a 2-hour DSA study task due on 2026-08-28").
2. LLM requests tool call (add_task).
3. ToolRegistry validates arguments and executes add_task.
4. ToolResult is captured and sent back to LLM.
5. LLM generates final natural language response.

HOW TO USE
----------
1. Configure your .env file:
   LLM_PROVIDER=groq
   GROQ_API_KEY=gsk_...
   GROQ_MODEL=llama-3.3-70b-versatile

2. Run:
   python examples/manual_tool_calling_test.py
"""

from datetime import date
from src.config.settings import settings
from src.llm import LLMClient, LLMError
from src.memory import TaskMemory
from src.tools import create_default_registry


def main() -> None:
    print("=" * 60)
    print("Study Planner Agent — Tool Calling Manual Smoke Test")
    print("=" * 60)

    print("\nConfiguration Status:")
    for k, v in settings.status().items():
        print(f"  {k}: {v}")

    # Set up memory and default tool registry
    memory = TaskMemory()
    registry = create_default_registry(memory)

    print(f"\nRegistered Tools ({len(registry.list_tools())}):")
    for t in registry.list_tools():
        print(f"  • {t.name}: {t.description}")

    try:
        client = LLMClient()
    except Exception as exc:
        print(f"\n❌ Client Init Error: {exc}")
        return

    print(f"\nLLMClient ready (mode={client.mode!r})")

    # Sample user request that triggers tool calling
    user_prompt = "Add 'Arrays & Hashing' as a 2.5-hour DSA study task due on 2026-08-28 with HIGH priority."
    print(f"\nUser Prompt:\n  \"{user_prompt}\"\n")

    try:
        response = client.generate_with_tools(
            system_prompt="You are a helpful study planner assistant with access to tools.",
            user_prompt=user_prompt,
            registry=registry,
        )
        print("Final LLM Response:")
        print(f"  {response}\n")

        print("Current TaskMemory State:")
        tasks = memory.get_all()
        if not tasks:
            print("  (No tasks stored)")
        for t in tasks:
            print(f"  • ID: {t.id} | Name: {t.name} | Due: {t.due} | Hours: {t.estimated_hours} | Priority: {t.priority.value}")

    except LLMError as exc:
        print(f"❌ LLM Error: {exc}")


if __name__ == "__main__":
    main()
