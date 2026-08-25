"""
src/api/routes/memory.py
========================
Sanitized read-only persistent memory routes.
"""

from fastapi import APIRouter, Depends
from src.api.dependencies import get_agent_service
from src.api.schemas.memory import MemoryItem, MemoryListResponse
from src.services.agent_service import AgentService

router = APIRouter(prefix="/memory", tags=["Memory"])


@router.get(
    "",
    response_model=MemoryListResponse,
    summary="List stored study preferences",
    description="Retrieve sanitized user study preferences and constraints stored in persistent memory. Does not expose system prompts or keys.",
)
def list_memories(service: AgentService = Depends(get_agent_service)) -> MemoryListResponse:
    entries = service.list_memories()
    return MemoryListResponse(
        success=True,
        memories=[MemoryItem(**e) for e in entries],
        total=len(entries),
    )
