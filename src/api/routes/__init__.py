"""
src/api/routes/__init__.py
==========================
Exports all API routers.
"""

from src.api.routes.agent import router as agent_router
from src.api.routes.approval import router as approval_router
from src.api.routes.health import router as health_router
from src.api.routes.memory import router as memory_router
from src.api.routes.schedule import router as schedule_router
from src.api.routes.tasks import router as tasks_router
from src.api.routes.traces import router as traces_router

__all__ = [
    "agent_router",
    "approval_router",
    "health_router",
    "memory_router",
    "schedule_router",
    "tasks_router",
    "traces_router",
]
