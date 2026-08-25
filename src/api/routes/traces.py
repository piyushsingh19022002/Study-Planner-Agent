"""
src/api/routes/traces.py
========================
Controlled execution trace inspection routes.
"""

from fastapi import APIRouter, Depends, HTTPException, status
from src.api.dependencies import get_agent_service
from src.api.schemas.trace import TraceEventDetail, TraceResponse
from src.services.agent_service import AgentService

router = APIRouter(prefix="/traces", tags=["Traces"])


@router.get(
    "/{trace_id}",
    response_model=TraceResponse,
    summary="Get execution trace metadata",
    description="Retrieve structured execution events and metadata for a specific agent execution turn. Excludes hidden chain-of-thought.",
)
def get_execution_trace(
    trace_id: str,
    service: AgentService = Depends(get_agent_service),
) -> TraceResponse:
    trace_dict = service.get_trace(trace_id=trace_id)
    if not trace_dict:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Execution trace '{trace_id}' not found.",
        )

    raw_events = trace_dict.get("events", [])
    event_details = []
    for ev in raw_events:
        event_details.append(
            TraceEventDetail(
                event=ev.get("event", "unknown"),
                step=ev.get("step", 0),
                timestamp=ev.get("timestamp", ""),
                tool=ev.get("tool"),
                arguments=ev.get("arguments"),
                result=ev.get("result"),
                error=ev.get("error"),
                response=ev.get("response"),
                status=ev.get("status"),
                reason=ev.get("reason"),
                details=ev.get("details"),
            )
        )

    return TraceResponse(
        success=True,
        trace_id=trace_dict.get("trace_id") or trace_dict.get("execution_id", trace_id),
        execution_id=trace_dict.get("execution_id", trace_id),
        conversation_id=trace_dict.get("conversation_id"),
        user_input=trace_dict.get("user_input", ""),
        status=trace_dict.get("status", "unknown"),
        total_steps=trace_dict.get("total_steps", 0),
        start_time=trace_dict.get("start_time", ""),
        end_time=trace_dict.get("end_time"),
        events=event_details,
    )
