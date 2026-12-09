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
