"""Cache-aside for the collaboration_notifications table."""

from typing import Any

from script.backend.logs import logger
from script.backend.repository.aside.base import AsideBase, TableSpec
from script.backend.repository.database.models.module import CollaborationNotification


SPEC = TableSpec(CollaborationNotification)


class CollaborationNotificationAside(AsideBase):
    async def create_collaboration_notification(self, data: dict[str, Any]) -> dict[str, Any]:
        logger.info("Creating collaboration notification (aside)")
        return await self._create(SPEC, self.database.create_collaboration_notification, data)

    async def get_collaboration_notification(self, collaboration_notification_id: int) -> dict[str, Any] | None:
        logger.info("Getting collaboration notification (aside)")
        return await self._get(SPEC, "id", collaboration_notification_id, self.database.get_collaboration_notification)

    async def update_collaboration_notification(self, collaboration_notification_id: int, data: dict[str, Any]) -> dict[str, Any] | None:
        logger.info("Updating collaboration notification (aside)")
        return await self._update(SPEC, collaboration_notification_id, data, self.database.get_collaboration_notification, self.database.update_collaboration_notification)

    async def delete_collaboration_notification(self, collaboration_notification_id: int) -> bool:
        logger.info("Deleting collaboration notification (aside)")
        return await self._delete(SPEC, collaboration_notification_id, self.database.get_collaboration_notification, self.database.delete_collaboration_notification)

    async def list_collaboration_notifications_by_user(
        self, user_id: int, limit: int = 100, offset: int = 0
    ) -> list[dict[str, Any]]:
        logger.info("Listing collaboration notifications by user (aside)")
        return await self._list(SPEC, self.database.list_collaboration_notifications_by_user, user_id, limit, offset)

    async def mark_all_collaboration_notifications_read(self, user_id: int) -> int:
        logger.info("Marking all collaboration notifications as read (aside)")
        unread = await self.list_collaboration_notifications_by_user(user_id, limit=1000)
        count = await self.database.mark_all_collaboration_notifications_read(user_id)
        await self._cache_delete(SPEC, *unread)
        return count
