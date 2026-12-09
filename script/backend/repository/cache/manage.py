"""Pick the cache backend: Redis when host and port are given, local otherwise."""

import asyncio
from pathlib import Path

from diskcache import Cache
from redis.asyncio import Redis

from script.backend.exceptions import CacheConnectionError
from script.backend.logs import logger
from script.backend.repository.cache.operations.local import LocalOperations
from script.backend.repository.cache.operations.redis import RedisOperations

CACHE_DIR = Path(__file__).resolve().parents[4] / "data" / "cache"
RETRIES = 3
RETRY_DELAY = 1
TEST_KEY = "connection:test"


class CacheManager:
    def __init__(
        self,
        redis_host: str | None = None,
        redis_port: str | None = None,
        redis_password: str | None = None,
    ) -> None:
        self._redis_host = redis_host
        self._redis_port = redis_port
        self._redis_password = redis_password
        self.operations: LocalOperations | RedisOperations
        self._get_instance()

    def _get_instance(self) -> None:
        if self._redis_host is None or self._redis_port is None:
            CACHE_DIR.mkdir(parents=True, exist_ok=True)
            self.operations = LocalOperations(Cache(str(CACHE_DIR)))
            logger.info(f"No redis host/port; using local cache in {CACHE_DIR}")
            return

        client = Redis(
            host=self._redis_host,
            port=int(self._redis_port),
            password=self._redis_password or None,
            decode_responses=True,
            socket_connect_timeout=5,
            socket_timeout=5,
        )
        self.operations = RedisOperations(client)
        logger.info("Using redis cache")

    async def test_connection(self) -> None:
        for attempt in range(1, RETRIES + 1):
            try:
                await self.operations.set_key(TEST_KEY, "ok", ex=10)
                if await self.operations.get_key(TEST_KEY) != "ok":
                    raise ValueError("Cache did not return the stored value")
                await self.operations.delete_keys(TEST_KEY)
            except Exception as error:
                logger.warning(f"Cache attempt {attempt}/{RETRIES} failed ({type(error).__name__})")
                if attempt < RETRIES:
                    await asyncio.sleep(RETRY_DELAY)
                continue

            logger.info(f"Cache connection tested on attempt {attempt}")
            return

        logger.error(f"Cache connection failed after {RETRIES} attempts")
        raise CacheConnectionError(RETRIES)
