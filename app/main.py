"""FastAPI application entry point.

This module initializes the FastAPI application with all middleware,
dependencies, and route configurations for the AI Customer Service backend.
"""

import asyncio
from contextlib import asynccontextmanager
from typing import Any, AsyncGenerator

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.response import success_response
from app.core.config import get_settings
from app.core.database import db_manager
from app.core.exceptions import register_exception_handlers
from app.core.logging import LoggingMiddleware, get_logger, setup_logging
from app.core.milvus import milvus_manager
from app.core.redis import redis_manager


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Application lifespan manager for startup and shutdown.

    Args:
        app: FastAPI application instance

    Yields:
        None
    """
    logger = get_logger()
    logger.info("application_starting", app_name=settings.app.app_name)

    db_manager.init()
    redis_manager.init()

    try:
        milvus_manager.init()
        logger.info("milvus_connected")
    except Exception as e:
        logger.warning("milvus_connection_skipped", reason=str(e))

    logger.info("application_ready", app_name=settings.app.app_name)

    yield

    logger.info("application_shutting_down")

    await redis_manager.close()
    await db_manager.close()
    milvus_manager.close()

    logger.info("application_stopped")


settings = get_settings()
setup_logging()

app = FastAPI(
    title=settings.app.app_name,
    version=settings.app.app_version,
    description="Asynchronous AI Customer Service Backend System",
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.app.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.add_middleware(LoggingMiddleware)

register_exception_handlers(app)


@app.get("/")
async def root() -> JSONResponse:
    """Root endpoint.

    Returns:
        JSONResponse: Welcome message
    """
    return JSONResponse(
        status_code=200,
        content={
            "code": 200,
            "message": f"Welcome to {settings.app.app_name}",
            "data": {
                "name": settings.app.app_name,
                "version": settings.app.app_version,
                "docs": "/docs",
            },
        },
    )


@app.get("/health")
async def health_check() -> dict[str, Any]:
    """Health check endpoint.

    Returns:
        dict: Health status
    """
    health_status = {
        "status": "healthy",
        "database": "unknown",
        "redis": "unknown",
        "milvus": "unknown",
    }

    try:
        if db_manager._engine:
            health_status["database"] = "connected"
    except Exception:
        health_status["database"] = "disconnected"

    try:
        if redis_manager._client:
            result = redis_manager.client.ping()
            if asyncio.iscoroutine(result):
                await result
            health_status["redis"] = "connected"
    except Exception:
        health_status["redis"] = "disconnected"

    try:
        if milvus_manager.is_connected:
            health_status["milvus"] = "connected"
    except Exception:
        health_status["milvus"] = "disconnected"

    return success_response(
        data=health_status,
        message="Health check completed",
    )


@app.get(f"{settings.app.api_prefix}/status")
async def api_status() -> dict[str, Any]:
    """API status endpoint.

    Returns:
        dict: API status information
    """
    return success_response(
        data={
            "app_name": settings.app.app_name,
            "version": settings.app.app_version,
            "environment": "development" if settings.app.debug else "production",
        },
        message="API is running",
    )


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=8000,
        reload=settings.app.debug,
        log_level=settings.logging.level.lower(),
    )
