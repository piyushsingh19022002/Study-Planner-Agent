"""
src/api/routes/tasks.py
=======================
Routes for reading and creating study tasks in TaskMemory.
"""

from fastapi import APIRouter, Depends, HTTPException, status
from src.api.dependencies import get_agent_service
from src.api.schemas.task import TaskCreateRequest, TaskDetail, TasksListResponse
from src.services.agent_service import AgentService

router = APIRouter(prefix="/tasks", tags=["Tasks"])


@router.get(
    "",
    response_model=TasksListResponse,
    summary="List all study tasks",
    description="Retrieve all study tasks currently stored in planner memory.",
)
def list_tasks(service: AgentService = Depends(get_agent_service)) -> TasksListResponse:
    tasks = service.list_tasks()
    return TasksListResponse(
        success=True,
        tasks=[TaskDetail(**t) for t in tasks],
        total=len(tasks),
    )


@router.post(
    "",
    response_model=TaskDetail,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new study task",
    description="Add a study task with due date, estimated hours, and priority to planner memory.",
)
def create_task(
    req: TaskCreateRequest,
    service: AgentService = Depends(get_agent_service),
) -> TaskDetail:
    try:
        t = service.create_task(
            name=req.name,
            due=req.due,
            estimated_hours=req.estimated_hours,
            priority=req.priority or "medium",
        )
        return TaskDetail(**t)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Could not create task: {exc}",
        )
