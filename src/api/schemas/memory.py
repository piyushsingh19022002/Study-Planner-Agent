"""
src/api/schemas/memory.py
=========================
Schemas for sanitized persistent memory view.
"""

from __future__ import annotations

from typing import Optional
from pydantic import BaseModel, Field


class MemoryItem(BaseModel):
    key: str = Field(..., description="Preference or constraint identifier")
    value: str = Field(..., description="Stored preference value")
    created_at: Optional[str] = Field(None, description="Timestamp when memory was recorded")


class MemoryListResponse(BaseModel):
    success: bool = Field(True, description="True if memory listing succeeded")
    memories: list[MemoryItem] = Field(default_factory=list, description="Sanitized list of persistent preferences")
    total: int = Field(0, description="Total count of stored memories")
