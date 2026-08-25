"""
src/memory/conversation.py
===========================
Short-term conversation history for the current session.

What this module does
---------------------
ConversationHistory maintains an ordered list of ConversationMessage objects
for the active interaction session. It is in-memory only and does NOT persist
to disk — messages are lost when the application exits.

Use this for:
  - Giving the LLM recent context from the current conversation
  - Tracking what the user and agent have said so far this session

Do NOT use this for:
  - Storing user preferences across sessions  →  use AgentMemoryStore instead
  - Storing task data                         →  use TaskMemory instead
"""

from __future__ import annotations

from src.memory.models import ConversationMessage

# Maximum messages kept before the oldest are dropped to prevent unbounded growth.
DEFAULT_MAX_MESSAGES: int = 50


class ConversationHistory:
    """
    Short-term session conversation history (in-memory, NOT persisted to disk).

    Roles accepted:  'user', 'assistant', 'tool', 'system'
    """

    _VALID_ROLES = {"user", "assistant", "tool", "system"}

    def __init__(self, max_messages: int = DEFAULT_MAX_MESSAGES) -> None:
        self._messages: list[ConversationMessage] = []
        self._max_messages = max(1, max_messages)

    # ------------------------------------------------------------------
    # Write operations
    # ------------------------------------------------------------------

    def add_message(self, role: str, content: str) -> ConversationMessage:
        """
        Append a new message to the conversation history.

        Parameters
        ----------
        role    : One of 'user', 'assistant', 'tool', 'system'
        content : Text content of the message

        Returns
        -------
        ConversationMessage  The created message object.

        Raises
        ------
        ValueError  If role is not in the supported set.
        """
        if role not in self._VALID_ROLES:
            raise ValueError(
                f"Invalid role {role!r}. Must be one of: {sorted(self._VALID_ROLES)}"
            )
        if not isinstance(content, str):
            raise TypeError(f"Message content must be a str, got {type(content).__name__}.")

        msg = ConversationMessage(role=role, content=content)
        self._messages.append(msg)

        # Trim oldest messages if over limit
        if len(self._messages) > self._max_messages:
            self._messages = self._messages[-self._max_messages:]

        return msg

    def clear(self) -> None:
        """Remove all messages from the current conversation history."""
        self._messages.clear()

    # ------------------------------------------------------------------
    # Read operations
    # ------------------------------------------------------------------

    def get_messages(self) -> list[ConversationMessage]:
        """Return a shallow copy of all stored messages (oldest first)."""
        return list(self._messages)

    def count(self) -> int:
        """Return the number of messages currently in history."""
        return len(self._messages)

    def get_context_string(self) -> str:
        """
        Build a plain-text conversation history block suitable for inclusion
        in an LLM prompt.

        Example output:
            [user]: I usually study DSA for 2 hours.
            [assistant]: Got it! I'll remember that.
        """
        if not self._messages:
            return ""
        lines = [f"[{m.role}]: {m.content}" for m in self._messages]
        return "\n".join(lines)

    def __len__(self) -> int:
        return self.count()

    def __repr__(self) -> str:
        return f"ConversationHistory(count={self.count()}, max={self._max_messages})"
