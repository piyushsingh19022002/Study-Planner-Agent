"""
examples/manual_llm_test.py
============================
Manual smoke test — makes ONE real call to the configured LLM provider.

HOW TO USE
----------
1. Create a .env file in the project root.  Choose your provider:

   ── Groq (cloud) ────────────────────────────────────
   LLM_PROVIDER=groq
   GROQ_API_KEY=gsk_...
   GROQ_MODEL=llama-3.3-70b-versatile

   ── Ollama (local) ──────────────────────────────────
   LLM_PROVIDER=ollama
   OLLAMA_BASE_URL=http://localhost:11434
   OLLAMA_MODEL=llama3.2
   # Start the server first: ollama serve

   ── Auto (try Groq, fall back to Ollama) ────────────
   LLM_PROVIDER=auto
   GROQ_API_KEY=gsk_...
   GROQ_MODEL=llama-3.3-70b-versatile
   OLLAMA_MODEL=llama3.2

2. Run from the project root:
       python examples/manual_llm_test.py

IMPORTANT
---------
- Never commit the .env file — it is excluded by .gitignore.
- Do NOT paste your API key directly into this script.
"""

from src.config.settings import settings
from src.llm import (
    LLMAllProvidersFailedError,
    LLMClient,
    LLMConfigurationError,
    LLMProviderError,
)


def main() -> None:
    print("=" * 60)
    print("Study Planner Agent — LLM Manual Test")
    print("=" * 60)

    # Show config status (safe — no key values printed)
    print("\nConfiguration status:")
    for key, value in settings.status().items():
        print(f"  {key}: {value}")

    print(f"\nProvider mode: {settings.llm_provider!r}")
    print()

    # Build client
    try:
        client = LLMClient()
    except LLMConfigurationError as exc:
        print(f"❌ Configuration error:\n  {exc}")
        return

    print(f"✅ LLMClient ready (mode={client.mode!r})")
    print("Sending test message...\n")

    # One simple request — same call regardless of provider
    try:
        reply = client.generate(
            system_prompt=(
                "You are a concise and practical study planner assistant. "
                "Keep answers under 3 sentences."
            ),
            user_prompt=(
                "What is the single most important study technique "
                "a student should use the week before an exam?"
            ),
        )
        active = client.active_provider
        if active:
            print(f"Provider used: {active.name!r}")
        print("\nLLM reply:")
        print(f"  {reply}")

    except LLMAllProvidersFailedError as exc:
        print(f"❌ All providers failed:\n  {exc}")
    except LLMProviderError as exc:
        print(f"❌ Provider error:\n  {exc}")


if __name__ == "__main__":
    main()
