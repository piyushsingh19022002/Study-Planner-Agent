"""
src/api/__init__.py
===================
REST API package for Study Planner Agent.
"""

from src.api.app import app, create_app

__all__ = ["app", "create_app"]
