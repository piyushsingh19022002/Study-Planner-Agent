"""
src/api/routes/health.py
========================
Health check route for service liveness/readiness probes.
"""

from fastapi import APIRouter
from src.api.schemas.common import HealthResponse

router = APIRouter(tags=["Health"])


@router.get(
    "/health",
    response_model=HealthResponse,
    summary="Health check probe",
    description="Fast deterministic health check returning service status without calling the LLM.",
)
def get_health() -> HealthResponse:
    """Return static service status."""
    return HealthResponse(status="ok", service="study-planner-agent")
