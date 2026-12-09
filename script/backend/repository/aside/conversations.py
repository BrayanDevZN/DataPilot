"""Cache-aside for the conversations table."""

from typing import Any

from script.backend.logs import logger
from script.backend.repository.aside.base import AsideBase, TableSpec
from script.backend.repository.database.models.module import Conversation


SPEC = TableSpec(Conversation)


class ConversationAside(AsideBase):
    async def create_conversation(self, data: dict[str, Any]) -> dict[str, Any]:
        logger.info("Creating conversation (aside)")
        return await self._create(SPEC, self.database.create_conversation, data)

    async def get_conversation(self, conversation_id: int) -> dict[str, Any] | None:
        logger.info("Getting conversation (aside)")
        return await self._get(SPEC, "id", conversation_id, self.database.get_conversation)

    async def update_conversation(self, conversation_id: int, data: dict[str, Any]) -> dict[str, Any] | None:
        logger.info("Updating conversation (aside)")
        return await self._update(SPEC, conversation_id, data, self.database.get_conversation, self.database.update_conversation)

    async def delete_conversation(self, conversation_id: int) -> bool:
        logger.info("Deleting conversation (aside)")
        return await self._delete(SPEC, conversation_id, self.database.get_conversation, self.database.delete_conversation)

    async def list_conversations_by_user(self, user_id: int, limit: int = 100, offset: int = 0) -> list[dict[str, Any]]:
        logger.info("Listing conversations by user (aside)")
        return await self._list(SPEC, self.database.list_conversations_by_user, user_id, limit, offset)
