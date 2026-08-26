"""
src/api/app.py
==============
FastAPI Application Factory for Study Planner Agent REST API.

Features:
  - CORS middleware configured via environment settings.
  - Request logging middleware (method, path, status, duration).
  - Consistent JSON error response formatting for all errors.
  - OpenAPI Swagger documentation at /docs.
"""

from __future__ import annotations

import logging
import time
from fastapi import FastAPI, HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from src.exceptions import mask_sensitive_data
from src.api.routes import (
    agent_router,
    approval_router,
    health_router,
    memory_router,
    schedule_router,
    tasks_router,
    traces_router,
)
from src.api.schemas.common import ErrorDetail, ErrorResponse
from src.config.settings import settings

logger = logging.getLogger("study_planner_api")


def create_app() -> FastAPI:
    """Create and configure the FastAPI application instance."""
    app = FastAPI(
        title="Study Planner Agent API",
        version="1.0.0",
        description=(
            "REST API exposing the autonomous Study Planner Agent, "
            "Task Management, Deterministic Scheduler, Adaptive Rescheduling, "
            "Human Approval Workflow, and Execution Tracing."
        ),
        docs_url="/docs",
        openapi_url="/openapi.json",
    )

    # 1. CORS Middleware
    origins = settings.cors_origins
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins if origins else ["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # 2. Request Logging Middleware (Fast & Clean)
    @app.middleware("http")
    async def log_requests_middleware(request: Request, call_next):
        start_time = time.perf_counter()
        response = await call_next(request)
        duration_ms = (time.perf_counter() - start_time) * 1000.0

        # Extract trace_id from headers if present
        trace_id = request.headers.get("x-trace-id", "-")
        logger.info(
            f"METHOD={request.method} PATH={request.url.path} "
            f"STATUS={response.status_code} DURATION={duration_ms:.2f}ms TRACE_ID={trace_id}"
        )
        return response

    # 3. Global Exception Handlers for Uniform Error Format
    @app.exception_handler(HTTPException)
    async def http_exception_handler(request: Request, exc: HTTPException):
        err_code = "NOT_FOUND" if exc.status_code == 404 else ("CONFLICT" if exc.status_code == 409 else "HTTP_ERROR")
        return JSONResponse(
            status_code=exc.status_code,
            content=ErrorResponse(
                success=False,
                error=ErrorDetail(code=err_code, message=mask_sensitive_data(str(exc.detail))),
            ).model_dump(),
        )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(request: Request, exc: RequestValidationError):
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content=ErrorResponse(
                success=False,
                error=ErrorDetail(
                    code="VALIDATION_ERROR",
                    message="Request validation failed. Please check your payload parameters.",
                    details={"errors": exc.errors()},
                ),
            ).model_dump(),
        )

    @app.exception_handler(Exception)
    async def global_exception_handler(request: Request, exc: Exception):
        logger.error(f"Unhandled server error on {request.method} {request.url.path}: {exc}", exc_info=True)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=ErrorResponse(
                success=False,
                error=ErrorDetail(
                    code="INTERNAL_SERVER_ERROR",
                    message="An unexpected server error occurred while processing your request.",
                ),
            ).model_dump(),
        )

    # 4. Register API Routers under /api
    api_prefix = "/api"
    app.include_router(health_router, prefix=api_prefix)
    app.include_router(agent_router, prefix=api_prefix)
    app.include_router(schedule_router, prefix=api_prefix)
    app.include_router(tasks_router, prefix=api_prefix)
    app.include_router(approval_router, prefix=api_prefix)
    app.include_router(traces_router, prefix=api_prefix)
    app.include_router(memory_router, prefix=api_prefix)

    return app


# Default app instance for ASGI servers (e.g. uvicorn src.api.app:app)
app = create_app()
