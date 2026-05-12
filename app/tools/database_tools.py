"""Database tools for MySQL queries.

This module provides query_repair_order tool with
resilience patterns (retry, circuit breaker) and caching.
"""

import time
from datetime import datetime
from typing import Any, Optional

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import db_manager
from app.core.logging import get_logger
from app.tools.cache import cache_decorator
from app.tools.resilience import (
    circuit_breaker_for_db,
    retry_with_exponential_backoff,
)


logger = get_logger(__name__)


class RepairOrder:
    """Repair order data model."""

    def __init__(
        self,
        order_id: str,
        title: str,
        description: str,
        status: str,
        priority: str,
        reporter: str,
        assignee: Optional[str],
        created_at: datetime,
        updated_at: datetime,
        location: Optional[str] = None,
        category: Optional[str] = None,
        images: Optional[list[str]] = None,
    ):
        self.order_id = order_id
        self.title = title
        self.description = description
        self.status = status
        self.priority = priority
        self.reporter = reporter
        self.assignee = assignee
        self.created_at = created_at
        self.updated_at = updated_at
        self.location = location
        self.category = category
        self.images = images or []

    def to_dict(self) -> dict:
        """Convert to dictionary."""
        return {
            "order_id": self.order_id,
            "title": self.title,
            "description": self.description,
            "status": self.status,
            "priority": self.priority,
            "reporter": self.reporter,
            "assignee": self.assignee,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
            "location": self.location,
            "category": self.category,
            "images": self.images,
        }


async def _fetch_repair_order_internal(order_id: str) -> dict:
    """Internal function to fetch repair order from database.

    Args:
        order_id: Repair order ID

    Returns:
        dict: Query result
    """
    start_time = time.perf_counter()

    async with db_manager.session() as session:
        query = text("""
            SELECT
                id as order_id,
                title,
                description,
                status,
                priority,
                reporter,
                assignee,
                created_at,
                updated_at,
                location,
                category
            FROM repair_orders
            WHERE id = :order_id OR order_no = :order_id
            LIMIT 1
        """)

        result = await session.execute(query, {"order_id": order_id})
        row = result.fetchone()

        execution_time = (time.perf_counter() - start_time) * 1000

        if not row:
            logger.info("repair_order_not_found", order_id=order_id)
            return {
                "success": False,
                "error": f"Repair order {order_id} not found",
                "order_id": order_id,
            }

        order_dict = {
            "order_id": row.order_id,
            "title": row.title,
            "description": row.description,
            "status": row.status,
            "priority": row.priority,
            "reporter": row.reporter,
            "assignee": row.assignee,
            "created_at": row.created_at.isoformat() if row.created_at else None,
            "updated_at": row.updated_at.isoformat() if row.updated_at else None,
            "location": row.location,
            "category": row.category,
        }

        logger.info(
            "repair_order_found",
            order_id=order_id,
            status=row.status,
            execution_time_ms=round(execution_time, 2),
        )

        return {
            "success": True,
            "data": order_dict,
            "execution_time_ms": round(execution_time, 2),
        }


@circuit_breaker_for_db
@retry_with_exponential_backoff(
    max_attempts=3,
    min_wait=1.0,
    max_wait=5.0,
)
@cache_decorator(ttl=180)
async def query_repair_order(order_id: str) -> dict:
    """Query repair order by order ID.

    This tool queries the MySQL database for repair/maintenance
    orders and returns the order details.

    Args:
        order_id: Repair order ID or order number

    Returns:
        dict: Query result with order details

    Example:
        >>> result = await query_repair_order("REP-2024-001")
        >>> if result["success"]:
        ...     print(result["data"]["status"])
    """
    logger.info("query_repair_order_called", order_id=order_id)

    try:
        result = await _fetch_repair_order_internal(order_id)
        return result
    except Exception as e:
        logger.error("query_repair_order_error", order_id=order_id, error=str(e))
        return {
            "success": False,
            "error": f"Failed to query repair order: {str(e)}",
            "order_id": order_id,
        }


async def query_repair_orders_by_status(status: str, limit: int = 10) -> dict:
    """Query repair orders by status.

    Args:
        status: Order status (pending, processing, resolved, closed)
        limit: Maximum number of results

    Returns:
        dict: Query results
    """
    start_time = time.perf_counter()

    async with db_manager.session() as session:
        query = text("""
            SELECT
                id as order_id,
                title,
                status,
                priority,
                reporter,
                created_at,
                updated_at
            FROM repair_orders
            WHERE status = :status
            ORDER BY created_at DESC
            LIMIT :limit
        """)

        result = await session.execute(query, {"status": status, "limit": limit})
        rows = result.fetchall()

        execution_time = (time.perf_counter() - start_time) * 1000

        orders = [
            {
                "order_id": row.order_id,
                "title": row.title,
                "status": row.status,
                "priority": row.priority,
                "reporter": row.reporter,
                "created_at": row.created_at.isoformat() if row.created_at else None,
            }
            for row in rows
        ]

        logger.info(
            "query_repair_orders_by_status",
            status=status,
            count=len(orders),
            execution_time_ms=round(execution_time, 2),
        )

        return {
            "success": True,
            "data": orders,
            "count": len(orders),
            "execution_time_ms": round(execution_time, 2),
        }


async def update_repair_order_status(order_id: str, status: str) -> dict:
    """Update repair order status.

    Args:
        order_id: Repair order ID
        status: New status

    Returns:
        dict: Update result
    """
    async with db_manager.session() as session:
        query = text("""
            UPDATE repair_orders
            SET status = :status, updated_at = NOW()
            WHERE id = :order_id OR order_no = :order_id
        """)

        result = await session.execute(query, {"status": status, "order_id": order_id})
        await session.commit()

        if result.rowcount == 0:
            return {
                "success": False,
                "error": f"Repair order {order_id} not found",
            }

        logger.info("repair_order_status_updated", order_id=order_id, new_status=status)

        return {
            "success": True,
            "message": f"Order status updated to {status}",
        }
