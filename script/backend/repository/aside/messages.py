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

    async def list_messages_by_conversation(
        self, conversation_id: int, limit: int = 100, offset: int = 0
    ) -> list[dict[str, Any]]:
        logger.info("Listing messages by conversation (aside)")
        return await self._list(SPEC, self.database.list_messages_by_conversation, conversation_id, limit, offset)

    async def update_message(self, message_id: int, data: dict[str, Any]) -> dict[str, Any] | None:
        logger.info("Updating message (aside)")
        return await self._update(SPEC, message_id, data, self.database.get_message, self.database.update_message)
