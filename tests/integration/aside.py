"""Run: python tests/integration/aside.py

Cache-aside through DatabaseManager().aside, with the real database (data/data.db)
and a real cache, once on the local cache (diskcache, in a temp dir) and once on
Redis (fakeredis). Tables are created before each test and dropped after it.
"""

import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import AsyncMock, patch
from uuid import UUID

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from fakeredis import FakeAsyncRedis, FakeServer

from script.backend.exceptions import CacheOperationError, DatabaseOperationError
from script.backend.repository.aside import base as aside_base
from script.backend.repository.aside.manage import Aside
from script.backend.repository.cache import manage as cache_manage
from script.backend.repository.manage import DatabaseManager

TTL = aside_base.TTL


class AsideContract:
    """Behaviour that must be the same on every cache backend."""

    manager: DatabaseManager

    async def all_keys(self) -> list[str]:
        raise NotImplementedError

    @property
    def aside(self) -> Aside:
        return self.manager.aside

    @property
    def db(self):
        return self.manager.database

    @property
    def ops(self):
        return self.manager.cache.operations

    # ----- fixtures (built through the aside itself) -----

    async def user(self, n: int = 1, **overrides) -> dict:
        data = dict(
            name=f"User {n}", username=f"user{n}", email=f"user{n}@example.com",
            password="hash", age=20 + n, gender="f",
        )
        return await self.aside.create_user(data | overrides)

    async def conversation(self, user: dict) -> dict:
        return await self.aside.create_conversation(dict(user_id=user["user_id"], title="Chat"))

    async def data_source(self, user: dict) -> dict:
        return await self.aside.create_data_source(dict(
            user_id=user["user_id"], name="Sales", file_name="sales.csv",
            file_data=[{"a": 1, "b": "x"}], row_count=1, column_count=2,
        ))

    async def dashboard(self, user: dict, **overrides) -> dict:
        return await self.aside.create_dashboard(dict(user_id=user["user_id"], title="Dash") | overrides)

    async def chart(self, dashboard: dict) -> dict:
        return await self.aside.create_dashboard_chart(dict(
            dashboard_id=dashboard["id"], chart_type="bar", title="Chart", chart_data=[1, 2],
        ))

    @staticmethod
    def key(table: str, field: str, value) -> str:
        return f"{table}:{field}:{str(value).lower() if field in ('email', 'username') else value}"

    async def clear_cache(self) -> None:
        keys = await self.all_keys()
        if keys:
            await self.ops.delete_keys(*keys)
        self.assertEqual(await self.all_keys(), [])

    # ----- create -----

    async def test_create_returns_a_full_record(self) -> None:
        user = await self.user()

        self.assertEqual(user["user_id"], 1)
        self.assertEqual(user["email"], "user1@example.com")
        self.assertIsInstance(user["public_id"], UUID)
        self.assertIsInstance(user["created_at"], datetime)
        self.assertEqual(user["role"], "user")

    async def test_create_writes_the_database(self) -> None:
        user = await self.user()

        stored = await self.db.get_user(user["user_id"])

        self.assertEqual(stored.email, user["email"])
        self.assertEqual(stored.public_id, user["public_id"])

    async def test_create_caches_every_key_with_the_ttl(self) -> None:
        user = await self.user()

        expected = {
            self.key("users", "user_id", user["user_id"]),
            self.key("users", "public_id", user["public_id"]),
            self.key("users", "email", user["email"]),
            self.key("users", "username", user["username"]),
        }
        self.assertEqual(set(await self.all_keys()), expected)
        for key in expected:
            with self.subTest(key=key):
                self.assertTrue(TTL - 5 < await self.ops.key_ttl(key) <= TTL)

    async def test_create_error_propagates_and_caches_nothing(self) -> None:
        await self.user(1, email="same@example.com")
        keys_before = set(await self.all_keys())

        with self.assertRaises(DatabaseOperationError):
            await self.user(2, email="SAME@example.com")

        self.assertEqual(set(await self.all_keys()), keys_before)

    # ----- get -----

    async def test_get_hit_does_not_touch_the_database(self) -> None:
        user = await self.user()

        with patch.object(self.db, "get_user", wraps=self.db.get_user) as read:
            found = await self.aside.get_user(user["user_id"])

        read.assert_not_awaited()
        self.assertEqual(found, user)

    async def test_get_miss_reads_the_database_and_caches(self) -> None:
        user = await self.user()
        await self.clear_cache()

        with patch.object(self.db, "get_user", wraps=self.db.get_user) as read:
            found = await self.aside.get_user(user["user_id"])

        read.assert_awaited_once_with(user["user_id"])
        self.assertEqual(found, user)
        self.assertEqual(len(await self.all_keys()), 4)
        self.assertTrue(TTL - 5 < await self.ops.key_ttl(self.key("users", "user_id", 1)) <= TTL)

    async def test_second_get_after_a_miss_is_a_hit(self) -> None:
        user = await self.user()
        await self.clear_cache()
        await self.aside.get_user(user["user_id"])

        with patch.object(self.db, "get_user", wraps=self.db.get_user) as read:
            await self.aside.get_user(user["user_id"])

        read.assert_not_awaited()

    async def test_get_missing_is_none_and_is_not_cached(self) -> None:
        self.assertIsNone(await self.aside.get_user(999))
        self.assertEqual(await self.all_keys(), [])

    async def test_cached_and_database_records_are_identical(self) -> None:
        source = await self.data_source(await self.user())
        from_cache = await self.aside.get_data_source(source["id"])
        await self.clear_cache()
        from_database = await self.aside.get_data_source(source["id"])

        self.assertEqual(from_cache, from_database)
        self.assertEqual(from_cache["file_data"], [{"a": 1, "b": "x"}])
        self.assertIsInstance(from_cache["created_at"], datetime)
        self.assertIsNone(from_cache["sql_query"])

    async def test_ttl_expiry_sends_the_read_back_to_the_database(self) -> None:
        with patch.object(aside_base, "TTL", 1):
            user = await self.user()
        await self._sleep(1.3)

        with patch.object(self.db, "get_user", wraps=self.db.get_user) as read:
            found = await self.aside.get_user(user["user_id"])

        read.assert_awaited_once()
        self.assertEqual(found["email"], user["email"])

    @staticmethod
    async def _sleep(seconds: float) -> None:
        import asyncio
        await asyncio.sleep(seconds)

    # ----- alternative keys -----

    async def test_get_by_email_username_and_public_id(self) -> None:
        user = await self.user(1, email="Mixed@Example.com", username="Ana")

        with patch.object(self.db, "get_user_by_email", wraps=self.db.get_user_by_email) as read:
            by_email = await self.aside.get_user_by_email("MIXED@example.com")
        read.assert_not_awaited()

        self.assertEqual(by_email["user_id"], user["user_id"])
        self.assertEqual((await self.aside.get_user_by_username("ANA"))["user_id"], user["user_id"])
        self.assertEqual((await self.aside.get_user_by_public_id(user["public_id"]))["user_id"], user["user_id"])

    async def test_get_by_alternative_key_miss_reads_the_database_and_caches_all(self) -> None:
        user = await self.user()
        await self.clear_cache()

        with patch.object(self.db, "get_user_by_email", wraps=self.db.get_user_by_email) as read:
            found = await self.aside.get_user_by_email("USER1@example.com")

        read.assert_awaited_once()
        self.assertEqual(found, user)
        self.assertEqual(len(await self.all_keys()), 4)

    async def test_get_by_alternative_key_missing_is_none(self) -> None:
        self.assertIsNone(await self.aside.get_user_by_email("nobody@example.com"))
        self.assertIsNone(await self.aside.get_user_by_username("nobody"))
        self.assertIsNone(await self.aside.get_user_by_public_id(UUID(int=1)))
        self.assertEqual(await self.all_keys(), [])

    async def test_dashboard_by_public_id_and_chart_settings_by_chart(self) -> None:
        dashboard = await self.dashboard(await self.user())
        chart = await self.chart(dashboard)
        settings = await self.aside.create_dashboard_chart_settings(
            dict(dashboard_id=dashboard["id"], chart_id=chart["id"], pie_colors=["#fff"])
        )
        await self.clear_cache()

        by_public = await self.aside.get_dashboard_by_public_id(dashboard["public_id"])
        by_chart = await self.aside.get_dashboard_chart_settings_by_chart(chart["id"])

        self.assertEqual(by_public["id"], dashboard["id"])
        self.assertEqual(by_chart["id"], settings["id"])
        self.assertEqual(by_chart["pie_colors"], ["#fff"])

    async def test_settings_without_chart_cache_only_the_primary_key(self) -> None:
        dashboard = await self.dashboard(await self.user())
        await self.clear_cache()

        settings = await self.aside.create_dashboard_chart_settings(dict(dashboard_id=dashboard["id"]))

        self.assertIsNone(settings["chart_id"])
        self.assertEqual(await self.all_keys(), [f"dashboard_chart_settings:id:{settings['id']}"])

    # ----- update -----

    async def test_update_changes_the_database_and_drops_the_cache(self) -> None:
        user = await self.user()
        self.assertEqual(len(await self.all_keys()), 4)

        updated = await self.aside.update_user(user["user_id"], {"name": "New"})

        self.assertEqual(updated["name"], "New")
        self.assertEqual((await self.db.get_user(user["user_id"])).name, "New")
        self.assertEqual(await self.all_keys(), [])

    async def test_get_after_update_returns_fresh_data(self) -> None:
        user = await self.user()
        await self.aside.update_user(user["user_id"], {"name": "New", "auth2": True})

        found = await self.aside.get_user(user["user_id"])

        self.assertEqual((found["name"], found["auth2"]), ("New", True))
        self.assertEqual(len(await self.all_keys()), 4)

    async def test_update_drops_the_old_and_the_new_alternative_keys(self) -> None:
        user = await self.user(email="old@example.com")
        await self.aside.get_user_by_email("old@example.com")

        await self.aside.update_user(user["user_id"], {"email": "new@example.com"})

        self.assertIsNone(await self.aside.get_user_by_email("old@example.com"))
        self.assertEqual((await self.aside.get_user_by_email("new@example.com"))["user_id"], user["user_id"])

    async def test_update_missing_is_none(self) -> None:
        self.assertIsNone(await self.aside.update_user(999, {"name": "x"}))

    async def test_update_error_propagates_and_keeps_the_cache(self) -> None:
        user = await self.user()

        with self.assertRaises(DatabaseOperationError):
            await self.aside.update_user(user["user_id"], {"wrong": 1})

        self.assertEqual(len(await self.all_keys()), 4)
        self.assertEqual((await self.aside.get_user(user["user_id"]))["name"], user["name"])

    async def test_update_of_one_table_leaves_the_others_cached(self) -> None:
        user = await self.user()
        conversation = await self.conversation(user)

        await self.aside.update_conversation(conversation["id"], {"title": "Renamed"})

        self.assertFalse(await self.ops.key_exists(f"conversations:id:{conversation['id']}"))
        self.assertTrue(await self.ops.key_exists(self.key("users", "user_id", user["user_id"])))

    # ----- delete -----

    async def test_delete_removes_the_row_and_the_cache(self) -> None:
        user = await self.user()

        self.assertTrue(await self.aside.delete_user(user["user_id"]))

        self.assertIsNone(await self.db.get_user(user["user_id"]))
        self.assertEqual(await self.all_keys(), [])
        self.assertIsNone(await self.aside.get_user(user["user_id"]))
        self.assertIsNone(await self.aside.get_user_by_email(user["email"]))

    async def test_delete_missing_is_false(self) -> None:
        user = await self.user()
        await self.aside.delete_user(user["user_id"])

        self.assertFalse(await self.aside.delete_user(user["user_id"]))
        self.assertFalse(await self.aside.delete_user(999))

    async def test_delete_with_a_cold_cache_still_works(self) -> None:
        user = await self.user()
        await self.clear_cache()

        self.assertTrue(await self.aside.delete_user(user["user_id"]))
        self.assertIsNone(await self.aside.get_user(user["user_id"]))

    # ----- the cache is down -----

    async def test_everything_still_works_when_the_cache_is_down(self) -> None:
        failure = AsyncMock(side_effect=CacheOperationError("down"))
        with patch.object(self.ops, "get_key", failure), patch.object(
            self.ops, "set_key", failure
        ), patch.object(self.ops, "delete_keys", failure):
            user = await self.user()
            self.assertEqual((await self.aside.get_user(user["user_id"]))["email"], user["email"])
            self.assertEqual((await self.aside.get_user_by_email(user["email"]))["user_id"], user["user_id"])
            self.assertEqual((await self.aside.update_user(user["user_id"], {"name": "New"}))["name"], "New")
            self.assertTrue(await self.aside.delete_user(user["user_id"]))
            self.assertIsNone(await self.aside.get_user(user["user_id"]))

    async def test_database_errors_still_propagate_when_the_cache_is_down(self) -> None:
        failure = AsyncMock(side_effect=CacheOperationError("down"))
        await self.user(1, email="same@example.com")

        with patch.object(self.ops, "set_key", failure), patch.object(self.ops, "get_key", failure):
            with self.assertRaises(DatabaseOperationError):
                await self.user(2, email="same@example.com")

    # ----- every table -----

    async def table_cases(self):
        """(entity, table, pk, record, update data or None) for every table, built through the aside."""
        owner = await self.user(1)
        guest = await self.user(2)
        conversation = await self.conversation(owner)
        dashboard = await self.dashboard(owner)
        # children first: deleting a conversation or a dashboard also removes the rows that hang from it
        return [
            ("user", "users", "user_id", await self.user(3), {"name": "Renamed"}),
            ("validation", "validation", "validation_id",
             await self.aside.create_validation(dict(user_id=owner["user_id"], number="123456")), None),
            ("validation_account", "validation_account", "validation_id",
             await self.aside.create_validation_account(dict(email="z@example.com", number="123456")),
             {"used": True}),
            ("collaboration_notification", "collaboration_notifications", "id",
             await self.aside.create_collaboration_notification(dict(
                 user_id=owner["user_id"], message="hi", notification_type="invite")),
             {"is_read": True}),
            ("dashboard_collaboration", "dashboard_collaborations", "id",
             await self.aside.create_dashboard_collaboration(dict(
                 dashboard_id=dashboard["id"], owner_user_id=owner["user_id"],
                 collaborator_user_id=guest["user_id"], permission="read")),
             {"permission": "edit"}),
            ("dashboard_chart_settings", "dashboard_chart_settings", "id",
             await self.aside.create_dashboard_chart_settings(dict(dashboard_id=dashboard["id"])),
             {"chart_color": "#000000"}),
            ("dashboard_chart", "dashboard_charts", "id", await self.chart(dashboard), {"title": "Renamed"}),
            ("message", "messages", "id",
             await self.aside.create_message(dict(conversation_id=conversation["id"], role="user", content="hi")), None),
            ("data_source", "data_sources", "id", await self.data_source(owner), {"name": "Renamed"}),
            ("conversation", "conversations", "id", conversation, {"title": "Renamed"}),
            ("dashboard", "dashboards", "id", dashboard, {"title": "Renamed"}),
        ]

    async def test_create_get_update_delete_on_every_table(self) -> None:
        for entity, table, pk, record, update_data in await self.table_cases():
            with self.subTest(table=table):
                get = getattr(self.aside, f"get_{entity}")
                key = f"{table}:{pk}:{record[pk]}"

                self.assertTrue(await self.ops.key_exists(key), "create did not cache")
                self.assertTrue(TTL - 5 < await self.ops.key_ttl(key) <= TTL)
                self.assertEqual(await get(record[pk]), record)

                await self.ops.delete_keys(key)
                self.assertEqual(await get(record[pk]), record)
                self.assertTrue(await self.ops.key_exists(key), "miss did not cache")

                if update_data is not None:
                    updated = await getattr(self.aside, f"update_{entity}")(record[pk], update_data)
                    field = next(iter(update_data))
                    self.assertEqual(updated[field], update_data[field])
                    self.assertFalse(await self.ops.key_exists(key), "update did not drop the cache")
                    self.assertEqual((await get(record[pk]))[field], update_data[field])
                    self.assertIsNone(await getattr(self.aside, f"update_{entity}")(999999, update_data))

                self.assertTrue(await getattr(self.aside, f"delete_{entity}")(record[pk]))
                self.assertFalse(await self.ops.key_exists(key), "delete did not drop the cache")
                self.assertIsNone(await get(record[pk]))
                self.assertFalse(await getattr(self.aside, f"delete_{entity}")(record[pk]))

    # ----- lists, share links and the other helpers -----

    async def test_lists_return_the_rows_of_their_parent(self) -> None:
        owner, guest, other = await self.user(1), await self.user(2), await self.user(3)
        conversation = await self.conversation(owner)
        dashboard = await self.dashboard(owner)
        chart = await self.chart(dashboard)
        message = await self.aside.create_message(dict(conversation_id=conversation["id"], role="user", content="hi"))
        source = await self.data_source(owner)
        settings = await self.aside.create_dashboard_chart_settings(dict(dashboard_id=dashboard["id"], chart_id=chart["id"]))
        collaboration = await self.aside.create_dashboard_collaboration(dict(
            dashboard_id=dashboard["id"], owner_user_id=owner["user_id"],
            collaborator_user_id=guest["user_id"], permission="read"))
        notification = await self.aside.create_collaboration_notification(dict(
            user_id=owner["user_id"], message="hi", notification_type="invite"))
        await self.conversation(other)
        await self.dashboard(other)

        def ids(items: list[dict]) -> list[int]:
            return [item["id"] for item in items]

        aside = self.aside
        self.assertEqual(ids(await aside.list_conversations_by_user(owner["user_id"])), [conversation["id"]])
        self.assertEqual(ids(await aside.list_dashboards_by_user(owner["user_id"])), [dashboard["id"]])
        self.assertEqual(ids(await aside.list_data_sources_by_user(owner["user_id"])), [source["id"]])
        self.assertEqual(ids(await aside.list_messages_by_conversation(conversation["id"])), [message["id"]])
        self.assertEqual(ids(await aside.list_dashboard_charts_by_dashboard(dashboard["id"])), [chart["id"]])
        self.assertEqual(ids(await aside.list_dashboard_chart_settings_by_dashboard(dashboard["id"])), [settings["id"]])
        self.assertEqual(ids(await aside.list_dashboard_collaborations_by_dashboard(dashboard["id"])), [collaboration["id"]])
        self.assertEqual(ids(await aside.list_dashboard_collaborations_by_owner(owner["user_id"])), [collaboration["id"]])
        self.assertEqual(ids(await aside.list_dashboard_collaborations_by_collaborator(guest["user_id"])), [collaboration["id"]])
        self.assertEqual(ids(await aside.list_collaboration_notifications_by_user(owner["user_id"])), [notification["id"]])

        self.assertEqual(await aside.list_dashboards_by_user(guest["user_id"]), [])
        self.assertEqual(await aside.list_dashboard_collaborations_by_collaborator(owner["user_id"]), [])
        self.assertEqual(await aside.list_messages_by_conversation(999999), [])

    async def test_lists_respect_limit_and_offset(self) -> None:
        owner = await self.user()
        for _ in range(3):
            await self.dashboard(owner)

        first = await self.aside.list_dashboards_by_user(owner["user_id"], limit=2)
        rest = await self.aside.list_dashboards_by_user(owner["user_id"], limit=2, offset=2)

        self.assertEqual((len(first), len(rest)), (2, 1))
        self.assertEqual(len({item["id"] for item in first + rest}), 3)

    async def test_the_default_chart_settings_are_the_ones_without_a_chart(self) -> None:
        owner = await self.user()
        dashboard = await self.dashboard(owner)
        chart = await self.chart(dashboard)
        await self.aside.create_dashboard_chart_settings(dict(dashboard_id=dashboard["id"], chart_id=chart["id"]))
        self.assertIsNone(await self.aside.get_default_dashboard_chart_settings(dashboard["id"]))

        default = await self.aside.create_dashboard_chart_settings(dict(dashboard_id=dashboard["id"]))

        found = await self.aside.get_default_dashboard_chart_settings(dashboard["id"])
        self.assertEqual(found["id"], default["id"])
        self.assertIsNone(found["chart_id"])

    async def test_mark_all_notifications_read_drops_the_cached_copies(self) -> None:
        owner, other = await self.user(1), await self.user(2)
        mine = [
            await self.aside.create_collaboration_notification(dict(user_id=owner["user_id"], message=str(n), notification_type="invite"))
            for n in range(2)
        ]
        theirs = await self.aside.create_collaboration_notification(dict(user_id=other["user_id"], message="x", notification_type="invite"))

        self.assertEqual(await self.aside.mark_all_collaboration_notifications_read(owner["user_id"]), 2)
        self.assertEqual(await self.aside.mark_all_collaboration_notifications_read(owner["user_id"]), 0)

        for item in mine:
            self.assertTrue((await self.aside.get_collaboration_notification(item["id"]))["is_read"])
        self.assertFalse((await self.aside.get_collaboration_notification(theirs["id"]))["is_read"])

    async def test_share_links(self) -> None:
        owner = await self.user()
        dashboard = await self.dashboard(owner)
        data = dict(dashboard_id=dashboard["id"], owner_user_id=owner["user_id"], token="tok-123", permission="read")

        link = await self.aside.create_dashboard_share_link(data)

        self.assertEqual(link["uses"], 0)
        key = self.key("dashboard_share_links", "id", link["id"])
        self.assertTrue(await self.ops.key_exists(key))
        self.assertEqual(await self.aside.get_dashboard_share_link(link["id"]), link)
        self.assertEqual((await self.aside.get_dashboard_share_link_by_token("tok-123"))["id"], link["id"])
        self.assertIsNone(await self.aside.get_dashboard_share_link_by_token("nope"))
        self.assertEqual(
            [item["id"] for item in await self.aside.list_dashboard_share_links_by_dashboard(dashboard["id"])], [link["id"]]
        )

        await self.aside.count_dashboard_share_link_use(link)
        await self.aside.count_dashboard_share_link_use(link)

        self.assertFalse(await self.ops.key_exists(key), "counting a use did not drop the old copy")
        self.assertEqual((await self.aside.get_dashboard_share_link(link["id"]))["uses"], 2)
        self.assertEqual((await self.aside.get_dashboard_share_link_by_token("tok-123"))["uses"], 2)

        self.assertTrue(await self.aside.delete_dashboard_share_link(link["id"]))
        self.assertIsNone(await self.aside.get_dashboard_share_link(link["id"]))
        self.assertIsNone(await self.aside.get_dashboard_share_link_by_token("tok-123"))
        self.assertFalse(await self.aside.delete_dashboard_share_link(link["id"]))

    async def test_every_cached_key_has_a_ttl(self) -> None:
        await self.table_cases()

        keys = await self.all_keys()

        self.assertGreater(len(keys), 11)
        for key in keys:
            with self.subTest(key=key):
                self.assertTrue(0 < await self.ops.key_ttl(key) <= TTL)

    async def test_tables_do_not_share_keys(self) -> None:
        user = await self.user()
        conversation = await self.conversation(user)

        self.assertEqual(user["user_id"], conversation["id"])
        self.assertEqual((await self.aside.get_user(1))["username"], "user1")
        self.assertEqual((await self.aside.get_conversation(1))["title"], "Chat")


class LocalAsideTests(AsideContract, unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        patcher = patch.object(cache_manage, "CACHE_DIR", Path(directory.name) / "cache")
        patcher.start()
        self.addCleanup(patcher.stop)

        self.manager = DatabaseManager()
        self.addCleanup(self.manager.cache.operations.cache.close)
        await self.manager.database.get_connection()
        await self.manager.database.drop_tables()
        await self.manager.database.create_tables()

    async def asyncTearDown(self) -> None:
        await self.manager.database.drop_tables()
        await self.manager.database._engine.dispose()

    async def all_keys(self) -> list[str]:
        return sorted(self.ops.cache.iterkeys())


class RedisAsideTests(AsideContract, unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        server = FakeServer()
        patcher = patch.object(
            cache_manage, "Redis", side_effect=lambda **kwargs: FakeAsyncRedis(server=server, decode_responses=True)
        )
        patcher.start()
        self.addCleanup(patcher.stop)

        self.manager = DatabaseManager(redis_host="localhost", redis_port=6379)
        self.addAsyncCleanup(self.manager.cache.operations.client.aclose)
        await self.manager.database.get_connection()
        await self.manager.database.drop_tables()
        await self.manager.database.create_tables()

    async def asyncTearDown(self) -> None:
        await self.manager.database.drop_tables()
        await self.manager.database._engine.dispose()

    async def all_keys(self) -> list[str]:
        return sorted(await self.ops.client.keys("*"))


class AsideCoverageTests(unittest.TestCase):
    def test_every_aside_method_is_exercised_by_these_tests(self) -> None:
        import inspect
        import re

        source = Path(__file__).read_text()
        methods = [
            name for name, function in inspect.getmembers(Aside, inspect.iscoroutinefunction)
            if not name.startswith("_")
        ]
        # create/get/update/delete are reached through getattr(f"get_{entity}") in the table test
        generic = re.compile(r"^(create|get|update|delete)_(.+)$")
        entities = {"user", "validation", "validation_account", "conversation", "message", "data_source",
                    "dashboard", "dashboard_chart", "dashboard_chart_settings",
                    "dashboard_collaboration", "collaboration_notification"}
        missing = []
        for name in methods:
            match = generic.match(name)
            if re.search(rf"\.{name}\(", source) or (match and match.group(2) in entities):
                continue
            missing.append(name)

        self.assertEqual(len(methods), 66)
        self.assertEqual(missing, [])


if __name__ == "__main__":
    unittest.main(verbosity=2, failfast=True)
