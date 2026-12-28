import asyncio
import time
from typing import Optional, Protocol

import redis.asyncio as aioredis

from src.core.config import Config


class AsyncRedisProtocol(Protocol):
    async def get(self, key: str) -> Optional[str]: ...
    async def set(
        self,
        key: str,
        value: str,
        ex: Optional[int] = None,
        nx: bool = False,
    ) -> Optional[bool]: ...
    async def getdel(self, key: str) -> Optional[str]: ...
    async def delete(self, *keys: str) -> int: ...
    async def incr(self, key: str) -> int: ...
    async def expire(self, key: str, seconds: int) -> bool: ...
    async def ttl(self, key: str) -> int: ...
    async def aclose(self) -> None: ...


class InMemoryAsyncRedis:
    """Минимальный async in-memory Redis для тестов (MODE=TEST)."""

    def __init__(self) -> None:
        self._store: dict[str, tuple[str, Optional[float]]] = {}
        self._lock = asyncio.Lock()

    def _cleanup_key(self, key: str) -> None:
        entry = self._store.get(key)
        if entry is None:
            return
        _, expires_at = entry
        if expires_at is not None and expires_at <= time.monotonic():
            self._store.pop(key, None)

    async def get(self, key: str) -> Optional[str]:
        async with self._lock:
            self._cleanup_key(key)
            entry = self._store.get(key)
            return entry[0] if entry is not None else None

    async def set(
        self,
        key: str,
        value: str,
        ex: Optional[int] = None,
        nx: bool = False,
    ) -> Optional[bool]:
        async with self._lock:
            self._cleanup_key(key)
            if nx and key in self._store:
                return None
            expires_at = (time.monotonic() + ex) if ex is not None else None
            self._store[key] = (str(value), expires_at)
            return True

    async def getdel(self, key: str) -> Optional[str]:
        async with self._lock:
            self._cleanup_key(key)
            entry = self._store.pop(key, None)
            return entry[0] if entry is not None else None

    async def delete(self, *keys: str) -> int:
        async with self._lock:
            removed = 0
            for key in keys:
                self._cleanup_key(key)
                if self._store.pop(key, None) is not None:
                    removed += 1
            return removed

    async def incr(self, key: str) -> int:
        async with self._lock:
            self._cleanup_key(key)
            entry = self._store.get(key)
            if entry is None:
                self._store[key] = ("1", None)
                return 1
            current_val, expires_at = entry
            new_val = int(current_val) + 1
            self._store[key] = (str(new_val), expires_at)
            return new_val

    async def expire(self, key: str, seconds: int) -> bool:
        async with self._lock:
            self._cleanup_key(key)
            entry = self._store.get(key)
            if entry is None:
                return False
            self._store[key] = (entry[0], time.monotonic() + seconds)
            return True

    async def ttl(self, key: str) -> int:
        async with self._lock:
            self._cleanup_key(key)
            entry = self._store.get(key)
            if entry is None:
                return -2
            expires_at = entry[1]
            if expires_at is None:
                return -1
            remaining = int(expires_at - time.monotonic())
            return remaining if remaining > 0 else -2

    async def clear(self) -> None:
        async with self._lock:
            self._store.clear()

    async def aclose(self) -> None:
        await self.clear()


def create_redis_client(config: Config) -> AsyncRedisProtocol:
    if config.env.mode.upper() == "TEST":
        return InMemoryAsyncRedis()
    return aioredis.from_url(
        config.env.redis_url,
        decode_responses=True,
    )
