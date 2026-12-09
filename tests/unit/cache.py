"""Run: python tests/unit/cache.py

Everything is reached through DatabaseManager(...).cache. The local cache lives in a
temp dir and Redis is replaced by fakeredis (no Redis server needed). Both
backends are held to the same contract.
"""

import asyncio
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from diskcache import Cache
from fakeredis import FakeAsyncRedis, FakeServer
from redis.asyncio.client import Pipeline

from script.backend.exceptions import CacheConnectionError, CacheOperationError
from script.backend.repository.cache import manage as manage_module
from script.backend.repository.cache.manage import CacheManager
from script.backend.repository.cache.operations.local import LocalOperations
from script.backend.repository.cache.operations.redis import DEFAULT_TTL, MAX_RETRIES, RedisOperations
from script.backend.repository.manage import DatabaseManager


class OperationsContract:
    """Behaviour shared by LocalOperations and RedisOperations."""

    ops: LocalOperations | RedisOperations

    async def set_raw(self, key: str) -> None:
        """Create a key without any ttl, bypassing the operations."""
        raise NotImplementedError

    async def all_keys(self) -> list[str]:
        raise NotImplementedError

    # ----- keys -----

    async def test_set_and_get(self) -> None:
        self.assertTrue(await self.ops.set_key("k", "v"))
        self.assertEqual(await self.ops.get_key("k"), "v")

    async def test_get_missing_is_none(self) -> None:
        self.assertIsNone(await self.ops.get_key("missing"))

    async def test_values_are_stored_as_strings(self) -> None:
        await self.ops.set_key("n", 42)
        await self.ops.set_key("f", 1.5)

        self.assertEqual(await self.ops.get_key("n"), "42")
        self.assertEqual(await self.ops.get_key("f"), "1.5")

    async def test_set_overwrites(self) -> None:
        await self.ops.set_key("k", "one")
        await self.ops.set_key("k", "two")

        self.assertEqual(await self.ops.get_key("k"), "two")

    async def test_delete_counts_only_existing_keys(self) -> None:
        await self.ops.set_key("a", "1")
        await self.ops.set_key("b", "1")

        self.assertEqual(await self.ops.delete_keys("a", "b", "missing"), 2)
        self.assertIsNone(await self.ops.get_key("a"))
        self.assertEqual(await self.ops.delete_keys("a"), 0)

    async def test_exists(self) -> None:
        await self.ops.set_key("k", "v")

        self.assertTrue(await self.ops.key_exists("k"))
        self.assertFalse(await self.ops.key_exists("missing"))

    async def test_ttl_codes(self) -> None:
        await self.set_raw("forever")
        await self.ops.set_key("timed", "v", ex=60)

        self.assertEqual(await self.ops.key_ttl("missing"), -2)
        self.assertEqual(await self.ops.key_ttl("forever"), -1)
        self.assertTrue(0 < await self.ops.key_ttl("timed") <= 60)

    # ----- default ttl -----

    async def test_set_key_without_ex_uses_the_default_ttl(self) -> None:
        await self.ops.set_key("k", "v")

        self.assertTrue(0 < await self.ops.key_ttl("k") <= DEFAULT_TTL)
        self.assertGreater(await self.ops.key_ttl("k"), DEFAULT_TTL - 5)

    async def test_explicit_ex_wins_over_the_default(self) -> None:
        await self.ops.set_key("k", "v", ex=500)

        self.assertGreater(await self.ops.key_ttl("k"), DEFAULT_TTL)

    async def test_every_write_gives_a_new_key_the_default_ttl(self) -> None:
        writes = {
            "incr": lambda k: self.ops.incr(k),
            "decr": lambda k: self.ops.decr(k),
            "incr_limited": lambda k: self.ops.incr_limited(k, 5),
            "compare_and_set": lambda k: self.ops.compare_and_set(k, None, "1"),
            "hset": lambda k: self.ops.hset(k, {"a": 1}),
            "hincr": lambda k: self.ops.hincr(k, "a"),
            "lpush": lambda k: self.ops.lpush(k, "1"),
            "rpush": lambda k: self.ops.rpush(k, "1"),
            "sadd": lambda k: self.ops.sadd(k, "a"),
        }
        for name, write in writes.items():
            with self.subTest(operation=name):
                await write(f"new:{name}")
                ttl = await self.ops.key_ttl(f"new:{name}")
                self.assertTrue(DEFAULT_TTL - 5 < ttl <= DEFAULT_TTL, ttl)

    async def test_default_ttl_does_not_extend_an_existing_one(self) -> None:
        writes = {
            "incr": lambda k: self.ops.incr(k),
            "decr": lambda k: self.ops.decr(k),
            "incr_limited": lambda k: self.ops.incr_limited(k, 50),
            "hset": lambda k: self.ops.hset(k, {"b": 2}),
            "hincr": lambda k: self.ops.hincr(k, "a"),
            "lpush": lambda k: self.ops.lpush(k, "2"),
            "rpush": lambda k: self.ops.rpush(k, "2"),
            "sadd": lambda k: self.ops.sadd(k, "b"),
        }
        seeds = {
            "incr": lambda k: self.ops.incr(k, ex=30), "decr": lambda k: self.ops.decr(k, ex=30),
            "incr_limited": lambda k: self.ops.incr_limited(k, 50, ex=30),
            "hset": lambda k: self.ops.hset(k, {"a": 1}, ex=30), "hincr": lambda k: self.ops.hset(k, {"a": 1}, ex=30),
            "lpush": lambda k: self.ops.lpush(k, "1", ex=30), "rpush": lambda k: self.ops.rpush(k, "1", ex=30),
            "sadd": lambda k: self.ops.sadd(k, "a", ex=30),
        }
        for name, write in writes.items():
            with self.subTest(operation=name):
                await seeds[name](f"old:{name}")
                await write(f"old:{name}")
                self.assertTrue(0 < await self.ops.key_ttl(f"old:{name}") <= 30)

    async def test_explicit_ex_replaces_an_existing_ttl(self) -> None:
        await self.ops.incr("c", ex=30)
        await self.ops.incr("c", ex=500)

        self.assertGreater(await self.ops.key_ttl("c"), DEFAULT_TTL)

    async def test_nothing_is_stored_without_a_ttl(self) -> None:
        await self.ops.set_key("a", "1")
        await self.ops.incr("b")
        await self.ops.hset("c", {"x": 1})
        await self.ops.hincr("c", "y")
        await self.ops.rpush("d", "1", "2")
        await self.ops.lpush("d", "0")
        await self.ops.sadd("e", "m")
        await self.ops.incr_limited("f", 3)
        await self.ops.compare_and_set("g", None, "1")
        await self.ops.hdel("c", "x")
        await self.ops.lpop("d")
        await self.ops.srem("e", "zz")

        keys = await self.all_keys()

        self.assertEqual(len(keys), 7)
        for key in keys:
            with self.subTest(key=key):
                self.assertTrue(0 < await self.ops.key_ttl(key) <= DEFAULT_TTL)

    async def test_expire_key(self) -> None:
        await self.ops.set_key("k", "v")

        self.assertTrue(await self.ops.expire_key("k", 30))
        self.assertTrue(0 < await self.ops.key_ttl("k") <= 30)
        self.assertFalse(await self.ops.expire_key("missing", 30))

    async def test_key_really_expires(self) -> None:
        await self.ops.set_key("k", "v", ex=1)
        await asyncio.sleep(1.3)

        self.assertIsNone(await self.ops.get_key("k"))
        self.assertFalse(await self.ops.key_exists("k"))
        self.assertEqual(await self.ops.key_ttl("k"), -2)

    # ----- counters -----

    async def test_incr_starts_at_zero(self) -> None:
        self.assertEqual(await self.ops.incr("c"), 1)
        self.assertEqual(await self.ops.incr("c"), 2)
        self.assertEqual(await self.ops.get_key("c"), "2")

    async def test_incr_with_amount_and_decr(self) -> None:
        self.assertEqual(await self.ops.incr("c", 10), 10)
        self.assertEqual(await self.ops.decr("c", 3), 7)
        self.assertEqual(await self.ops.decr("c"), 6)
        self.assertEqual(await self.ops.decr("fresh"), -1)

    async def test_incr_sets_ttl_and_keeps_it(self) -> None:
        await self.ops.incr("c", ex=100)
        self.assertTrue(0 < await self.ops.key_ttl("c") <= 100)

        await self.ops.incr("c")
        self.assertTrue(0 < await self.ops.key_ttl("c") <= 100)

    async def test_incr_on_non_number_raises(self) -> None:
        await self.ops.set_key("k", "text")

        with self.assertRaises(CacheOperationError) as context:
            await self.ops.incr("k")

        self.assertEqual(context.exception.operation, "incr")
        self.assertIsNotNone(context.exception.__cause__)

    async def test_incr_limited(self) -> None:
        results = [await self.ops.incr_limited("rate", 3) for _ in range(5)]

        self.assertEqual(results, [1, 2, 3, None, None])
        self.assertEqual(await self.ops.get_key("rate"), "3")

    async def test_incr_limited_sets_ttl_on_first_hit_only(self) -> None:
        await self.ops.incr_limited("rate", 5, ex=100)
        first_ttl = await self.ops.key_ttl("rate")
        await self.ops.incr_limited("rate", 5, ex=5000)

        self.assertTrue(0 < first_ttl <= 100)
        self.assertTrue(0 < await self.ops.key_ttl("rate") <= 100)

    async def test_compare_and_set(self) -> None:
        self.assertTrue(await self.ops.compare_and_set("k", None, "1"))
        self.assertFalse(await self.ops.compare_and_set("k", None, "2"))
        self.assertFalse(await self.ops.compare_and_set("k", "wrong", "2"))
        self.assertTrue(await self.ops.compare_and_set("k", "1", "3", ex=60))
        self.assertEqual(await self.ops.get_key("k"), "3")
        self.assertTrue(0 < await self.ops.key_ttl("k") <= 60)

    # ----- hashes -----

    async def test_hset_counts_new_fields(self) -> None:
        self.assertEqual(await self.ops.hset("h", {"a": 1, "b": "x"}), 2)
        self.assertEqual(await self.ops.hset("h", {"a": 2, "c": 3}), 1)
        self.assertEqual(await self.ops.hgetall("h"), {"a": "2", "b": "x", "c": "3"})

    async def test_hget(self) -> None:
        await self.ops.hset("h", {"a": 1})

        self.assertEqual(await self.ops.hget("h", "a"), "1")
        self.assertIsNone(await self.ops.hget("h", "missing"))
        self.assertIsNone(await self.ops.hget("missing", "a"))

    async def test_hgetall_missing_is_empty(self) -> None:
        self.assertEqual(await self.ops.hgetall("missing"), {})

    async def test_hset_ttl_is_kept_on_later_writes(self) -> None:
        await self.ops.hset("h", {"a": 1}, ex=100)
        await self.ops.hset("h", {"b": 2})

        self.assertTrue(0 < await self.ops.key_ttl("h") <= 100)

    async def test_hdel(self) -> None:
        await self.ops.hset("h", {"a": 1, "b": 2, "c": 3})

        self.assertEqual(await self.ops.hdel("h", "a", "missing"), 1)
        self.assertEqual(await self.ops.hgetall("h"), {"b": "2", "c": "3"})

    async def test_hdel_last_field_removes_the_key(self) -> None:
        await self.ops.hset("h", {"a": 1})

        await self.ops.hdel("h", "a")

        self.assertFalse(await self.ops.key_exists("h"))

    async def test_hincr(self) -> None:
        self.assertEqual(await self.ops.hincr("h", "n"), 1)
        self.assertEqual(await self.ops.hincr("h", "n", 4), 5)
        self.assertEqual(await self.ops.hgetall("h"), {"n": "5"})

    # ----- lists -----

    async def test_push_order(self) -> None:
        self.assertEqual(await self.ops.rpush("l", "1", "2"), 2)
        self.assertEqual(await self.ops.lpush("l", "a", "b"), 4)

        self.assertEqual(await self.ops.lrange("l"), ["b", "a", "1", "2"])

    async def test_lrange_bounds(self) -> None:
        await self.ops.rpush("l", "0", "1", "2", "3")

        self.assertEqual(await self.ops.lrange("l", 1, 2), ["1", "2"])
        self.assertEqual(await self.ops.lrange("l", -2, -1), ["2", "3"])
        self.assertEqual(await self.ops.lrange("l", 0, 0), ["0"])
        self.assertEqual(await self.ops.lrange("l", 2, 100), ["2", "3"])
        self.assertEqual(await self.ops.lrange("missing"), [])

    async def test_lpop(self) -> None:
        await self.ops.rpush("l", "1", "2")

        self.assertEqual(await self.ops.lpop("l"), "1")
        self.assertEqual(await self.ops.lpop("l"), "2")
        self.assertIsNone(await self.ops.lpop("l"))
        self.assertIsNone(await self.ops.lpop("missing"))

    async def test_empty_list_removes_the_key(self) -> None:
        await self.ops.rpush("l", "1")

        await self.ops.lpop("l")

        self.assertFalse(await self.ops.key_exists("l"))

    async def test_push_with_ttl(self) -> None:
        await self.ops.rpush("l", "1", ex=100)

        self.assertTrue(0 < await self.ops.key_ttl("l") <= 100)

    # ----- sets -----

    async def test_sadd_counts_new_members(self) -> None:
        self.assertEqual(await self.ops.sadd("s", "a", "b", "a"), 2)
        self.assertEqual(await self.ops.sadd("s", "b", "c"), 1)
        self.assertEqual(await self.ops.smembers("s"), {"a", "b", "c"})

    async def test_srem_and_sismember(self) -> None:
        await self.ops.sadd("s", "a", "b")

        self.assertTrue(await self.ops.sismember("s", "a"))
        self.assertEqual(await self.ops.srem("s", "a", "missing"), 1)
        self.assertFalse(await self.ops.sismember("s", "a"))
        self.assertFalse(await self.ops.sismember("missing", "a"))

    async def test_smembers_missing_is_empty(self) -> None:
        self.assertEqual(await self.ops.smembers("missing"), set())

    async def test_empty_set_removes_the_key(self) -> None:
        await self.ops.sadd("s", "a")

        await self.ops.srem("s", "a")

        self.assertFalse(await self.ops.key_exists("s"))

    async def test_sadd_with_ttl(self) -> None:
        await self.ops.sadd("s", "a", ex=100)

        self.assertTrue(0 < await self.ops.key_ttl("s") <= 100)

    # ----- wrong type -----

    async def test_wrong_type_raises(self) -> None:
        await self.ops.set_key("text", "value")
        await self.ops.hset("hash", {"a": 1})
        await self.ops.rpush("list", "1")
        await self.ops.sadd("set", "a")

        wrong = [
            self.ops.hset("text", {"a": 1}),
            self.ops.hget("list", "a"),
            self.ops.lpush("hash", "1"),
            self.ops.lrange("set"),
            self.ops.sadd("list", "a"),
            self.ops.smembers("hash"),
            self.ops.get_key("hash"),
            self.ops.incr("hash"),
        ]
        for operation in wrong:
            with self.subTest():
                with self.assertRaises(CacheOperationError):
                    await operation


class LocalOperationsTests(OperationsContract, unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.cache_dir = Path(self.directory.name) / "data" / "cache"
        patcher = patch.object(manage_module, "CACHE_DIR", self.cache_dir)
        patcher.start()
        self.addCleanup(patcher.stop)

        self.manager = DatabaseManager(url=f"sqlite+aiosqlite:///{self.directory.name}/db.sqlite")
        self.ops = self.manager.cache.operations
        self.cache = self.ops.cache
        self.addCleanup(self.cache.close)

    async def set_raw(self, key: str) -> None:
        self.cache.set(key, "v")

    async def all_keys(self) -> list[str]:
        return list(self.cache.iterkeys())

    async def test_manager_gives_a_local_cache_in_data_cache(self) -> None:
        self.assertIsInstance(self.ops, LocalOperations)
        self.assertIsInstance(self.ops.cache, Cache)
        self.assertEqual(Path(self.ops.cache.directory), self.cache_dir)

    async def test_data_is_kept_in_the_sqlite_file(self) -> None:
        await self.ops.set_key("k", "v")
        await self.ops.hset("h", {"a": 1})
        self.cache.close()

        reopened = Cache(str(self.cache_dir))
        self.addCleanup(reopened.close)
        other = LocalOperations(reopened)

        self.assertTrue((self.cache_dir / "cache.db").is_file())
        self.assertEqual(await other.get_key("k"), "v")
        self.assertEqual(await other.hgetall("h"), {"a": "1"})

    async def test_concurrent_incr_loses_nothing(self) -> None:
        await asyncio.gather(*[self.ops.incr("c") for _ in range(50)])

        self.assertEqual(await self.ops.get_key("c"), "50")

    async def test_concurrent_incr_limited_respects_the_limit(self) -> None:
        results = await asyncio.gather(*[self.ops.incr_limited("rate", 10) for _ in range(40)])

        self.assertEqual(len([r for r in results if r is not None]), 10)
        self.assertEqual(await self.ops.get_key("rate"), "10")

    async def test_concurrent_compare_and_set_has_one_winner(self) -> None:
        results = await asyncio.gather(
            *[self.ops.compare_and_set("lock", None, str(i)) for i in range(20)]
        )

        self.assertEqual(results.count(True), 1)

    async def test_concurrent_list_pushes_lose_nothing(self) -> None:
        await asyncio.gather(*[self.ops.rpush("l", str(i)) for i in range(30)])

        self.assertEqual(len(await self.ops.lrange("l")), 30)


class RedisOperationsTests(OperationsContract, unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.server = FakeServer()
        real_redis = manage_module.Redis

        def redis_factory(**kwargs):
            if kwargs["host"] == "unreachable":
                return real_redis(**kwargs | {"host": "127.0.0.1", "port": 1, "socket_connect_timeout": 1})
            return FakeAsyncRedis(server=self.server, decode_responses=True)

        patcher = patch.object(manage_module, "Redis", side_effect=redis_factory)
        patcher.start()
        self.addCleanup(patcher.stop)

        self.manager = DatabaseManager(
            url=f"sqlite+aiosqlite:///{self.directory.name}/db.sqlite",
            redis_host="localhost",
            redis_port=6379,
        )
        self.ops = self.manager.cache.operations
        self.client = self.ops.client
        self.other = FakeAsyncRedis(server=self.server, decode_responses=True)
        self.addAsyncCleanup(self.client.aclose)
        self.addAsyncCleanup(self.other.aclose)

    async def set_raw(self, key: str) -> None:
        await self.client.set(key, "v")

    async def all_keys(self) -> list[str]:
        return list(await self.client.keys("*"))

    async def test_manager_gives_a_redis_cache(self) -> None:
        self.assertIsInstance(self.ops, RedisOperations)
        self.assertIsInstance(self.client, FakeAsyncRedis)

    async def test_every_operation_runs_in_a_transaction_pipeline(self) -> None:
        with patch.object(self.client, "pipeline", wraps=self.client.pipeline) as pipeline:
            await self.ops.set_key("k", "v")
            await self.ops.hgetall("k2")
            await self.ops.incr_limited("r", 3)

        self.assertEqual(pipeline.call_count, 3)
        for call in pipeline.call_args_list:
            self.assertEqual(call.kwargs, {"transaction": True})

    async def test_incr_runs_in_multi_exec(self) -> None:
        await self.ops.incr("c", 5, ex=100)

        self.assertEqual(await self.client.get("c"), "5")
        self.assertTrue(0 < await self.client.ttl("c") <= 100)

    async def test_concurrent_incr_loses_nothing(self) -> None:
        await asyncio.gather(*[self.ops.incr("c") for _ in range(50)])

        self.assertEqual(await self.ops.get_key("c"), "50")

    # ----- WatchError -----

    def interfere(self, key: str, values: list[str | None]):
        """Patch Pipeline.execute so another client changes key just before EXEC."""
        real = Pipeline.execute
        calls = {"count": 0}

        async def racing(pipe, *args, **kwargs):
            index = calls["count"]
            calls["count"] += 1
            value = values[index] if index < len(values) else values[-1]
            if value is not None:
                await self.other.set(key, value)
            return await real(pipe, *args, **kwargs)

        patcher = patch.object(Pipeline, "execute", racing)
        patcher.start()
        self.addCleanup(patcher.stop)
        return calls

    async def test_watch_error_runs_incr_limited_again(self) -> None:
        calls = self.interfere("rate", ["5", None])

        result = await self.ops.incr_limited("rate", 10)

        self.assertEqual(result, 6)
        self.assertEqual(calls["count"], 2)
        self.assertEqual(await self.client.get("rate"), "6")

    async def test_watch_error_compare_and_set_sees_the_new_value(self) -> None:
        await self.client.set("k", "start")
        calls = self.interfere("k", ["changed", None])

        result = await self.ops.compare_and_set("k", "start", "new")

        self.assertFalse(result)
        self.assertEqual(calls["count"], 1)
        self.assertEqual(await self.client.get("k"), "changed")

    async def test_watch_error_retry_can_still_succeed(self) -> None:
        await self.client.set("k", "start")
        calls = self.interfere("k", ["start", None])

        result = await self.ops.compare_and_set("k", "start", "new")

        self.assertTrue(result)
        self.assertEqual(calls["count"], 2)
        self.assertEqual(await self.client.get("k"), "new")

    async def test_watch_error_gives_up_after_max_retries(self) -> None:
        values = [str(i) for i in range(1, 50)]
        calls = self.interfere("rate", values)

        with self.assertRaises(CacheOperationError) as context:
            await self.ops.incr_limited("rate", 1000)

        self.assertEqual(context.exception.operation, "incr limited")
        self.assertEqual(calls["count"], MAX_RETRIES)
        self.assertIsNone(context.exception.__cause__)

    async def test_connection_error_becomes_cache_operation_error(self) -> None:
        manager = DatabaseManager(
            url=f"sqlite+aiosqlite:///{self.directory.name}/db.sqlite",
            redis_host="unreachable",
            redis_port=6379,
        )
        self.addAsyncCleanup(manager.cache.operations.client.aclose)

        with self.assertRaises(CacheOperationError) as context:
            await manager.cache.operations.get_key("k")

        self.assertEqual(context.exception.operation, "get key")
        self.assertIsNotNone(context.exception.__cause__)


class CacheManagerTests(unittest.IsolatedAsyncioTestCase):
    def build(self, host=None, port=None, password=None) -> CacheManager:
        """Get the cache the way the application does: from DatabaseManager."""
        manager = DatabaseManager(
            url=f"sqlite+aiosqlite:///{self.directory.name}/db.sqlite",
            redis_host=host,
            redis_port=port,
            redis_password=password,
        )
        return manager.cache

    async def asyncSetUp(self) -> None:
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.cache_dir = Path(self.directory.name) / "data" / "cache"
        for patcher in (
            patch.object(manage_module, "CACHE_DIR", self.cache_dir),
            patch.object(manage_module, "RETRY_DELAY", 0),
        ):
            patcher.start()
            self.addCleanup(patcher.stop)

    def local(self, *args) -> CacheManager:
        manager = self.build(*args)
        self.addCleanup(manager.operations.cache.close)
        return manager

    async def test_without_host_and_port_uses_local(self) -> None:
        manager = self.local()

        self.assertIsInstance(manager.operations, LocalOperations)

    async def test_local_cache_lives_in_data_cache(self) -> None:
        manager = self.local()
        await manager.operations.set_key("k", "v")

        self.assertTrue(self.cache_dir.is_dir())
        self.assertTrue((self.cache_dir / "cache.db").is_file())

    async def test_host_or_port_alone_still_uses_local(self) -> None:
        for args in (("localhost", None), (None, 6379), (None, None, "secret"), ("localhost", None, "secret")):
            with self.subTest(args=args):
                self.assertIsInstance(self.local(*args).operations, LocalOperations)

    async def test_host_and_port_use_redis(self) -> None:
        with patch.object(manage_module, "Redis") as redis:
            manager = self.build("cache.example.com", 6380, "secret")

        self.assertIsInstance(manager.operations, RedisOperations)
        self.assertIs(manager.operations.client, redis.return_value)
        kwargs = redis.call_args.kwargs
        self.assertEqual(kwargs["host"], "cache.example.com")
        self.assertEqual(kwargs["port"], 6380)
        self.assertEqual(kwargs["password"], "secret")
        self.assertTrue(kwargs["decode_responses"])

    async def test_empty_redis_password_becomes_none(self) -> None:
        with patch.object(manage_module, "Redis") as redis:
            self.build("localhost", 6379, "")
            self.build("localhost", 6379)

        for call in redis.call_args_list:
            self.assertIsNone(call.kwargs["password"])

    async def test_connection_test_passes_with_local_and_leaves_no_key(self) -> None:
        manager = self.local()

        await manager.test_connection()

        self.assertFalse(await manager.operations.key_exists(manage_module.TEST_KEY))

    async def test_connection_test_passes_with_redis(self) -> None:
        fake = FakeAsyncRedis(decode_responses=True)
        self.addAsyncCleanup(fake.aclose)
        with patch.object(manage_module, "Redis", return_value=fake):
            manager = self.build("localhost", 6379)

        await manager.test_connection()

        self.assertFalse(await fake.exists(manage_module.TEST_KEY))

    async def test_connection_test_retries_until_it_works(self) -> None:
        manager = self.local()
        failure = CacheOperationError("set key")
        operations = MagicMock()
        operations.set_key = AsyncMock(side_effect=[failure, failure, True])
        operations.get_key = AsyncMock(return_value="ok")
        operations.delete_keys = AsyncMock(return_value=1)
        manager.operations = operations

        await manager.test_connection()

        self.assertEqual(operations.set_key.await_count, 3)

    async def test_connection_test_gives_up_after_three_attempts(self) -> None:
        manager = self.local()
        operations = MagicMock()
        operations.set_key = AsyncMock(side_effect=CacheOperationError("set key"))
        manager.operations = operations

        with self.assertRaises(CacheConnectionError) as context:
            await manager.test_connection()

        self.assertEqual(context.exception.attempts, 3)
        self.assertEqual(operations.set_key.await_count, 3)

    async def test_connection_test_retries_when_value_does_not_come_back(self) -> None:
        manager = self.local()
        operations = MagicMock()
        operations.set_key = AsyncMock(return_value=True)
        operations.get_key = AsyncMock(return_value=None)
        manager.operations = operations

        with self.assertRaises(CacheConnectionError):
            await manager.test_connection()

        self.assertEqual(operations.get_key.await_count, 3)

    async def test_connection_test_fails_for_an_unreachable_redis(self) -> None:
        manager = self.build("127.0.0.1", 1, "secret")
        self.addAsyncCleanup(manager.operations.client.aclose)

        with self.assertRaises(CacheConnectionError):
            await manager.test_connection()


if __name__ == "__main__":
    unittest.main(verbosity=2, failfast=True)
