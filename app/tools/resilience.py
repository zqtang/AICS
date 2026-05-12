"""Resilience decorators for retry and circuit breaker patterns.

This module provides decorators using tenacity for retry logic
and pybreaker for circuit breaker pattern.
"""

import asyncio
import functools
from typing import Any, Callable, Optional, Type, TypeVar

import pybreaker
import tenacity
from tenacity import (
    RetryCallState,
    Retrying,
    before_sleep_log,
    stop_after_attempt,
    wait_exponential,
)

from app.core.logging import get_logger


logger = get_logger(__name__)

T = TypeVar("T")


class CircuitBreakerConfig:
    """Configuration for circuit breaker."""

    def __init__(
        self,
        failure_threshold: int = 5,
        recovery_timeout: int = 60,
        expected_exceptions: tuple = (Exception,),
        excluded_exceptions: tuple = (),
    ):
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self.expected_exceptions = expected_exceptions
        self.excluded_exceptions = excluded_exceptions


# Default circuit breakers for different services
database_breaker = pybreaker.CircuitBreaker(
    failmax=5,
    reset_timeout=60,
    exclude=[pybreaker.CircuitBreakerError],
)

llm_breaker = pybreaker.CircuitBreaker(
    failmax=3,
    reset_timeout=30,
    exclude=[pybreaker.CircuitBreakerError],
)

vector_breaker = pybreaker.CircuitBreaker(
    failmax=5,
    reset_timeout=60,
    exclude=[pybreaker.CircuitBreakerError],
)


def circuit_breaker(
    breaker: pybreaker.CircuitBreaker,
    fallback: Optional[Callable[..., Any]] = None,
):
    """Decorator to apply circuit breaker pattern.

    Args:
        breaker: CircuitBreaker instance
        fallback: Optional fallback function

    Returns:
        Decorated function
    """
    def decorator(func: Callable[..., T]) -> Callable[..., T]:
        @functools.wraps(func)
        async def async_wrapper(*args: Any, **kwargs: Any) -> Any:
            try:
                return await breaker.call(func, *args, **kwargs)
            except pybreaker.CircuitBreakerError:
                logger.warning("circuit_breaker_open", func=func.__name__)
                if fallback:
                    logger.info("executing_fallback", func=func.__name__)
                    if asyncio.iscoroutinefunction(fallback):
                        return await fallback(*args, **kwargs)
                    return fallback(*args, **kwargs)
                return {
                    "success": False,
                    "error": "Service temporarily unavailable. Please try again later.",
                    "circuit_open": True,
                }
            except Exception as e:
                logger.error("circuit_breaker_error", func=func.__name__, error=str(e))
                raise

        @functools.wraps(func)
        def sync_wrapper(*args: Any, **kwargs: Any) -> Any:
            try:
                return breaker.call(func, *args, **kwargs)
            except pybreaker.CircuitBreakerError:
                logger.warning("circuit_breaker_open", func=func.__name__)
                if fallback:
                    logger.info("executing_fallback", func=func.__name__)
                    return fallback(*args, **kwargs)
                return {
                    "success": False,
                    "error": "Service temporarily unavailable. Please try again later.",
                    "circuit_open": True,
                }

        if asyncio.iscoroutinefunction(func):
            return async_wrapper
        return sync_wrapper

    return decorator


def retry_with_exponential_backoff(
    max_attempts: int = 3,
    min_wait: float = 1.0,
    max_wait: float = 10.0,
    retry_on: tuple = (Exception,),
    exceptions_to_retry: Optional[list[Type[Exception]]] = None,
):
    """Decorator for retry with exponential backoff.

    Args:
        max_attempts: Maximum retry attempts
        min_wait: Minimum wait time between retries (seconds)
        max_wait: Maximum wait time between retries (seconds)
        retry_on: Exception types to retry on
        exceptions_to_retry: Specific exception types

    Returns:
        Decorated function
    """
    def decorator(func: Callable[..., T]) -> Callable[..., T]:
        @functools.wraps(func)
        async def async_wrapper(*args: Any, **kwargs: Any) -> Any:
            retry_kwargs = {
                "stop": stop_after_attempt(max_attempts),
                "wait": wait_exponential(min=min_wait, max=max_wait),
                "before_sleep": before_sleep_log(logger, tenacity.WARNING),
                "reraise": True,
            }

            if exceptions_to_retry:
                retry_kwargs["retry"] = tenacity.retry_if_exception_type(
                    tuple(exceptions_to_retry)
                )

            async def _call():
                return await func(*args, **kwargs)

            for attempt in Retrying(**retry_kwargs):
                with attempt:
                    try:
                        return await _call()
                    except Exception as e:
                        if isinstance(e, retry_kwargs.get("retry", Exception)):
                            raise
                        if not any(isinstance(e, exc_type) for exc_type in (Exception,)):
                            raise
                        logger.warning(
                            "retry_attempt",
                            func=func.__name__,
                            attempt=attempt.retry_state.attempt_number,
                            error=str(e),
                        )
                        raise

        @functools.wraps(func)
        def sync_wrapper(*args: Any, **kwargs: Any) -> Any:
            retry_kwargs = {
                "stop": stop_after_attempt(max_attempts),
                "wait": wait_exponential(min=min_wait, max=max_wait),
                "before_sleep": before_sleep_log(logger, tenacity.WARNING),
                "reraise": True,
            }

            for attempt in Retrying(**retry_kwargs):
                with attempt:
                    try:
                        return func(*args, **kwargs)
                    except Exception as e:
                        logger.warning(
                            "retry_attempt",
                            func=func.__name__,
                            attempt=attempt.retry_state.attempt_number,
                            error=str(e),
                        )
                        raise

        if asyncio.iscoroutinefunction(func):
            return async_wrapper
        return sync_wrapper

    return decorator


def circuit_breaker_for_db(func: Callable[..., T]) -> Callable[..., T]:
    """Decorator for database circuit breaker with fallback.

    Args:
        func: Function to decorate

    Returns:
        Decorated function
    """
    async def fallback(*args: Any, **kwargs: Any) -> dict:
        logger.warning("db_circuit_fallback", func=func.__name__)
        return {
            "success": False,
            "error": "Database service is temporarily unavailable. Please try again later.",
            "circuit_open": True,
        }

    return circuit_breaker(database_breaker, fallback)(func)


def circuit_breaker_for_llm(func: Callable[..., T]) -> Callable[..., T]:
    """Decorator for LLM circuit breaker with fallback.

    Args:
        func: Function to decorate

    Returns:
        Decorated function
    """
    async def fallback(*args: Any, **kwargs: Any) -> dict:
        logger.warning("llm_circuit_fallback", func=func.__name__)
        return {
            "success": False,
            "error": "AI service is temporarily unavailable. Please try again later.",
            "circuit_open": True,
        }

    return circuit_breaker(llm_breaker, fallback)(func)


def circuit_breaker_for_vector(func: Callable[..., T]) -> Callable[..., T]:
    """Decorator for vector database circuit breaker with fallback.

    Args:
        func: Function to decorate

    Returns:
        Decorated function
    """
    async def fallback(*args: Any, **kwargs: Any) -> dict:
        logger.warning("vector_circuit_fallback", func=func.__name__)
        return {
            "success": False,
            "error": "Knowledge base is temporarily unavailable. Please try again later.",
            "circuit_open": True,
        }

    return circuit_breaker(vector_breaker, fallback)(func)


class CircuitBreakerState:
    """Manager for circuit breaker states."""

    @staticmethod
    def get_state(breaker: pybreaker.CircuitBreaker) -> str:
        """Get current state of circuit breaker.

        Args:
            breaker: Circuit breaker instance

        Returns:
            str: Current state (CLOSED, OPEN, HALF_OPEN)
        """
        return breaker.current_state.name

    @staticmethod
    def is_open(breaker: pybreaker.CircuitBreaker) -> bool:
        """Check if circuit breaker is open.

        Args:
            breaker: Circuit breaker instance

        Returns:
            bool: True if open
        """
        return breaker.current_state == pybreaker.STATE_OPEN

    @staticmethod
    def get_stats(breaker: pybreaker.CircuitBreaker) -> dict:
        """Get circuit breaker statistics.

        Args:
            breaker: Circuit breaker instance

        Returns:
            dict: Statistics
        """
        return {
            "state": breaker.current_state.name,
            "fail_counter": breaker.fail_counter,
            "success_counter": breaker.success_counter,
            "fail_max": breaker.fail_max,
            "reset_timeout": breaker.reset_timeout,
        }
