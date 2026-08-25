"""
src/memory/models.py
=====================
Data models for Conversation History and Persistent Agent Memory.

What this module does
---------------------
Defines two clean, typed data structures:

    ConversationMessage  — a single message in the short-term conversation history
    MemoryEntry          — a key/value pair stored in long-term persistent memory

These are plain dataclasses with no external dependencies.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone


# ---------------------------------------------------------------------------
# Conversation Message
# ---------------------------------------------------------------------------

@dataclass
class ConversationMessage:
    """
    A single message in the short-term conversation history.

    Fields
    ------
    role      : Who sent the message — 'user', 'assistant', 'tool', 'system'
    content   : The text content of the message
    timestamp : ISO-8601 timestamp string recorded at creation
    """
    role: str
    content: str
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> dict:
        return {
            "role": self.role,
            "content": self.content,
            "timestamp": self.timestamp,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "ConversationMessage":
        return cls(
            role=data["role"],
            content=data["content"],
            timestamp=data.get("timestamp", datetime.now(timezone.utc).isoformat()),
        )


# ---------------------------------------------------------------------------
# Persistent Memory Entry
# ---------------------------------------------------------------------------

@dataclass
class MemoryEntry:
    """
    A key/value pair stored in the persistent long-term memory store.

    Fields
    ------
    key        : Category or label, e.g. 'preferred_subject', 'daily_study_duration'
    value      : Human-readable value string, e.g. 'DSA', '2 hours'
    created_at : ISO-8601 timestamp of when this entry was first created
    updated_at : ISO-8601 timestamp of the most recent update
    """
    key: str
    value: str
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    updated_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> dict:
        return {
            "key": self.key,
            "value": self.value,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "MemoryEntry":
        return cls(
            key=data["key"],
            value=data["value"],
            created_at=data.get("created_at", datetime.now(timezone.utc).isoformat()),
            updated_at=data.get("updated_at", datetime.now(timezone.utc).isoformat()),
        )
