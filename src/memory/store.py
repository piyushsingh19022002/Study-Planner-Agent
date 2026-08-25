"""
src/memory/store.py
====================
Persistent key/value memory store backed by a local JSON file.

What this module does
---------------------
AgentMemoryStore saves MemoryEntry objects to data/memory.json (or the path
configured in settings.memory_file_path) so that user preferences and useful
context survive across sessions and process restarts.

Separation of concerns
-----------------------
    ConversationHistory  — short-term (session only, in-memory)
    AgentMemoryStore     — long-term (persisted to disk via JSON)

Design principles
-----------------
- Missing file: silently initialised to an empty store on first access.
- Corrupted file: load errors are caught and result in a clean empty store
  (the bad file is NOT automatically overwritten until the next save).
- LLM never writes files directly — the application calls save_memory() etc.
- Duplicate keys are handled by updating the existing value and updated_at.
- Maximum entries guard against unbounded storage growth.
"""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path

from src.memory.models import MemoryEntry

# ------------------------------------------------------------------
# Defaults
# ------------------------------------------------------------------
_DEFAULT_DATA_DIR = Path("data")
_DEFAULT_MEMORY_FILE = _DEFAULT_DATA_DIR / "memory.json"
_DEFAULT_MAX_ENTRIES: int = 100


class AgentMemoryStore:
    """
    Persistent key/value memory store backed by a local JSON file.

    Entries are stored as MemoryEntry objects keyed by `entry.key`.
    Keys are case-insensitively normalised to lowercase for consistent lookup.
    """

    def __init__(
        self,
        file_path: str | Path | None = None,
        max_entries: int = _DEFAULT_MAX_ENTRIES,
    ) -> None:
        if file_path is not None:
            self._file_path = Path(file_path)
        else:
            try:
                from src.config.settings import settings
                self._file_path = Path(settings.memory_file_path)
            except Exception:
                self._file_path = _DEFAULT_MEMORY_FILE

        self._max_entries = max(1, max_entries)
        self._entries: dict[str, MemoryEntry] = {}
        self._load()

    @property
    def file_path(self) -> Path:
        """Return the resolved path to the persistence file."""
        return self._file_path

    # ------------------------------------------------------------------
    # Write operations
    # ------------------------------------------------------------------

    def save_memory(self, key: str, value: str) -> MemoryEntry:
        """
        Save or update a persistent memory entry.

        Parameters
        ----------
        key   : Unique category label, e.g. 'preferred_subject'
        value : Value string, e.g. 'DSA'

        Raises
        ------
        ValueError  If key or value is empty / not a string.
        """
        _validate_key(key)
        _validate_value(value)

        norm_key = key.strip().lower()
        now = datetime.now(timezone.utc).isoformat()

        if norm_key in self._entries:
            # Update existing entry
            existing = self._entries[norm_key]
            existing.value = value.strip()
            existing.updated_at = now
            entry = existing
        else:
            # Guard max entries — drop the entry that was inserted earliest
            if len(self._entries) >= self._max_entries:
                oldest_key = next(iter(self._entries))
                del self._entries[oldest_key]
            entry = MemoryEntry(key=norm_key, value=value.strip(), created_at=now, updated_at=now)
            self._entries[norm_key] = entry

        self._save()
        return entry

    def delete_memory(self, key: str) -> bool:
        """
        Remove a memory entry by key.

        Returns True if the entry existed and was removed, False otherwise.
        """
        norm_key = key.strip().lower() if isinstance(key, str) else ""
        if norm_key in self._entries:
            del self._entries[norm_key]
            self._save()
            return True
        return False

    def clear(self) -> None:
        """Remove ALL persistent memory entries and persist the empty state."""
        self._entries.clear()
        self._save()

    # ------------------------------------------------------------------
    # Read operations
    # ------------------------------------------------------------------

    def get_memory(self, key: str) -> MemoryEntry | None:
        """Retrieve a single memory entry by key (case-insensitive). Returns None if absent."""
        if not isinstance(key, str):
            return None
        return self._entries.get(key.strip().lower())

    def get_all(self) -> list[MemoryEntry]:
        """Return all stored entries (insertion order)."""
        return list(self._entries.values())

    def count(self) -> int:
        """Return the total number of stored entries."""
        return len(self._entries)

    def has_key(self, key: str) -> bool:
        """Return True if a memory entry exists for `key` (case-insensitive)."""
        return key.strip().lower() in self._entries if isinstance(key, str) else False

    def search(self, keyword: str) -> list[MemoryEntry]:
        """
        Simple keyword-based retrieval.

        Returns entries whose key or value contains `keyword` (case-insensitive).
        """
        kw = keyword.strip().lower()
        return [
            e for e in self._entries.values()
            if kw in e.key or kw in e.value.lower()
        ]

    def get_context_string(self) -> str:
        """
        Build a plain-text block summarising all stored memories for inclusion
        in an LLM prompt.

        Example output:
            [preferred_subject] = DSA
            [daily_study_duration] = 2 hours
        """
        if not self._entries:
            return "(No persistent memories stored.)"
        lines = [f"[{e.key}] = {e.value}" for e in self._entries.values()]
        return "\n".join(lines)

    # ------------------------------------------------------------------
    # Persistence helpers (private)
    # ------------------------------------------------------------------

    def _load(self) -> None:
        """
        Load entries from the JSON file.

        If the file is missing: silently start with an empty store.
        If the file is corrupted: start with an empty store
        (the bad file is NOT automatically overwritten until the next save).
        """
        if not self._file_path.exists():
            return

        try:
            raw = self._file_path.read_text(encoding="utf-8")
            if not raw.strip():
                return
            data = json.loads(raw)
            if not isinstance(data, list):
                return
            self._entries = {}
            for item in data:
                if isinstance(item, dict) and "key" in item and "value" in item:
                    entry = MemoryEntry.from_dict(item)
                    self._entries[entry.key] = entry
        except (json.JSONDecodeError, ValueError, KeyError, OSError):
            self._entries = {}

    def _save(self) -> None:
        """Persist current entries to the JSON file."""
        self._file_path.parent.mkdir(parents=True, exist_ok=True)
        payload = [e.to_dict() for e in self._entries.values()]
        tmp_path = self._file_path.with_suffix(".tmp")
        try:
            tmp_path.write_text(
                json.dumps(payload, indent=2, ensure_ascii=False),
                encoding="utf-8",
            )
            tmp_path.replace(self._file_path)
        except OSError:
            try:
                self._file_path.write_text(
                    json.dumps(payload, indent=2, ensure_ascii=False),
                    encoding="utf-8",
                )
            except OSError:
                pass
            finally:
                if tmp_path.exists():
                    tmp_path.unlink(missing_ok=True)

    def __repr__(self) -> str:
        return f"AgentMemoryStore(file={self._file_path}, entries={self.count()})"


# ------------------------------------------------------------------
# Validation helpers
# ------------------------------------------------------------------

def _validate_key(key: str) -> None:
    if not isinstance(key, str) or not key.strip():
        raise ValueError("Memory key must be a non-empty string.")
    if len(key.strip()) > 128:
        raise ValueError("Memory key must be ≤ 128 characters.")


def _validate_value(value: str) -> None:
    if not isinstance(value, str) or not value.strip():
        raise ValueError("Memory value must be a non-empty string.")
    if len(value.strip()) > 1024:
        raise ValueError("Memory value must be ≤ 1024 characters.")
