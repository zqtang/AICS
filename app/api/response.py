"""Unified API response format.

This module provides standardized response models and utilities
for consistent API responses across the application.
"""

from typing import Any, Generic, Optional, TypeVar

from pydantic import BaseModel, Field

from app.core.logging import get_trace_id


T = TypeVar("T")


class ResponseMetadata(BaseModel):
    """Response metadata."""

    trace_id: str = Field(default="", description="Trace ID for request tracking")
    timestamp: str = Field(default="", description="Response timestamp")
    request_id: Optional[str] = Field(default=None, description="Request ID")


class BaseResponse(BaseModel, Generic[T]):
    """Base response model with standard structure."""

    code: int = Field(default=200, description="Response code (0 for success, non-zero for error)")
    message: str = Field(default="success", description="Response message")
    data: Optional[T] = Field(default=None, description="Response data payload")
    trace_id: str = Field(default="", description="Trace ID for tracing")


class PaginatedData(BaseModel, Generic[T]):
    """Paginated data wrapper."""

    items: list[T] = Field(default_factory=list, description="Items in current page")
    total: int = Field(default=0, description="Total number of items")
    page: int = Field(default=1, description="Current page number")
    page_size: int = Field(default=20, description="Items per page")
    total_pages: int = Field(default=0, description="Total number of pages")


def success_response(
    data: Optional[Any] = None,
    message: str = "success",
    code: int = 200,
) -> dict[str, Any]:
    """Create a success response.

    Args:
        data: Response data payload
        message: Success message
        code: Response code (default 200)

    Returns:
        dict: Formatted success response
    """
    return {
        "code": code,
        "message": message,
        "data": data,
        "trace_id": get_trace_id() or "",
    }


def error_response(
    code: int,
    message: str,
    details: Optional[Any] = None,
) -> dict[str, Any]:
    """Create an error response.

    Args:
        code: Error code
        message: Error message
        details: Additional error details

    Returns:
        dict: Formatted error response
    """
    return {
        "code": code,
        "message": message,
        "data": None,
        "details": details,
        "trace_id": get_trace_id() or "",
    }


def paginated_response(
    items: list[Any],
    total: int,
    page: int,
    page_size: int,
    message: str = "success",
) -> dict[str, Any]:
    """Create a paginated response.

    Args:
        items: List of items for current page
        total: Total number of items
        page: Current page number
        page_size: Items per page
        message: Response message

    Returns:
        dict: Formatted paginated response
    """
    total_pages = (total + page_size - 1) // page_size if page_size > 0 else 0

    return {
        "code": 200,
        "message": message,
        "data": {
            "items": items,
            "total": total,
            "page": page,
            "page_size": page_size,
            "total_pages": total_pages,
        },
        "trace_id": get_trace_id() or "",
    }


class APIRouter:
    """Custom APIRouter with default response format."""

    def __init__(self, *args: Any, **kwargs: Any):
        from fastapi import APIRouter as FastAPIRouter

        self.router = FastAPIRouter(*args, **kwargs)

    def add_api_route(self, *args: Any, **kwargs: Any) -> None:
        """Add route with default response processing."""
        self.router.add_api_route(*args, **kwargs)

    def get(self, *args: Any, **kwargs: Any) -> Any:
        """Register GET route."""
        return self.router.get(*args, **kwargs)

    def post(self, *args: Any, **kwargs: Any) -> Any:
        """Register POST route."""
        return self.router.post(*args, **kwargs)

    def put(self, *args: Any, **kwargs: Any) -> Any:
        """Register PUT route."""
        return self.router.put(*args, **kwargs)

    def delete(self, *args: Any, **kwargs: Any) -> Any:
        """Register DELETE route."""
        return self.router.delete(*args, **kwargs)

    def patch(self, *args: Any, **kwargs: Any) -> Any:
        """Register PATCH route."""
        return self.router.patch(*args, **kwargs)
