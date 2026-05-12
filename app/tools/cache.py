"""Redis caching decorator for tool results.

This module provides a caching decorator that stores
frequently accessed results in Redis with TTL.
"""

import asyncio
import functools
import hashlib
import json
from datetime import datetime
from typing import Any, Callable, Optional

from app.core.logging import get_logger
from app.core.redis import redis_manager


logger = get_logger(__name__)


class CacheConfig:
    """Cache configuration."""

    def __init__(
        self,
        ttl: int = 300,
        key_prefix: str = "tool_cache:",
        use_compression: bool = False,
    ):
        self.ttl = ttl
        self.key_prefix = key_prefix
        self.use_compression = use_compression


# Default cache config
default_cache_config = CacheConfig(ttl=300, key_prefix="aics:cache:")


def generate_cache_key(func_name: str, args: tuple, kwargs: dict) -> str:
    """Generate a unique cache key.

    Args:
        func_name: Function name
        args: Positional arguments
        kwargs: Keyword arguments

    Returns:
        str: Cache key
    """
    key_parts = [func_name]

    for arg in args:
        if hasattr(arg, "__dict__"):
            key_parts.append(str(hash(frozenset(arg.__dict__.items()))))
        else:
            key_parts.append(str(arg))

    for k, v in sorted(kwargs.items()):
        key_parts.append(f"{k}={v}")

    key_string = ":".join(str(p) for p in key_parts)
    key_hash = hashlib.md5(key_string.encode()).hexdigest()

    return f"{default_cache_config.key_prefix}{func_name}:{key_hash}"


def cache_result(
    ttl: int = 300,
    key_prefix: Optional[str] = None,
    cache_none: bool = False,
    cache_errors: bool = False,
):
    """Decorator to cache function results in Redis.

    Args:
        ttl: Time to live in seconds
        key_prefix: Optional key prefix override
        cache_none: Whether to cache None results
        cache_errors: Whether to cache error results

    Returns:
        Decorated function
    """
    def decorator(func: Callable[..., Any]) -> Callable[..., Any]:
        prefix = key_prefix or f"{default_cache_config.key_prefix}{func.__name__}"

        @functools.wraps(func)
        async def async_wrapper(*args: Any, **kwargs: Any) -> Any:
            cache_key = generate_cache_key(func.__name__, args, kwargs)

            try:
                cached = await redis_manager.get(cache_key)
                if cached:
                    logger.debug("cache_hit", key=cache_key, func=func.__name__)
                    return json.loads(cached)

                logger.debug("cache_miss", key=cache_key, func=func.__name__)

                result = await func(*args, **kwargs)

                if result is None and not cache_none:
                    return result

                if isinstance(result, dict) and not result.get("success", True) and not cache_errors:
                    return result

                if isinstance(result, dict):
                    cache_value = json.dumps(result, default=str)
                elif isinstance(result, (str, int, float, bool)):
                    cache_value = json.dumps(result)
                else:
                    cache_value = json.dumps({"data": str(result)})

                await redis_manager.set(cache_key, cache_value, expire=ttl)

                return result

            except Exception as e:
                logger.error("cache_error", func=func.__name__, error=str(e))
                return await func(*args, **kwargs)

        @functools.wraps(func)
        def sync_wrapper(*args: Any, **kwargs: Any) -> Any:
            cache_key = generate_cache_key(func.__name__, args, kwargs)

            try:
                import asyncio
                loop = asyncio.new_event_loop()
                cached = loop.run_until_complete(redis_manager.get(cache_key))
                loop.close()

                if cached:
                    logger.debug("cache_hit", key=cache_key, func=func.__name__)
                    return json.loads(cached)

            except Exception as e:
                logger.error("cache_error", func=func.__name__, error=str(e))

            return func(*args, **kwargs)

        if asyncio.iscoroutinefunction(func):
            return async_wrapper
        return sync_wrapper

    return decorator


def invalidate_cache(key_pattern: str) -> None:
    """Invalidate cache entries matching pattern.

    Args:
        key_pattern: Redis key pattern (e.g., "aics:cache:query_*")
    """
    try:
        import asyncio
        loop = asyncio.new_event_loop()
        loop.run_until_complete(_invalidate_cache_async(key_pattern))
        loop.close()
    except Exception as e:
        logger.error("cache_invalidate_error", pattern=key_pattern, error=str(e))


async def _invalidate_cache_async(key_pattern: str) -> None:
    """Async version of cache invalidation.

    Args:
        key_pattern: Redis key pattern
    """
    try:
        client = redis_manager.client
        keys = await client.keys(key_pattern)
        if keys:
            await client.delete(*keys)
            logger.info("cache_invalidated", pattern=key_pattern, count=len(keys))
    except Exception as e:
        logger.error("cache_invalidate_error", pattern=key_pattern, error=str(e))


def cache_decorator(
    func: Callable[..., Any] = None,
    *,
    ttl: int = 300,
    key_prefix: Optional[str] = None,
) -> Callable[..., Any]:
    """Flexible cache decorator that can be used with or without parentheses.

    Args:
        func: Function to decorate (when used without parentheses)
        ttl: Time to live in seconds
        key_prefix: Optional key prefix

    Returns:
        Decorated function or decorator
    """
    def decorator(f: Callable[..., Any]) -> Callable[..., Any]:
        return cache_result(ttl=ttl, key_prefix=key_prefix)(f)

    if func is not None:
        return decorator(func)
    return decorator


class ToolCache:
    """Cache manager for tool results."""

    def __init__(self, default_ttl: int = 300):
        self.default_ttl = default_ttl
        self._cache_stats = {"hits": 0, "misses": 0, "errors": 0}

    async def get(self, key: str) -> Optional[Any]:
        """Get cached value.

        Args:
            key: Cache key

        Returns:
            Cached value or None
        """
        try:
            cached = await redis_manager.get(key)
            if cached:
                self._cache_stats["hits"] += 1
                return json.loads(cached)
            self._cache_stats["misses"] += 1
            return None
        except Exception as e:
            self._cache_stats["errors"] += 1
            logger.error("cache_get_error", key=key, error=str(e))
            return None

    async def set(self, key: str, value: Any, ttl: Optional[int] = None) -> bool:
        """Set cache value.

        Args:
            key: Cache key
            value: Value to cache
            ttl: Optional TTL override

        Returns:
            bool: Success status
        """
        try:
            cache_ttl = ttl or self.default_ttl
            cache_value = json.dumps(value, default=str)
            return await redis_manager.set(key, cache_value, expire=cache_ttl)
        except Exception as e:
            logger.error("cache_set_error", key=key, error=str(e))
            return False

    async def delete(self, key: str) -> bool:
        """Delete cached value.

        Args:
            key: Cache key

        Returns:
            bool: Success status
        """
        try:
            result = await redis_manager.delete(key)
            return result > 0
        except Exception as e:
            logger.error("cache_delete_error", key=key, error=str(e))
            return False

    def get_stats(self) -> dict:
        """Get cache statistics.

        Returns:
            dict: Cache stats
        """
        total = self._cache_stats["hits"] + self._cache_stats["misses"]
        hit_rate = self._cache_stats["hits"] / total if total > 0 else 0

        return {
            **self._cache_stats,
            "total_requests": total,
            "hit_rate": round(hit_rate, 4),
        }


# Global tool cache instance
tool_cache = ToolCache()


def get_tool_cache() -> ToolCache:
    """Get the global tool cache instance."""
    return tool_cache
