"""
src/api/dependencies.py
=======================
FastAPI dependency providers for the REST API.
"""

from src.services.agent_service import AgentService, default_agent_service


def get_agent_service() -> AgentService:
    """Dependency provider returning the active AgentService instance."""
    return default_agent_service
