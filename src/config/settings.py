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

    key  = settings.model_api_key   # the raw API key string (or None)
    name = settings.model_name       # e.g. "gpt-4o"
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

    # ── LLM Provider ─────────────────────────────────────────────────────────

    @property
    def model_api_key(self) -> str | None:
        """
        The API key for the chosen LLM provider.

        Returns None when not set — callers must check before using.
        The key itself is never logged or printed anywhere in this module.
        """
        return os.environ.get("MODEL_API_KEY") or None

    @property
    def model_name(self) -> str | None:
        """
        The name/version of the LLM model to use.
        e.g. "gpt-4o", "gemini-1.5-pro", "claude-3-5-sonnet-20241022"

        Returns None when not set. The agent will refuse to start without this.
        """
        return os.environ.get("MODEL_NAME") or None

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

    # ── Verification helper ───────────────────────────────────────────────────

    def status(self) -> dict[str, str]:
        """
        Returns a safe summary of the current configuration state.

        IMPORTANT: actual secret values are NEVER included.
        Callers can print this dict to verify the config loaded correctly
        without risking accidental exposure of API keys.

        Example output:
            {
                "MODEL_API_KEY":          "configured",
                "MODEL_NAME":             "gpt-4o",
                "MAX_AGENT_STEPS":        "10",
                "DEFAULT_DAILY_HOURS":    "4.0",
                "URGENCY_THRESHOLD_HOURS":"48.0",
            }
        """
        return {
            "MODEL_API_KEY":           "configured" if self.model_api_key else "NOT SET",
            "MODEL_NAME":              self.model_name or "NOT SET",
            "MAX_AGENT_STEPS":         str(self.max_agent_steps),
            "DEFAULT_DAILY_HOURS":     str(self.default_daily_hours),
            "URGENCY_THRESHOLD_HOURS": str(self.urgency_threshold_hours),
        }


# ---------------------------------------------------------------------------
# Module-level singleton
# ---------------------------------------------------------------------------
# Import this object everywhere instead of instantiating Settings() yourself.
#
#   from src.config.settings import settings
#
settings = Settings()
