"""Cache-aside for the messages table."""

from typing import Any

from script.backend.logs import logger
from script.backend.repository.aside.base import AsideBase, TableSpec
from script.backend.repository.database.models.module import Message


SPEC = TableSpec(Message)


class MessageAside(AsideBase):
    async def create_message(self, data: dict[str, Any]) -> dict[str, Any]:
        logger.info("Creating message (aside)")
        return await self._create(SPEC, self.database.create_message, data)

    async def get_message(self, message_id: int) -> dict[str, Any] | None:
        logger.info("Getting message (aside)")
        return await self._get(SPEC, "id", message_id, self.database.get_message)

    async def delete_message(self, message_id: int) -> bool:
        logger.info("Deleting message (aside)")
        return await self._delete(SPEC, message_id, self.database.get_message, self.database.delete_message)
