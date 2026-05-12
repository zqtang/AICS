"""Async Redis connection pool management.

This module provides Redis connection pool and utilities
for caching and session storage.
"""

from typing import Any, Optional

import redis.asyncio as redis
from redis.asyncio import ConnectionPool, Redis

from app.core.config import get_settings


class RedisManager:
    """Manages async Redis connections and operations."""

    def __init__(self):
        self._pool: ConnectionPool | None = None
        self._client: Redis | None = None

    def init(self) -> None:
        """Initialize the Redis connection pool."""
        settings = get_settings()
        redis_settings = settings.redis

        self._pool = redis.ConnectionPool(
            host=redis_settings.host,
            port=redis_settings.port,
            password=redis_settings.password,
            db=redis_settings.db,
            max_connections=redis_settings.max_connections,
            decode_responses=redis_settings.decode_responses,
        )
        self._client = Redis(connection_pool=self._pool)

    async def close(self) -> None:
        """Close Redis connections."""
        if self._client:
            await self._client.aclose()
            self._client = None
        if self._pool:
            await self._pool.disconnect()
            self._pool = None

    @property
    def client(self) -> Redis:
        """Get Redis client instance.

        Returns:
            Redis: Redis client

        Raises:
            RuntimeError: If Redis not initialized
        """
        if not self._client:
            raise RuntimeError("Redis not initialized. Call init() first.")
        return self._client

    async def get(self, key: str) -> Optional[str]:
        """Get value by key.

        Args:
            key: Redis key

        Returns:
            Optional[str]: Value if exists, None otherwise
        """
        return await self.client.get(key)

    async def set(
        self,
        key: str,
        value: str,
        expire: Optional[int] = None,
    ) -> bool:
        """Set key-value pair.

        Args:
            key: Redis key
            value: Value to store
            expire: Expiration time in seconds

        Returns:
            bool: True if successful
        """
        return await self.client.set(key, value, ex=expire)

    async def delete(self, key: str) -> int:
        """Delete key.

        Args:
            key: Redis key

        Returns:
            int: Number of keys deleted
        """
        return await self.client.delete(key)

    async def exists(self, key: str) -> bool:
        """Check if key exists.

        Args:
            key: Redis key

        Returns:
            bool: True if key exists
        """
        return await self.client.exists(key) > 0

    async def expire(self, key: str, seconds: int) -> bool:
        """Set expiration on key.

        Args:
            key: Redis key
            seconds: Expiration time in seconds

        Returns:
            bool: True if expiration was set
        """
        return await self.client.expire(key, seconds)

    async def ttl(self, key: str) -> int:
        """Get time-to-live of key.

        Args:
            key: Redis key

        Returns:
            int: TTL in seconds, -1 if no expiry, -2 if key doesn't exist
        """
        return await self.client.ttl(key)

    async def hget(self, name: str, key: str) -> Optional[str]:
        """Get hash field value.

        Args:
            name: Hash name
            key: Field key

        Returns:
            Optional[str]: Field value if exists
        """
        return await self.client.hget(name, key)

    async def hset(self, name: str, key: str, value: str) -> int:
        """Set hash field value.

        Args:
            name: Hash name
            key: Field key
            value: Field value

        Returns:
            int: 1 if new field, 0 if field was updated
        """
        return await self.client.hset(name, key, value)

    async def hgetall(self, name: str) -> dict[str, str]:
        """Get all hash fields and values.

        Args:
            name: Hash name

        Returns:
            dict[str, str]: All hash fields
        """
        return await self.client.hgetall(name)

    async def incr(self, key: str, amount: int = 1) -> int:
        """Increment value.

        Args:
            key: Redis key
            amount: Increment amount

        Returns:
            int: New value after increment
        """
        return await self.client.incr(key, amount)

    async def decr(self, key: str, amount: int = 1) -> int:
        """Decrement value.

        Args:
            key: Redis key
            amount: Decrement amount

        Returns:
            int: New value after decrement
        """
        return await self.client.decr(key, amount)


# Global Redis manager instance
redis_manager = RedisManager()


async def get_redis() -> Redis:
    """FastAPI dependency for Redis client injection.

    Returns:
        Redis: Redis client instance
    """
    return redis_manager.client
