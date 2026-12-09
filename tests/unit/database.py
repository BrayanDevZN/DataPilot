"""Run: python tests/unit/database.py

Uses DatabaseManager() with no url, so it runs against data/data.db: the tables
are created before each test and dropped after it. The local cache that the
manager also builds is kept in a temp dir.
"""

import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from script.backend.exceptions import DatabaseOperationError
from script.backend.repository.aside.manage import Aside
from script.backend.repository.cache import manage as cache_manage
from script.backend.repository.cache.manage import CacheManager
from script.backend.repository.database.manage import Database
from script.backend.repository.manage import DatabaseManager


class DatabaseTestCase(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        cache_dir = tempfile.TemporaryDirectory()
        self.addCleanup(cache_dir.cleanup)
        patcher = patch.object(cache_manage, "CACHE_DIR", Path(cache_dir.name) / "cache")
        patcher.start()
        self.addCleanup(patcher.stop)

        self.manager = DatabaseManager()
        self.addCleanup(self.manager.cache.operations.cache.close)
        self.db = self.manager.database
        await self.db.get_connection()
        await self.db.drop_tables()
        await self.db.create_tables()

    async def asyncTearDown(self) -> None:
        await self.db.drop_tables()
        await self.db._engine.dispose()

    async def make_user(self, n: int = 1, **overrides):
        data = dict(
            name=f"User {n}", username=f"user{n}", email=f"user{n}@example.com",
            password="hash", age=20 + n, gender="f",
        )
        return await self.db.create_user(data | overrides)

    async def make_conversation(self, user):
        return await self.db.create_conversation(dict(user_id=user.user_id, title="Chat"))

    async def make_data_source(self, user):
        return await self.db.create_data_source(dict(
            user_id=user.user_id, name="Sales", file_name="sales.csv",
            file_data=[{"a": 1}], row_count=1, column_count=1,
        ))

    async def make_dashboard(self, user, **overrides):
        return await self.db.create_dashboard(dict(user_id=user.user_id, title="Dash") | overrides)

    async def make_chart(self, dashboard):
        return await self.db.create_dashboard_chart(dict(
            dashboard_id=dashboard.id, chart_type="bar", title="Chart", chart_data=[1, 2],
        ))

    async def make_collaboration(self, dashboard, owner, collaborator, **overrides):
        return await self.db.create_dashboard_collaboration(dict(
            dashboard_id=dashboard.id, owner_user_id=owner.user_id,
            collaborator_user_id=collaborator.user_id, permission="read",
        ) | overrides)

    async def make_notification(self, user, **overrides):
        return await self.db.create_collaboration_notification(dict(
            user_id=user.user_id, message="hi", notification_type="invite",
        ) | overrides)


class ManagerTests(DatabaseTestCase):
    async def test_manager_builds_the_three_instances(self) -> None:
        self.assertIsInstance(self.manager.database, Database)
        self.assertIsInstance(self.manager.cache, CacheManager)
        self.assertIsInstance(self.manager.aside, Aside)

    async def test_aside_uses_the_same_instances(self) -> None:
        self.assertIs(self.manager.aside.database, self.manager.database)
        self.assertIs(self.manager.aside.cache, self.manager.cache)

    async def test_no_url_means_the_local_sqlite_in_data(self) -> None:
        self.assertTrue(self.manager.database._url.startswith("sqlite+aiosqlite:///"))
        self.assertTrue(self.manager.database._url.endswith("data/data.db"))


class ConnectionTests(DatabaseTestCase):
    async def test_tables_are_created_and_dropped(self) -> None:
        await self.make_user()
        await self.db.drop_tables()

        with self.assertRaises(DatabaseOperationError):
            await self.db.get_user(1)

        await self.db.create_tables()
        self.assertIsNone(await self.db.get_user(1))

    async def test_create_tables_twice_is_safe(self) -> None:
        await self.db.create_tables()


class UserTests(DatabaseTestCase):
    async def test_create_fills_defaults(self) -> None:
        user = await self.make_user()

        self.assertEqual(user.user_id, 1)
        self.assertIsNotNone(user.public_id)
        self.assertIsNotNone(user.created_at)
        self.assertEqual(user.role, "user")
        self.assertFalse(user.status)
        self.assertFalse(user.auth2)

    async def test_get(self) -> None:
        user = await self.make_user()

        self.assertEqual((await self.db.get_user(user.user_id)).email, user.email)
        self.assertIsNone(await self.db.get_user(999))

    async def test_get_by_public_id(self) -> None:
        user = await self.make_user()

        found = await self.db.get_user_by_public_id(user.public_id)

        self.assertEqual(found.user_id, user.user_id)

    async def test_get_by_email_ignores_case(self) -> None:
        user = await self.make_user(email="Mixed@Example.com")

        found = await self.db.get_user_by_email("mixed@example.COM")

        self.assertEqual(found.user_id, user.user_id)
        self.assertIsNone(await self.db.get_user_by_email("none@example.com"))

    async def test_get_by_username_ignores_case(self) -> None:
        user = await self.make_user(username="Ana")

        found = await self.db.get_user_by_username("aNA")

        self.assertEqual(found.user_id, user.user_id)
        self.assertIsNone(await self.db.get_user_by_username("nobody"))

    async def test_update(self) -> None:
        user = await self.make_user()

        updated = await self.db.update_user(user.user_id, {"name": "New", "auth2": True})

        self.assertEqual(updated.name, "New")
        self.assertTrue(updated.auth2)
        self.assertEqual((await self.db.get_user(user.user_id)).name, "New")
        self.assertIsNone(await self.db.update_user(999, {"name": "x"}))

    async def test_delete(self) -> None:
        user = await self.make_user()

        self.assertTrue(await self.db.delete_user(user.user_id))
        self.assertIsNone(await self.db.get_user(user.user_id))
        self.assertFalse(await self.db.delete_user(user.user_id))

    async def test_duplicate_email_raises(self) -> None:
        await self.make_user(1, email="same@example.com")

        with self.assertRaises(DatabaseOperationError) as context:
            await self.make_user(2, email="SAME@example.com")

        self.assertEqual(context.exception.operation, "create user")
        self.assertIsNotNone(context.exception.__cause__)

    async def test_duplicate_username_raises(self) -> None:
        await self.make_user(1, username="same")

        with self.assertRaises(DatabaseOperationError):
            await self.make_user(2, username="SAME")

    async def test_unknown_field_raises(self) -> None:
        with self.assertRaises(DatabaseOperationError):
            await self.db.create_user({"wrong": 1})

    async def test_unknown_column_on_update_raises(self) -> None:
        user = await self.make_user()

        with self.assertRaises(DatabaseOperationError):
            await self.db.update_user(user.user_id, {"wrong": 1})


class ValidationTests(DatabaseTestCase):
    async def test_create_and_get(self) -> None:
        user = await self.make_user()

        validation = await self.db.create_validation(dict(user_id=user.user_id, number="123456"))

        self.assertIsNotNone(validation.created_at)
        self.assertEqual((await self.db.get_validation(validation.validation_id)).number, "123456")
        self.assertIsNone(await self.db.get_validation(999))

    async def test_get_last_by_user(self) -> None:
        user = await self.make_user()
        await self.db.create_validation(dict(user_id=user.user_id, number="111111"))
        await self.db.create_validation(dict(user_id=user.user_id, number="222222"))

        last = await self.db.get_last_validation_by_user(user.user_id)

        self.assertEqual(last.number, "222222")
        self.assertIsNone(await self.db.get_last_validation_by_user(999))

    async def test_delete(self) -> None:
        user = await self.make_user()
        validation = await self.db.create_validation(dict(user_id=user.user_id, number="123456"))

        self.assertTrue(await self.db.delete_validation(validation.validation_id))
        self.assertFalse(await self.db.delete_validation(validation.validation_id))

    async def test_delete_by_user(self) -> None:
        user = await self.make_user(1)
        other = await self.make_user(2)
        await self.db.create_validation(dict(user_id=user.user_id, number="111111"))
        await self.db.create_validation(dict(user_id=user.user_id, number="222222"))
        await self.db.create_validation(dict(user_id=other.user_id, number="333333"))

        self.assertEqual(await self.db.delete_validations_by_user(user.user_id), 2)
        self.assertIsNone(await self.db.get_last_validation_by_user(user.user_id))
        self.assertIsNotNone(await self.db.get_last_validation_by_user(other.user_id))
        self.assertEqual(await self.db.delete_validations_by_user(user.user_id), 0)

    async def test_user_is_required(self) -> None:
        with self.assertRaises(DatabaseOperationError):
            await self.db.create_validation(dict(number="123456"))


class ValidationAccountTests(DatabaseTestCase):
    async def test_create_and_get(self) -> None:
        item = await self.db.create_validation_account(dict(email="a@example.com", number="123456"))

        self.assertFalse(item.used)
        self.assertEqual((await self.db.get_validation_account(item.validation_id)).email, "a@example.com")
        self.assertIsNone(await self.db.get_validation_account(999))

    async def test_get_last_by_email_ignores_case(self) -> None:
        await self.db.create_validation_account(dict(email="a@example.com", number="111111"))
        await self.db.create_validation_account(dict(email="A@Example.com", number="222222"))

        last = await self.db.get_last_validation_account_by_email("A@EXAMPLE.COM")

        self.assertEqual(last.number, "222222")
        self.assertIsNone(await self.db.get_last_validation_account_by_email("x@example.com"))

    async def test_update(self) -> None:
        item = await self.db.create_validation_account(dict(email="a@example.com", number="123456"))

        updated = await self.db.update_validation_account(item.validation_id, {"used": True})

        self.assertTrue(updated.used)
        self.assertIsNone(await self.db.update_validation_account(999, {"used": True}))

    async def test_delete(self) -> None:
        item = await self.db.create_validation_account(dict(email="a@example.com", number="123456"))

        self.assertTrue(await self.db.delete_validation_account(item.validation_id))
        self.assertFalse(await self.db.delete_validation_account(item.validation_id))


class ConversationTests(DatabaseTestCase):
    async def test_create_and_get(self) -> None:
        user = await self.make_user()

        conversation = await self.make_conversation(user)

        self.assertEqual(conversation.title, "Chat")
        self.assertIsNotNone(conversation.updated_at)
        self.assertEqual((await self.db.get_conversation(conversation.id)).user_id, user.user_id)
        self.assertIsNone(await self.db.get_conversation(999))

    async def test_list_by_user_with_pagination(self) -> None:
        user = await self.make_user(1)
        other = await self.make_user(2)
        for _ in range(3):
            await self.make_conversation(user)
        await self.make_conversation(other)

        self.assertEqual(len(await self.db.list_conversations_by_user(user.user_id)), 3)
        self.assertEqual(len(await self.db.list_conversations_by_user(user.user_id, limit=2)), 2)
        self.assertEqual(len(await self.db.list_conversations_by_user(user.user_id, limit=2, offset=2)), 1)
        self.assertEqual(await self.db.list_conversations_by_user(999), [])

    async def test_update(self) -> None:
        conversation = await self.make_conversation(await self.make_user())

        updated = await self.db.update_conversation(conversation.id, {"title": "Renamed"})

        self.assertEqual(updated.title, "Renamed")
        self.assertIsNone(await self.db.update_conversation(999, {"title": "x"}))

    async def test_delete(self) -> None:
        conversation = await self.make_conversation(await self.make_user())

        self.assertTrue(await self.db.delete_conversation(conversation.id))
        self.assertFalse(await self.db.delete_conversation(conversation.id))


class MessageTests(DatabaseTestCase):
    async def test_create_and_get(self) -> None:
        conversation = await self.make_conversation(await self.make_user())

        message = await self.db.create_message(
            dict(conversation_id=conversation.id, role="user", content="hello")
        )

        self.assertEqual((await self.db.get_message(message.id)).content, "hello")
        self.assertIsNone(await self.db.get_message(999))

    async def test_list_by_conversation_in_order(self) -> None:
        user = await self.make_user()
        conversation = await self.make_conversation(user)
        other = await self.make_conversation(user)
        for text in ("one", "two", "three"):
            await self.db.create_message(dict(conversation_id=conversation.id, role="user", content=text))
        await self.db.create_message(dict(conversation_id=other.id, role="user", content="other"))

        messages = await self.db.list_messages_by_conversation(conversation.id)

        self.assertEqual([m.content for m in messages], ["one", "two", "three"])
        self.assertEqual(len(await self.db.list_messages_by_conversation(conversation.id, limit=2)), 2)

    async def test_delete(self) -> None:
        conversation = await self.make_conversation(await self.make_user())
        message = await self.db.create_message(
            dict(conversation_id=conversation.id, role="user", content="hello")
        )

        self.assertTrue(await self.db.delete_message(message.id))
        self.assertFalse(await self.db.delete_message(message.id))


class DataSourceTests(DatabaseTestCase):
    async def test_create_and_get(self) -> None:
        source = await self.make_data_source(await self.make_user())

        self.assertEqual(source.source_type, "file")
        self.assertEqual(source.connection_config, {})
        self.assertEqual((await self.db.get_data_source(source.id)).file_data, [{"a": 1}])
        self.assertIsNone(await self.db.get_data_source(999))

    async def test_invalid_source_type_raises(self) -> None:
        user = await self.make_user()

        with self.assertRaises(DatabaseOperationError):
            await self.db.create_data_source(dict(
                user_id=user.user_id, name="n", file_name="f", file_data=[],
                row_count=0, column_count=0, source_type="invalid",
            ))

    async def test_list_by_user(self) -> None:
        user = await self.make_user(1)
        other = await self.make_user(2)
        await self.make_data_source(user)
        await self.make_data_source(user)
        await self.make_data_source(other)

        self.assertEqual(len(await self.db.list_data_sources_by_user(user.user_id)), 2)
        self.assertEqual(len(await self.db.list_data_sources_by_user(user.user_id, limit=1)), 1)

    async def test_update(self) -> None:
        source = await self.make_data_source(await self.make_user())

        updated = await self.db.update_data_source(source.id, {"name": "Renamed", "row_count": 5})

        self.assertEqual((updated.name, updated.row_count), ("Renamed", 5))
        self.assertIsNone(await self.db.update_data_source(999, {"name": "x"}))

    async def test_delete(self) -> None:
        source = await self.make_data_source(await self.make_user())

        self.assertTrue(await self.db.delete_data_source(source.id))
        self.assertFalse(await self.db.delete_data_source(source.id))


class DashboardTests(DatabaseTestCase):
    async def test_create_and_get(self) -> None:
        user = await self.make_user()

        dashboard = await self.make_dashboard(user)

        self.assertIsNotNone(dashboard.public_id)
        self.assertFalse(dashboard.is_outdated)
        self.assertEqual(dashboard.prompt, "")
        self.assertEqual((await self.db.get_dashboard(dashboard.id)).title, "Dash")
        self.assertIsNone(await self.db.get_dashboard(999))

    async def test_with_data_source(self) -> None:
        user = await self.make_user()
        source = await self.make_data_source(user)

        dashboard = await self.make_dashboard(user, data_source_id=source.id)

        self.assertEqual(dashboard.data_source_id, source.id)

    async def test_get_by_public_id(self) -> None:
        dashboard = await self.make_dashboard(await self.make_user())

        found = await self.db.get_dashboard_by_public_id(dashboard.public_id)

        self.assertEqual(found.id, dashboard.id)

    async def test_list_by_user(self) -> None:
        user = await self.make_user(1)
        other = await self.make_user(2)
        await self.make_dashboard(user)
        await self.make_dashboard(user)
        await self.make_dashboard(other)

        self.assertEqual(len(await self.db.list_dashboards_by_user(user.user_id)), 2)
        self.assertEqual(len(await self.db.list_dashboards_by_user(user.user_id, limit=1)), 1)

    async def test_update(self) -> None:
        dashboard = await self.make_dashboard(await self.make_user())

        updated = await self.db.update_dashboard(dashboard.id, {"title": "New", "is_outdated": True})

        self.assertEqual(updated.title, "New")
        self.assertTrue(updated.is_outdated)
        self.assertIsNone(await self.db.update_dashboard(999, {"title": "x"}))

    async def test_delete(self) -> None:
        dashboard = await self.make_dashboard(await self.make_user())

        self.assertTrue(await self.db.delete_dashboard(dashboard.id))
        self.assertFalse(await self.db.delete_dashboard(dashboard.id))


class DashboardChartTests(DatabaseTestCase):
    async def test_create_and_get(self) -> None:
        dashboard = await self.make_dashboard(await self.make_user())

        chart = await self.make_chart(dashboard)

        self.assertEqual(chart.chart_config, {})
        self.assertEqual((await self.db.get_dashboard_chart(chart.id)).chart_data, [1, 2])
        self.assertIsNone(await self.db.get_dashboard_chart(999))

    async def test_list_by_dashboard(self) -> None:
        user = await self.make_user()
        dashboard = await self.make_dashboard(user)
        other = await self.make_dashboard(user)
        await self.make_chart(dashboard)
        await self.make_chart(dashboard)
        await self.make_chart(other)

        self.assertEqual(len(await self.db.list_dashboard_charts_by_dashboard(dashboard.id)), 2)
        self.assertEqual(len(await self.db.list_dashboard_charts_by_dashboard(dashboard.id, limit=1)), 1)

    async def test_update(self) -> None:
        chart = await self.make_chart(await self.make_dashboard(await self.make_user()))

        updated = await self.db.update_dashboard_chart(
            chart.id, {"title": "New", "chart_config": {"color": "red"}}
        )

        self.assertEqual(updated.title, "New")
        self.assertEqual(updated.chart_config, {"color": "red"})
        self.assertIsNone(await self.db.update_dashboard_chart(999, {"title": "x"}))

    async def test_delete(self) -> None:
        chart = await self.make_chart(await self.make_dashboard(await self.make_user()))

        self.assertTrue(await self.db.delete_dashboard_chart(chart.id))
        self.assertFalse(await self.db.delete_dashboard_chart(chart.id))


class DashboardChartSettingsTests(DatabaseTestCase):
    async def test_create_fills_defaults(self) -> None:
        dashboard = await self.make_dashboard(await self.make_user())

        settings = await self.db.create_dashboard_chart_settings(dict(dashboard_id=dashboard.id))

        self.assertEqual(settings.chart_color, "#4f46e5")
        self.assertEqual(settings.pie_colors, [])
        self.assertTrue(settings.show_legend)
        self.assertIsNone(settings.chart_id)
        self.assertEqual((await self.db.get_dashboard_chart_settings(settings.id)).id, settings.id)
        self.assertIsNone(await self.db.get_dashboard_chart_settings(999))

    async def test_get_by_chart(self) -> None:
        dashboard = await self.make_dashboard(await self.make_user())
        chart = await self.make_chart(dashboard)
        settings = await self.db.create_dashboard_chart_settings(
            dict(dashboard_id=dashboard.id, chart_id=chart.id)
        )

        found = await self.db.get_dashboard_chart_settings_by_chart(chart.id)

        self.assertEqual(found.id, settings.id)
        self.assertIsNone(await self.db.get_dashboard_chart_settings_by_chart(999))

    async def test_get_default_ignores_chart_settings(self) -> None:
        dashboard = await self.make_dashboard(await self.make_user())
        chart = await self.make_chart(dashboard)
        await self.db.create_dashboard_chart_settings(dict(dashboard_id=dashboard.id, chart_id=chart.id))
        self.assertIsNone(await self.db.get_default_dashboard_chart_settings(dashboard.id))

        default = await self.db.create_dashboard_chart_settings(dict(dashboard_id=dashboard.id))

        found = await self.db.get_default_dashboard_chart_settings(dashboard.id)
        self.assertEqual(found.id, default.id)

    async def test_only_one_default_per_dashboard(self) -> None:
        dashboard = await self.make_dashboard(await self.make_user())
        await self.db.create_dashboard_chart_settings(dict(dashboard_id=dashboard.id))

        with self.assertRaises(DatabaseOperationError):
            await self.db.create_dashboard_chart_settings(dict(dashboard_id=dashboard.id))

    async def test_update(self) -> None:
        dashboard = await self.make_dashboard(await self.make_user())
        settings = await self.db.create_dashboard_chart_settings(dict(dashboard_id=dashboard.id))

        updated = await self.db.update_dashboard_chart_settings(
            settings.id, {"chart_color": "#000000", "pie_colors": ["#fff"], "show_legend": False}
        )

        self.assertEqual(updated.chart_color, "#000000")
        self.assertEqual(updated.pie_colors, ["#fff"])
        self.assertFalse(updated.show_legend)
        self.assertIsNone(await self.db.update_dashboard_chart_settings(999, {"chart_color": "x"}))

    async def test_delete(self) -> None:
        dashboard = await self.make_dashboard(await self.make_user())
        settings = await self.db.create_dashboard_chart_settings(dict(dashboard_id=dashboard.id))

        self.assertTrue(await self.db.delete_dashboard_chart_settings(settings.id))
        self.assertFalse(await self.db.delete_dashboard_chart_settings(settings.id))


class DashboardCollaborationTests(DatabaseTestCase):
    async def setup_people(self):
        owner = await self.make_user(1)
        guest = await self.make_user(2)
        dashboard = await self.make_dashboard(owner)
        return owner, guest, dashboard

    async def test_create_and_get(self) -> None:
        owner, guest, dashboard = await self.setup_people()

        collaboration = await self.make_collaboration(dashboard, owner, guest)

        self.assertEqual(collaboration.status, "accepted")
        self.assertEqual((await self.db.get_dashboard_collaboration(collaboration.id)).permission, "read")
        self.assertIsNone(await self.db.get_dashboard_collaboration(999))

    async def test_invalid_permission_raises(self) -> None:
        owner, guest, dashboard = await self.setup_people()

        with self.assertRaises(DatabaseOperationError):
            await self.make_collaboration(dashboard, owner, guest, permission="admin")

    async def test_invalid_status_raises(self) -> None:
        owner, guest, dashboard = await self.setup_people()

        with self.assertRaises(DatabaseOperationError):
            await self.make_collaboration(dashboard, owner, guest, status="unknown")

    async def test_owner_cannot_collaborate_with_self(self) -> None:
        owner, _, dashboard = await self.setup_people()

        with self.assertRaises(DatabaseOperationError):
            await self.make_collaboration(dashboard, owner, owner)

    async def test_same_collaborator_twice_raises(self) -> None:
        owner, guest, dashboard = await self.setup_people()
        await self.make_collaboration(dashboard, owner, guest)

        with self.assertRaises(DatabaseOperationError):
            await self.make_collaboration(dashboard, owner, guest)

    async def test_list_by_dashboard(self) -> None:
        owner, guest, dashboard = await self.setup_people()
        other_guest = await self.make_user(3)
        other_dashboard = await self.make_dashboard(owner)
        await self.make_collaboration(dashboard, owner, guest)
        await self.make_collaboration(dashboard, owner, other_guest)
        await self.make_collaboration(other_dashboard, owner, guest)

        self.assertEqual(len(await self.db.list_dashboard_collaborations_by_dashboard(dashboard.id)), 2)
        self.assertEqual(
            len(await self.db.list_dashboard_collaborations_by_dashboard(dashboard.id, limit=1)), 1
        )

    async def test_list_by_collaborator(self) -> None:
        owner, guest, dashboard = await self.setup_people()
        other_dashboard = await self.make_dashboard(owner)
        await self.make_collaboration(dashboard, owner, guest)
        await self.make_collaboration(other_dashboard, owner, guest)

        found = await self.db.list_dashboard_collaborations_by_collaborator(guest.user_id)

        self.assertEqual(len(found), 2)
        self.assertEqual(await self.db.list_dashboard_collaborations_by_collaborator(owner.user_id), [])

    async def test_update(self) -> None:
        owner, guest, dashboard = await self.setup_people()
        collaboration = await self.make_collaboration(dashboard, owner, guest, status="pending")

        updated = await self.db.update_dashboard_collaboration(
            collaboration.id, {"status": "accepted", "permission": "edit"}
        )

        self.assertEqual((updated.status, updated.permission), ("accepted", "edit"))
        self.assertIsNone(await self.db.update_dashboard_collaboration(999, {"status": "declined"}))

    async def test_delete(self) -> None:
        owner, guest, dashboard = await self.setup_people()
        collaboration = await self.make_collaboration(dashboard, owner, guest)

        self.assertTrue(await self.db.delete_dashboard_collaboration(collaboration.id))
        self.assertFalse(await self.db.delete_dashboard_collaboration(collaboration.id))


class CollaborationNotificationTests(DatabaseTestCase):
    async def test_create_and_get(self) -> None:
        user = await self.make_user()

        notification = await self.make_notification(user)

        self.assertFalse(notification.is_read)
        self.assertEqual((await self.db.get_collaboration_notification(notification.id)).message, "hi")
        self.assertIsNone(await self.db.get_collaboration_notification(999))

    async def test_list_by_user_newest_first(self) -> None:
        user = await self.make_user(1)
        other = await self.make_user(2)
        first = await self.make_notification(user, message="first")
        second = await self.make_notification(user, message="second")
        await self.make_notification(other)

        found = await self.db.list_collaboration_notifications_by_user(user.user_id)

        self.assertEqual({n.id for n in found}, {first.id, second.id})
        self.assertEqual(len(await self.db.list_collaboration_notifications_by_user(user.user_id, limit=1)), 1)
        self.assertEqual(await self.db.list_collaboration_notifications_by_user(999), [])

    async def test_update(self) -> None:
        notification = await self.make_notification(await self.make_user())

        updated = await self.db.update_collaboration_notification(notification.id, {"is_read": True})

        self.assertTrue(updated.is_read)
        self.assertIsNone(await self.db.update_collaboration_notification(999, {"is_read": True}))

    async def test_mark_all_read(self) -> None:
        user = await self.make_user(1)
        other = await self.make_user(2)
        for _ in range(3):
            await self.make_notification(user)
        already_read = await self.make_notification(user, is_read=True)
        untouched = await self.make_notification(other)

        self.assertEqual(await self.db.mark_all_collaboration_notifications_read(user.user_id), 3)
        self.assertEqual(await self.db.mark_all_collaboration_notifications_read(user.user_id), 0)
        self.assertTrue((await self.db.get_collaboration_notification(already_read.id)).is_read)
        self.assertFalse((await self.db.get_collaboration_notification(untouched.id)).is_read)

    async def test_delete(self) -> None:
        notification = await self.make_notification(await self.make_user())

        self.assertTrue(await self.db.delete_collaboration_notification(notification.id))
        self.assertFalse(await self.db.delete_collaboration_notification(notification.id))


if __name__ == "__main__":
    unittest.main(verbosity=2, failfast=True)
