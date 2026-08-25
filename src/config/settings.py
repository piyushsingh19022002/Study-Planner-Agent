"""
src/config/settings.py
======================
Centralized configuration for the Study Planner Agent.

How it works
------------
1. python-dotenv loads key=value pairs from a local .env file into os.environ.
2. os.environ.get() reads each variable with a sensible default where appropriate.
3. Nothing here makes any API call or initialises any LLM client.

Usage (in any future module)
-----------------------------
    from src.config.settings import settings

    # Provider selection
    provider = settings.llm_provider        # "auto", "groq", or "ollama"

    # Groq
    key   = settings.groq_api_key           # raw key string (or None)
    model = settings.groq_model             # e.g. "llama-3.3-70b-versatile"

    # Ollama
    url   = settings.ollama_base_url        # e.g. "http://localhost:11434"
    model = settings.ollama_model           # e.g. "llama3.2"
"""

import os

from dotenv import load_dotenv

# ---------------------------------------------------------------------------
# Load .env into the environment
# ---------------------------------------------------------------------------
# load_dotenv() looks for a file called ".env" in the current working directory
# (or any parent directory). If found, its key=value pairs are added to
# os.environ. If not found, it does nothing — no error is raised.
# This means the app works fine in production where .env may not exist and
# environment variables are set by the hosting platform instead.
load_dotenv()


# ---------------------------------------------------------------------------
# Settings class
# ---------------------------------------------------------------------------

class Settings:
    """
    Reads and holds all configuration values for the application.

    Each attribute maps directly to one environment variable.
    Values are read once at import time so the whole app shares one source.
    """

    # ── Provider selection ────────────────────────────────────────────────────

    @property
    def llm_provider(self) -> str:
        """
        Which LLM provider the application should use.

        Supported values:
            "auto"   — try Groq first, fall back to Ollama (default)
            "groq"   — use Groq only; never fall back
            "ollama" — use Ollama only; never fall back

        Defaults to "auto" if not set in the environment.
        """
        raw = os.environ.get("LLM_PROVIDER", "auto").strip().lower()
        return raw if raw else "auto"

    # ── Groq ──────────────────────────────────────────────────────────────────

    @property
    def groq_api_key(self) -> str | None:
        """
        API key for the Groq cloud API.

        Returns None when not set.
        The key is never logged or included in error messages.
        """
        return os.environ.get("GROQ_API_KEY") or None

    @property
    def groq_model(self) -> str | None:
        """
        Groq model to use, e.g. "llama-3.3-70b-versatile".

        Returns None when not set.
        """
        return os.environ.get("GROQ_MODEL") or None

    # ── Ollama ────────────────────────────────────────────────────────────────

    @property
    def ollama_base_url(self) -> str:
        """
        Base URL of the local Ollama server.
        Defaults to the standard local address if not set.
        """
        return os.environ.get("OLLAMA_BASE_URL", "http://localhost:11434").strip()

    @property
    def ollama_model(self) -> str | None:
        """
        Ollama model tag to use, e.g. "llama3.2" or "phi3".

        Returns None when not set.
        """
        return os.environ.get("OLLAMA_MODEL") or None

    # ── Agent Behaviour ───────────────────────────────────────────────────────

    @property
    def max_agent_steps(self) -> int:
        """
        Maximum number of reasoning steps the agent may take in one turn.

        Prevents infinite loops. Defaults to 10 if not specified in .env.
        """
        raw = os.environ.get("MAX_AGENT_STEPS", "10")
        try:
            value = int(raw)
            return value if value > 0 else 10   # guard against 0 or negatives
        except ValueError:
            return 10                            # fallback if not a valid int

    # ── Study Planner Defaults ────────────────────────────────────────────────

    @property
    def default_daily_hours(self) -> float:
        """
        Default study capacity in hours per day.

        Used when the student has not told the agent how much time they have.
        Defaults to 4 hours if not specified in .env.
        """
        raw = os.environ.get("DEFAULT_DAILY_HOURS", "4")
        try:
            value = float(raw)
            return value if value > 0 else 4.0
        except ValueError:
            return 4.0

    @property
    def urgency_threshold_hours(self) -> float:
        """
        If a task deadline is within this many hours, it is treated as "urgent"
        and triggers automatic re-planning.

        Defaults to 48 hours (2 days) if not specified in .env.
        """
        raw = os.environ.get("URGENCY_THRESHOLD_HOURS", "48")
        try:
            value = float(raw)
            return value if value > 0 else 48.0
        except ValueError:
            return 48.0

    # ── Persistent Memory ─────────────────────────────────────────────────────

    @property
    def memory_file_path(self) -> str:
        """
        Path to the JSON file used by AgentMemoryStore for persistent storage.
        Defaults to data/memory.json.
        """
        return os.environ.get("MEMORY_FILE_PATH", "data/memory.json").strip()

    @property
    def memory_max_entries(self) -> int:
        """
        Maximum number of entries AgentMemoryStore can hold before oldest is evicted.
        Defaults to 100.
        """
        raw = os.environ.get("MEMORY_MAX_ENTRIES", "100")
        try:
            value = int(raw)
            return value if value > 0 else 100
        except ValueError:
            return 100

    @property
    def conversation_max_messages(self) -> int:
        """
        Maximum messages kept in ConversationHistory per session.
        Defaults to 50.
        """
        raw = os.environ.get("CONVERSATION_MAX_MESSAGES", "50")
        try:
            value = int(raw)
            return value if value > 0 else 50
        except ValueError:
            return 50

    @property
    def memory_max_relevant(self) -> int:
        """
        Maximum number of relevant memory entries to inject into the Agent context per run.
        Defaults to 5.
        """
        raw = os.environ.get("MEMORY_MAX_RELEVANT", "5")
        try:
            value = int(raw)
            return value if value > 0 else 5
        except ValueError:
            return 5

    @property
    def max_reschedule_depth(self) -> int:
        """
        Maximum cascading depth for adaptive schedule rescheduling.
        Defaults to 5.
        """
        raw = os.environ.get("MAX_RESCHEDULE_DEPTH", "5")
        try:
            value = int(raw)
            return value if value > 0 else 5
        except ValueError:
            return 5

    # ── REST API Configuration (Commit 19) ───────────────────────────────────

    @property
    def api_host(self) -> str:
        """
        Host IP / hostname for the FastAPI server to bind to.
        Defaults to "0.0.0.0".
        """
        return os.environ.get("API_HOST", "0.0.0.0").strip()

    @property
    def api_port(self) -> int:
        """
        Port number for the FastAPI server.
        Defaults to 8000.
        """
        raw = os.environ.get("API_PORT", "8000").strip()
        try:
            val = int(raw)
            return val if 1 <= val <= 65535 else 8000
        except ValueError:
            return 8000

    @property
    def cors_origins(self) -> list[str]:
        """
        List of allowed origins for CORS.
        Configured via comma-separated CORS_ORIGINS environment variable.
        Defaults to local development origins.
        """
        raw = os.environ.get("CORS_ORIGINS", "").strip()
        if raw:
            return [origin.strip() for origin in raw.split(",") if origin.strip()]
        return [
            "http://localhost:3000",
            "http://localhost:5173",
            "http://127.0.0.1:3000",
            "http://127.0.0.1:5173",
        ]

    @property
    def approvals_file_path(self) -> str:
        """
        File path for persistent approval storage.
        Defaults to data/approvals.json.
        """
        return os.environ.get("APPROVALS_FILE_PATH", "data/approvals.json").strip()

    # ── Verification helper ───────────────────────────────────────────────────

    def status(self) -> dict[str, str]:
        """
        Returns a safe summary of the current configuration state.

        IMPORTANT: actual secret values (API keys) are NEVER included.
        Callers can print this dict to verify configuration without
        risking accidental exposure of secrets.
        """
        return {
            "LLM_PROVIDER":              self.llm_provider,
            "GROQ_API_KEY":              "configured" if self.groq_api_key else "NOT SET",
            "GROQ_MODEL":                self.groq_model or "NOT SET",
            "OLLAMA_BASE_URL":           self.ollama_base_url,
            "OLLAMA_MODEL":              self.ollama_model or "NOT SET",
            "MAX_AGENT_STEPS":           str(self.max_agent_steps),
            "DEFAULT_DAILY_HOURS":       str(self.default_daily_hours),
            "URGENCY_THRESHOLD_HOURS":   str(self.urgency_threshold_hours),
            "MEMORY_FILE_PATH":          self.memory_file_path,
            "MEMORY_MAX_ENTRIES":        str(self.memory_max_entries),
            "MEMORY_MAX_RELEVANT":       str(self.memory_max_relevant),
            "CONVERSATION_MAX_MESSAGES": str(self.conversation_max_messages),
            "API_HOST":                  self.api_host,
            "API_PORT":                  str(self.api_port),
            "CORS_ORIGINS":              ", ".join(self.cors_origins),
        }


# ---------------------------------------------------------------------------
# Module-level singleton
# ---------------------------------------------------------------------------
# Import this object everywhere instead of instantiating Settings() yourself.
#
#   from src.config.settings import settings
#
settings = Settings()
