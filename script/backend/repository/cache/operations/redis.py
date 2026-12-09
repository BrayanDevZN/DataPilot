"""Redis operations. Every operation runs in a MULTI/EXEC pipeline.

The client is expected to be created with decode_responses=True (and Redis >= 7,
for EXPIRE NX).

Every key gets a ttl. Without ex, set_key uses DEFAULT_TTL, and the operations
that create or grow a key (incr, hset, lpush, sadd...) give DEFAULT_TTL only to
keys that have no expiration yet. An explicit ex always replaces the ttl.
"""

from collections.abc import Awaitable, Callable
from typing import Any

from redis.asyncio import Redis
from redis.asyncio.client import Pipeline
from redis.exceptions import WatchError

from script.backend.exceptions import CacheOperationError
from script.backend.logs import logger

MAX_RETRIES = 5
DEFAULT_TTL = 70

Handler = Callable[[Pipeline], Awaitable[Any]]


class RedisOperations:
    def __init__(self, client: Redis) -> None:
        self.client = client

    async def _transaction(self, operation: str, handler: Handler, *watch_keys: str) -> Any:
        """Run handler inside a pipeline; run it again if a watched key changes.

        The handler must call pipe.multi(), queue its commands and return
        the result of pipe.execute() (or a value, if it gives up before multi).
        """
        for attempt in range(1, MAX_RETRIES + 1):
            try:
                async with self.client.pipeline(transaction=True) as pipe:
                    if watch_keys:
                        await pipe.watch(*watch_keys)
                    return await handler(pipe)
            except WatchError:
                logger.warning(f"Watched key changed in {operation}; attempt {attempt}/{MAX_RETRIES}")
            except Exception as error:
                logger.error(f"Failed to {operation} ({type(error).__name__})")
                raise CacheOperationError(operation) from error

        logger.error(f"Failed to {operation}: watched key kept changing")
        raise CacheOperationError(operation)

    @staticmethod
    def _expire(pipe: Pipeline, key: str, ex: int | None) -> None:
        """Queue the ttl: an explicit ex replaces it, the default only fills a missing one."""
        if ex is None:
            pipe.expire(key, DEFAULT_TTL, nx=True)
        else:
            pipe.expire(key, ex)

    # ----- keys -----

    async def set_key(self, key: str, value: str | int | float, ex: int | None = None) -> bool:
        logger.info("Setting key")

        async def handler(pipe: Pipeline):
            pipe.multi()
            pipe.set(key, value, ex=DEFAULT_TTL if ex is None else ex)
            return await pipe.execute()

        return bool((await self._transaction("set key", handler))[0])

    async def get_key(self, key: str) -> str | None:
        logger.info("Getting key")

        async def handler(pipe: Pipeline):
            pipe.multi()
            pipe.get(key)
            return await pipe.execute()

        return (await self._transaction("get key", handler))[0]

    async def delete_keys(self, *keys: str) -> int:
        logger.info("Deleting keys")

        async def handler(pipe: Pipeline):
            pipe.multi()
            pipe.delete(*keys)
            return await pipe.execute()

        return (await self._transaction("delete keys", handler))[0]

    async def key_exists(self, key: str) -> bool:
        logger.info("Checking key")

        async def handler(pipe: Pipeline):
            pipe.multi()
            pipe.exists(key)
            return await pipe.execute()

        return bool((await self._transaction("check key", handler))[0])

    async def expire_key(self, key: str, seconds: int) -> bool:
        logger.info("Setting key expiration")

        async def handler(pipe: Pipeline):
            pipe.multi()
            pipe.expire(key, seconds)
            return await pipe.execute()

        return bool((await self._transaction("expire key", handler))[0])

    async def key_ttl(self, key: str) -> int:
        logger.info("Getting key ttl")

        async def handler(pipe: Pipeline):
            pipe.multi()
            pipe.ttl(key)
            return await pipe.execute()

        return (await self._transaction("get key ttl", handler))[0]

    # ----- counters -----

    async def incr(self, key: str, amount: int = 1, ex: int | None = None) -> int:
        logger.info("Incrementing key")

        async def handler(pipe: Pipeline):
            pipe.multi()
            pipe.incrby(key, amount)
            self._expire(pipe, key, ex)
            return await pipe.execute()

        return (await self._transaction("incr", handler))[0]

    async def decr(self, key: str, amount: int = 1, ex: int | None = None) -> int:
        logger.info("Decrementing key")

        async def handler(pipe: Pipeline):
            pipe.multi()
            pipe.decrby(key, amount)
            self._expire(pipe, key, ex)
            return await pipe.execute()

        return (await self._transaction("decr", handler))[0]

    async def incr_limited(self, key: str, limit: int, ex: int | None = None) -> int | None:
        """Increment only while the counter is below limit; None when the limit is reached."""
        logger.info("Incrementing key with limit")

        async def handler(pipe: Pipeline):
            current = int(await pipe.get(key) or 0)
            if current >= limit:
                return None
            pipe.multi()
            pipe.incr(key)
            if current == 0:
                self._expire(pipe, key, ex)
            return (await pipe.execute())[0]

        return await self._transaction("incr limited", handler, key)

    async def compare_and_set(
        self, key: str, expected: str | None, value: str | int | float, ex: int | None = None
    ) -> bool:
        """Set the key only if its current value is the expected one."""
        logger.info("Compare and set key")

        async def handler(pipe: Pipeline):
            if await pipe.get(key) != expected:
                return False
            pipe.multi()
            pipe.set(key, value, ex=DEFAULT_TTL if ex is None else ex)
            await pipe.execute()
            return True

        return await self._transaction("compare and set", handler, key)

    # ----- hashes -----

    async def hset(self, key: str, mapping: dict[str, Any], ex: int | None = None) -> int:
        logger.info("Setting hash fields")

        async def handler(pipe: Pipeline):
            pipe.multi()
            pipe.hset(key, mapping=mapping)
            self._expire(pipe, key, ex)
            return await pipe.execute()

        return (await self._transaction("hset", handler))[0]

    async def hget(self, key: str, field: str) -> str | None:
        logger.info("Getting hash field")

        async def handler(pipe: Pipeline):
            pipe.multi()
            pipe.hget(key, field)
            return await pipe.execute()

        return (await self._transaction("hget", handler))[0]

    async def hgetall(self, key: str) -> dict[str, str]:
        logger.info("Getting whole hash")

        async def handler(pipe: Pipeline):
            pipe.multi()
            pipe.hgetall(key)
            return await pipe.execute()

        return (await self._transaction("hgetall", handler))[0]

    async def hdel(self, key: str, *fields: str) -> int:
        logger.info("Deleting hash fields")

        async def handler(pipe: Pipeline):
            pipe.multi()
            pipe.hdel(key, *fields)
            return await pipe.execute()

        return (await self._transaction("hdel", handler))[0]

    async def hincr(self, key: str, field: str, amount: int = 1) -> int:
        logger.info("Incrementing hash field")

        async def handler(pipe: Pipeline):
            pipe.multi()
            pipe.hincrby(key, field, amount)
            self._expire(pipe, key, None)
            return await pipe.execute()

        return (await self._transaction("hincr", handler))[0]

    # ----- lists -----

    async def lpush(self, key: str, *values: str, ex: int | None = None) -> int:
        logger.info("Pushing to the head of the list")

        async def handler(pipe: Pipeline):
            pipe.multi()
            pipe.lpush(key, *values)
            self._expire(pipe, key, ex)
            return await pipe.execute()

        return (await self._transaction("lpush", handler))[0]

    async def rpush(self, key: str, *values: str, ex: int | None = None) -> int:
        logger.info("Pushing to the tail of the list")

        async def handler(pipe: Pipeline):
            pipe.multi()
            pipe.rpush(key, *values)
            self._expire(pipe, key, ex)
            return await pipe.execute()

        return (await self._transaction("rpush", handler))[0]

    async def lpop(self, key: str) -> str | None:
        logger.info("Popping from the head of the list")

        async def handler(pipe: Pipeline):
            pipe.multi()
            pipe.lpop(key)
            return await pipe.execute()

        return (await self._transaction("lpop", handler))[0]

    async def lrange(self, key: str, start: int = 0, stop: int = -1) -> list[str]:
        logger.info("Reading list range")

        async def handler(pipe: Pipeline):
            pipe.multi()
            pipe.lrange(key, start, stop)
            return await pipe.execute()

        return (await self._transaction("lrange", handler))[0]

    # ----- sets -----

    async def sadd(self, key: str, *members: str, ex: int | None = None) -> int:
        logger.info("Adding set members")

        async def handler(pipe: Pipeline):
            pipe.multi()
            pipe.sadd(key, *members)
            self._expire(pipe, key, ex)
            return await pipe.execute()

        return (await self._transaction("sadd", handler))[0]

    async def srem(self, key: str, *members: str) -> int:
        logger.info("Removing set members")

        async def handler(pipe: Pipeline):
            pipe.multi()
            pipe.srem(key, *members)
            return await pipe.execute()

        return (await self._transaction("srem", handler))[0]

    async def smembers(self, key: str) -> set[str]:
        logger.info("Reading set members")

        async def handler(pipe: Pipeline):
            pipe.multi()
            pipe.smembers(key)
            return await pipe.execute()

        return (await self._transaction("smembers", handler))[0]

    async def sismember(self, key: str, member: str) -> bool:
        logger.info("Checking set member")

        async def handler(pipe: Pipeline):
            pipe.multi()
            pipe.sismember(key, member)
            return await pipe.execute()

        return bool((await self._transaction("sismember", handler))[0])
