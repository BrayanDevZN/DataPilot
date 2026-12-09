"""Local cache operations on top of diskcache (SQLite). Same operations as redis.py.

Values are stored as strings, as Redis does. Every operation runs inside an
exclusive diskcache transaction, so read-modify-write operations are atomic
across threads and processes (no WatchError retry is needed).

Every key gets a ttl, as in redis.py: without ex, set_key uses DEFAULT_TTL, and the
operations that create or grow a key give DEFAULT_TTL only to keys that have no
expiration yet. An explicit ex always replaces the ttl.
"""

import asyncio
import math
import time
from collections.abc import Callable
from typing import Any

from diskcache import Cache

from script.backend.exceptions import CacheOperationError
from script.backend.logs import logger
from script.backend.repository.cache.operations.redis import DEFAULT_TTL


class LocalOperations:
    def __init__(self, cache: Cache) -> None:
        self.cache = cache

    async def _run(self, operation: str, function: Callable[[], Any]) -> Any:
        def locked() -> Any:
            with self.cache.transact():
                return function()

        try:
            return await asyncio.to_thread(locked)
        except Exception as error:
            logger.error(f"Failed to {operation} ({type(error).__name__})")
            raise CacheOperationError(operation) from error

    @staticmethod
    def _expect(value: Any, kind: type) -> Any:
        """Reject a value of the wrong type, as Redis does with WRONGTYPE."""
        if value is not None and not isinstance(value, kind):
            raise TypeError("Operation against a key holding the wrong kind of value")
        return value

    def _read(self, key: str) -> tuple[Any, float | None]:
        return self.cache.get(key, default=None, expire_time=True)

    def _write(self, key: str, value: Any, ex: int | None, expire_time: float | None) -> None:
        """Write value: an explicit ex wins, then the previous expiration, then the default."""
        if ex is None:
            ex = DEFAULT_TTL if expire_time is None else max(expire_time - time.time(), 0.001)
        self.cache.set(key, value, expire=ex)

    def _store(self, key: str, value: Any, ex: int | None, expire_time: float | None) -> None:
        """Like _write, but an empty container removes the key (as Redis does)."""
        if value:
            self._write(key, value, ex, expire_time)
        else:
            self.cache.delete(key)

    # ----- keys -----

    async def set_key(self, key: str, value: str | int | float, ex: int | None = None) -> bool:
        logger.info("Setting key")
        return await self._run("set key", lambda: self.cache.set(key, str(value), expire=DEFAULT_TTL if ex is None else ex))

    async def get_key(self, key: str) -> str | None:
        logger.info("Getting key")
        return await self._run("get key", lambda: self._expect(self.cache.get(key), str))

    async def delete_keys(self, *keys: str) -> int:
        logger.info("Deleting keys")
        return await self._run("delete keys", lambda: sum(self.cache.delete(key) for key in keys))

    async def key_exists(self, key: str) -> bool:
        logger.info("Checking key")
        return await self._run("check key", lambda: key in self.cache)

    async def expire_key(self, key: str, seconds: int) -> bool:
        logger.info("Setting key expiration")
        return await self._run("expire key", lambda: self.cache.touch(key, expire=seconds))

    async def key_ttl(self, key: str) -> int:
        """Seconds left; -1 without expiration, -2 when the key does not exist."""
        logger.info("Getting key ttl")

        def operation() -> int:
            value, expire_time = self._read(key)
            if value is None:
                return -2
            if expire_time is None:
                return -1
            return max(math.ceil(expire_time - time.time()), 0)

        return await self._run("get key ttl", operation)

    # ----- counters -----

    def _add(self, key: str, amount: int, ex: int | None) -> int:
        value, expire_time = self._read(key)
        total = int(self._expect(value, str) or 0) + amount
        self._write(key, str(total), ex, expire_time)
        return total

    async def incr(self, key: str, amount: int = 1, ex: int | None = None) -> int:
        logger.info("Incrementing key")
        return await self._run("incr", lambda: self._add(key, amount, ex))

    async def decr(self, key: str, amount: int = 1, ex: int | None = None) -> int:
        logger.info("Decrementing key")
        return await self._run("decr", lambda: self._add(key, -amount, ex))

    async def incr_limited(self, key: str, limit: int, ex: int | None = None) -> int | None:
        """Increment only while the counter is below limit; None when the limit is reached."""
        logger.info("Incrementing key with limit")

        def operation() -> int | None:
            value, expire_time = self._read(key)
            current = int(self._expect(value, str) or 0)
            if current >= limit:
                return None
            self._write(key, str(current + 1), ex if current == 0 else None, expire_time)
            return current + 1

        return await self._run("incr limited", operation)

    async def compare_and_set(
        self, key: str, expected: str | None, value: str | int | float, ex: int | None = None
    ) -> bool:
        """Set the key only if its current value is the expected one."""
        logger.info("Compare and set key")

        def operation() -> bool:
            if self._expect(self.cache.get(key), str) != expected:
                return False
            self.cache.set(key, str(value), expire=DEFAULT_TTL if ex is None else ex)
            return True

        return await self._run("compare and set", operation)

    # ----- hashes -----

    async def hset(self, key: str, mapping: dict[str, Any], ex: int | None = None) -> int:
        logger.info("Setting hash fields")

        def operation() -> int:
            value, expire_time = self._read(key)
            fields = dict(self._expect(value, dict) or {})
            added = sum(1 for field in mapping if field not in fields)
            fields.update({field: str(item) for field, item in mapping.items()})
            self._store(key, fields, ex, expire_time)
            return added

        return await self._run("hset", operation)

    async def hget(self, key: str, field: str) -> str | None:
        logger.info("Getting hash field")
        return await self._run("hget", lambda: (self._expect(self.cache.get(key), dict) or {}).get(field))

    async def hgetall(self, key: str) -> dict[str, str]:
        logger.info("Getting whole hash")
        return await self._run("hgetall", lambda: dict(self._expect(self.cache.get(key), dict) or {}))

    async def hdel(self, key: str, *fields: str) -> int:
        logger.info("Deleting hash fields")

        def operation() -> int:
            value, expire_time = self._read(key)
            current = dict(self._expect(value, dict) or {})
            removed = sum(1 for field in fields if current.pop(field, None) is not None)
            self._store(key, current, None, expire_time)
            return removed

        return await self._run("hdel", operation)

    async def hincr(self, key: str, field: str, amount: int = 1) -> int:
        logger.info("Incrementing hash field")

        def operation() -> int:
            value, expire_time = self._read(key)
            current = dict(self._expect(value, dict) or {})
            total = int(current.get(field) or 0) + amount
            current[field] = str(total)
            self._store(key, current, None, expire_time)
            return total

        return await self._run("hincr", operation)

    # ----- lists -----

    async def lpush(self, key: str, *values: str, ex: int | None = None) -> int:
        logger.info("Pushing to the head of the list")

        def operation() -> int:
            value, expire_time = self._read(key)
            items = list(self._expect(value, list) or [])
            for item in values:
                items.insert(0, str(item))
            self._store(key, items, ex, expire_time)
            return len(items)

        return await self._run("lpush", operation)

    async def rpush(self, key: str, *values: str, ex: int | None = None) -> int:
        logger.info("Pushing to the tail of the list")

        def operation() -> int:
            value, expire_time = self._read(key)
            items = list(self._expect(value, list) or []) + [str(item) for item in values]
            self._store(key, items, ex, expire_time)
            return len(items)

        return await self._run("rpush", operation)

    async def lpop(self, key: str) -> str | None:
        logger.info("Popping from the head of the list")

        def operation() -> str | None:
            value, expire_time = self._read(key)
            items = list(self._expect(value, list) or [])
            if not items:
                return None
            first = items.pop(0)
            self._store(key, items, None, expire_time)
            return first

        return await self._run("lpop", operation)

    async def lrange(self, key: str, start: int = 0, stop: int = -1) -> list[str]:
        logger.info("Reading list range")

        def operation() -> list[str]:
            items = list(self._expect(self.cache.get(key), list) or [])
            first = max(start + len(items) if start < 0 else start, 0)
            last = stop + len(items) if stop < 0 else stop
            return items[first:last + 1]

        return await self._run("lrange", operation)

    # ----- sets -----

    async def sadd(self, key: str, *members: str, ex: int | None = None) -> int:
        logger.info("Adding set members")

        def operation() -> int:
            value, expire_time = self._read(key)
            items = set(self._expect(value, set) or set())
            new = {str(member) for member in members} - items
            self._store(key, items | new, ex, expire_time)
            return len(new)

        return await self._run("sadd", operation)

    async def srem(self, key: str, *members: str) -> int:
        logger.info("Removing set members")

        def operation() -> int:
            value, expire_time = self._read(key)
            items = set(self._expect(value, set) or set())
            removed = items & {str(member) for member in members}
            self._store(key, items - removed, None, expire_time)
            return len(removed)

        return await self._run("srem", operation)

    async def smembers(self, key: str) -> set[str]:
        logger.info("Reading set members")
        return await self._run("smembers", lambda: set(self._expect(self.cache.get(key), set) or set()))

    async def sismember(self, key: str, member: str) -> bool:
        logger.info("Checking set member")
        return await self._run("sismember", lambda: str(member) in (self._expect(self.cache.get(key), set) or set()))
