"""
src/api/routes/schedule.py
==========================
Read-only schedule query routes using the Scheduler as the source of truth.
"""

from typing import Optional
from fastapi import APIRouter, Depends, Query
from src.api.dependencies import get_agent_service
from src.api.schemas.schedule import ScheduleResponse
from src.services.agent_service import AgentService

router = APIRouter(prefix="/schedule", tags=["Schedule"])


@router.get(
    "",
    response_model=ScheduleResponse,
    summary="Get current study schedule",
    description="Retrieve the current day-by-day study schedule calculated from tasks in planner memory.",
)
def get_schedule(
    date: Optional[str] = Query(None, description="Target start date in YYYY-MM-DD format (defaults to today)"),
    service: AgentService = Depends(get_agent_service),
) -> ScheduleResponse:
    res = service.get_schedule(target_date=date)
    return ScheduleResponse(
        success=True,
        date=res.get("date"),
        feasible=res.get("feasible", True),
        sessions=res.get("sessions", []),
        warnings=res.get("warnings", []),
    )
