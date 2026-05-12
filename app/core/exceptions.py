"""Global exception handling and custom exceptions.

This module provides unified exception handling with standard
error codes and formatted error responses.
"""

from enum import Enum
from typing import Any, Optional

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse
from pydantic import ValidationError
from sqlalchemy.exc import SQLAlchemyError

from app.core.logging import get_logger, get_trace_id


class ErrorCode(str, Enum):
    """Standard error codes for the API."""

    SUCCESS = "SUCCESS"
    BAD_REQUEST = "BAD_REQUEST"
    UNAUTHORIZED = "UNAUTHORIZED"
    FORBIDDEN = "FORBIDDEN"
    NOT_FOUND = "NOT_FOUND"
    CONFLICT = "CONFLICT"
    VALIDATION_ERROR = "VALIDATION_ERROR"
    INTERNAL_ERROR = "INTERNAL_ERROR"
    SERVICE_UNAVAILABLE = "SERVICE_UNAVAILABLE"
    DATABASE_ERROR = "DATABASE_ERROR"
    REDIS_ERROR = "REDIS_ERROR"
    MILVUS_ERROR = "MILVUS_ERROR"
    LLM_ERROR = "LLM_ERROR"


class AppException(Exception):
    """Base application exception."""

    def __init__(
        self,
        code: ErrorCode,
        message: str,
        details: Optional[Any] = None,
        status_code: int = status.HTTP_500_INTERNAL_SERVER_ERROR,
    ):
        self.code = code
        self.message = message
        self.details = details
        self.status_code = status_code
        super().__init__(message)


class BadRequestException(AppException):
    """400 Bad Request exception."""

    def __init__(self, message: str = "Bad request", details: Any = None):
        super().__init__(
            code=ErrorCode.BAD_REQUEST,
            message=message,
            details=details,
            status_code=status.HTTP_400_BAD_REQUEST,
        )


class UnauthorizedException(AppException):
    """401 Unauthorized exception."""

    def __init__(self, message: str = "Unauthorized", details: Any = None):
        super().__init__(
            code=ErrorCode.UNAUTHORIZED,
            message=message,
            details=details,
            status_code=status.HTTP_401_UNAUTHORIZED,
        )


class ForbiddenException(AppException):
    """403 Forbidden exception."""

    def __init__(self, message: str = "Forbidden", details: Any = None):
        super().__init__(
            code=ErrorCode.FORBIDDEN,
            message=message,
            details=details,
            status_code=status.HTTP_403_FORBIDDEN,
        )


class NotFoundException(AppException):
    """404 Not Found exception."""

    def __init__(self, message: str = "Resource not found", details: Any = None):
        super().__init__(
            code=ErrorCode.NOT_FOUND,
            message=message,
            details=details,
            status_code=status.HTTP_404_NOT_FOUND,
        )


class DatabaseException(AppException):
    """Database operation exception."""

    def __init__(self, message: str = "Database error", details: Any = None):
        super().__init__(
            code=ErrorCode.DATABASE_ERROR,
            message=message,
            details=details,
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )


class RedisException(AppException):
    """Redis operation exception."""

    def __init__(self, message: str = "Cache error", details: Any = None):
        super().__init__(
            code=ErrorCode.REDIS_ERROR,
            message=message,
            details=details,
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )


class MilvusException(AppException):
    """Milvus vector database exception."""

    def __init__(self, message: str = "Vector store error", details: Any = None):
        super().__init__(
            code=ErrorCode.MILVUS_ERROR,
            message=message,
            details=details,
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )


class LLMException(AppException):
    """LLM provider exception."""

    def __init__(self, message: str = "AI service error", details: Any = None):
        super().__init__(
            code=ErrorCode.LLM_ERROR,
            message=message,
            details=details,
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )


async def app_exception_handler(request: Request, exc: AppException) -> JSONResponse:
    """Handle application exceptions.

    Args:
        request: FastAPI request
        exc: Application exception

    Returns:
        JSONResponse: Formatted error response
    """
    logger = get_logger()
    logger.error(
        "app_exception",
        error_code=exc.code.value,
        message=exc.message,
        details=exc.details,
        path=request.url.path,
        trace_id=get_trace_id(),
    )

    return JSONResponse(
        status_code=exc.status_code,
        content={
            "code": exc.code.value,
            "message": exc.message,
            "details": exc.details,
            "trace_id": get_trace_id(),
        },
    )


async def validation_exception_handler(request: Request, exc: ValidationError) -> JSONResponse:
    """Handle Pydantic validation errors.

    Args:
        request: FastAPI request
        exc: Validation error

    Returns:
        JSONResponse: Formatted validation error response
    """
    logger = get_logger()
    logger.warning(
        "validation_error",
        errors=exc.errors(),
        path=request.url.path,
        trace_id=get_trace_id(),
    )

    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={
            "code": ErrorCode.VALIDATION_ERROR.value,
            "message": "Validation error",
            "details": exc.errors(),
            "trace_id": get_trace_id(),
        },
    )


async def database_exception_handler(request: Request, exc: SQLAlchemyError) -> JSONResponse:
    """Handle SQLAlchemy database errors.

    Args:
        request: FastAPI request
        exc: SQLAlchemy exception

    Returns:
        JSONResponse: Formatted database error response
    """
    logger = get_logger()
    logger.error(
        "database_error",
        error=str(exc),
        path=request.url.path,
        trace_id=get_trace_id(),
    )

    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "code": ErrorCode.DATABASE_ERROR.value,
            "message": "Database operation failed",
            "details": None,
            "trace_id": get_trace_id(),
        },
    )


async def generic_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """Handle all unhandled exceptions.

    Args:
        request: FastAPI request
        exc: Generic exception

    Returns:
        JSONResponse: Formatted error response
    """
    logger = get_logger()
    logger.exception(
        "unhandled_exception",
        error=str(exc),
        error_type=type(exc).__name__,
        path=request.url.path,
        trace_id=get_trace_id(),
    )

    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "code": ErrorCode.INTERNAL_ERROR.value,
            "message": "Internal server error",
            "details": None,
            "trace_id": get_trace_id(),
        },
    )


def register_exception_handlers(app: FastAPI) -> None:
    """Register all exception handlers with the FastAPI app.

    Args:
        app: FastAPI application instance
    """
    app.add_exception_handler(AppException, app_exception_handler)
    app.add_exception_handler(ValidationError, validation_exception_handler)
    app.add_exception_handler(SQLAlchemyError, database_exception_handler)
    app.add_exception_handler(Exception, generic_exception_handler)
