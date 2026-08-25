"""
src/api/routes/agent.py
=======================
Agent chat routes supporting multi-turn conversation continuity and approval pauses.
"""

from fastapi import APIRouter, Depends
from src.api.dependencies import get_agent_service
from src.api.schemas.agent import AgentChatRequest, AgentChatResponse
from src.services.agent_service import AgentService

router = APIRouter(prefix="/agent", tags=["Agent"])


@router.post(
    "/chat",
    response_model=AgentChatResponse,
    summary="Chat with Study Planner Agent",
    description=(
        "Send a message to the autonomous Study Planner Agent. "
        "Supports multi-turn sessions via conversation_id, structured tool execution, "
        "and Human Approval pauses when impactful changes are requested."
    ),
)
def chat_with_agent(
    req: AgentChatRequest,
    service: AgentService = Depends(get_agent_service),
) -> AgentChatResponse:
    res = service.chat(message=req.message, conversation_id=req.conversation_id)
    return AgentChatResponse(
        success=res["success"],
        response=res["response"],
        status=res["status"],
        conversation_id=res["conversation_id"],
        trace_id=res.get("trace_id"),
        pending_approval=res.get("pending_approval"),
    )
