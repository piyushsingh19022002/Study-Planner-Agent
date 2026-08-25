"""
src/memory/conversation.py
===========================
Conversation context and multi-turn history tracking (Commit 16).

What this module does
---------------------
- ConversationHistory maintains an ordered, chronological list of ConversationMessage objects
  belonging to a specific conversation_id.
- Supports both in-memory session tracking and optional persistent storage (JSON file).
- Enforces configurable context limits (FIFO truncation of oldest messages when exceeding max_messages).
- Formats multi-turn conversation history for seamless injection into LLM context.
"""

from __future__ import annotations

import json
import os
import uuid
from pathlib import Path
from typing import Any

from src.memory.models import ConversationMessage

# Default maximum messages kept before the oldest are dropped
DEFAULT_MAX_MESSAGES: int = 50


class ConversationHistory:
    """
    Manages multi-turn conversation history with a stable conversation_id,
    chronological ordering, context windowing, and optional file persistence.

    Roles accepted: 'user', 'assistant', 'tool', 'system'
    """

    _VALID_ROLES = {"user", "assistant", "tool", "system"}

    def __init__(
        self,
        conversation_id: str | None = None,
        file_path: str | Path | None = None,
        max_messages: int = DEFAULT_MAX_MESSAGES,
    ) -> None:
        """
        Initialise conversation history.

        Parameters
        ----------
        conversation_id : Unique identifier for this conversation (generated if None)
        file_path       : Optional path to JSON file for persistent storage across runs
        max_messages    : Maximum number of recent messages to preserve (FIFO window)
        """
        self.conversation_id: str = conversation_id.strip() if (conversation_id and isinstance(conversation_id, str)) else str(uuid.uuid4())
        self._max_messages: int = max(1, max_messages)
        self._file_path: Path | None = Path(file_path) if file_path is not None else None
        self._messages: list[ConversationMessage] = []

        if self._file_path is not None:
            self._load()

    # ------------------------------------------------------------------
    # Persistence helpers
    # ------------------------------------------------------------------

    def _save(self) -> None:
        """Persist messages and metadata to disk if file_path is configured."""
        if self._file_path is None:
            return

        try:
            self._file_path.parent.mkdir(parents=True, exist_ok=True)
            data = {
                "conversation_id": self.conversation_id,
                "messages": [m.to_dict() for m in self._messages],
            }
            tmp_path = self._file_path.with_suffix(".tmp")
            with open(tmp_path, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
            os.replace(tmp_path, self._file_path)
        except Exception:
            # Persistence errors should not crash in-memory conversation operations
            pass

    def _load(self) -> None:
        """Load messages from disk if file_path exists."""
        if self._file_path is None or not self._file_path.exists():
            return

        try:
            with open(self._file_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict):
                loaded_id = data.get("conversation_id")
                if loaded_id and isinstance(loaded_id, str):
                    self.conversation_id = loaded_id
                raw_msgs = data.get("messages", [])
            elif isinstance(data, list):
                raw_msgs = data
            else:
                raw_msgs = []

            self._messages = [
                ConversationMessage.from_dict(m) for m in raw_msgs
                if isinstance(m, dict) and "role" in m and "content" in m
            ]

            if len(self._messages) > self._max_messages:
                self._messages = self._messages[-self._max_messages:]
        except Exception:
            self._messages = []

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
        ConversationMessage : The created message object.
        """
        if role not in self._VALID_ROLES:
            raise ValueError(
                f"Invalid role {role!r}. Must be one of: {sorted(self._VALID_ROLES)}"
            )
        if not isinstance(content, str):
            raise TypeError(f"Message content must be a str, got {type(content).__name__}.")

        msg = ConversationMessage(role=role, content=content)
        self._messages.append(msg)

        # FIFO window: trim oldest messages if over capacity limit
        if len(self._messages) > self._max_messages:
            self._messages = self._messages[-self._max_messages:]

        self._save()
        return msg

    def clear(self) -> None:
        """Remove all messages from the conversation history."""
        self._messages.clear()
        self._save()

    # ------------------------------------------------------------------
    # Read operations
    # ------------------------------------------------------------------

    def get_messages(self, limit: int | None = None) -> list[ConversationMessage]:
        """
        Return stored messages in chronological order (oldest first).

        Parameters
        ----------
        limit : Optional maximum number of most recent messages to return.
        """
        if limit is not None and limit > 0:
            return list(self._messages[-limit:])
        return list(self._messages)

    def count(self) -> int:
        """Return the total number of messages currently in history."""
        return len(self._messages)

    def get_context_string(self, limit: int | None = None, exclude_last: bool = False) -> str:
        """
        Build a plain-text multi-turn conversation history block for LLM prompts.

        Parameters
        ----------
        limit        : Optional maximum recent messages to include.
        exclude_last : If True, omits the last message (useful when current turn is in user prompt).

        Example output:
            [user]: I have 2 hours available tomorrow.
            [assistant]: Understood!
        """
        msgs = self.get_messages(limit=limit)
        if exclude_last and msgs:
            msgs = msgs[:-1]

        if not msgs:
            return ""
        lines = [f"[{m.role}]: {m.content}" for m in msgs]
        return "\n".join(lines)

    def to_dict(self) -> dict[str, Any]:
        """Serialize conversation history to a dictionary."""
        return {
            "conversation_id": self.conversation_id,
            "count": len(self._messages),
            "max_messages": self._max_messages,
            "messages": [m.to_dict() for m in self._messages],
        }

    def __len__(self) -> int:
        return self.count()

    def __repr__(self) -> str:
        return f"ConversationHistory(id='{self.conversation_id}', count={self.count()}, max={self._max_messages})"
