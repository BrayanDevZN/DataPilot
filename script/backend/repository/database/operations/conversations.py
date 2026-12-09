"""Operations on the conversations table."""

from typing import Any

from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from script.backend.exceptions import DatabaseOperationError
from script.backend.logs import logger
from script.backend.repository.database.models.module import Conversation


class ConversationOperations:
    def __init__(self, session_maker: async_sessionmaker[AsyncSession]) -> None:
        self._session_maker = session_maker

    async def create_conversation(self, data: dict[str, Any]) -> Conversation:
        logger.info("Creating conversation")
        try:
            async with self._session_maker() as session:
                async with session.begin():
                    conversation = Conversation(**data)
                    session.add(conversation)
                    await session.flush()
                    await session.refresh(conversation)
                    return conversation
        except Exception as error:
            logger.error(f"Failed to create conversation ({type(error).__name__})")
            raise DatabaseOperationError("create conversation") from error

    async def get_conversation(self, conversation_id: int) -> Conversation | None:
        logger.info("Getting conversation")
        try:
            async with self._session_maker() as session:
                async with session.begin():
                    return await session.get(Conversation, conversation_id)
        except Exception as error:
            logger.error(f"Failed to get conversation ({type(error).__name__})")
            raise DatabaseOperationError("get conversation") from error

    async def list_conversations_by_user(
        self, user_id: int, limit: int = 100, offset: int = 0
    ) -> list[Conversation]:
        logger.info("Listing conversations by user")
        try:
            async with self._session_maker() as session:
                async with session.begin():
                    statement = (
                        select(Conversation)
                        .where(Conversation.user_id == user_id)
                        .order_by(Conversation.updated_at.desc())
                        .limit(limit)
                        .offset(offset)
                    )
                    return list((await session.execute(statement)).scalars().all())
        except Exception as error:
            logger.error(f"Failed to list conversations by user ({type(error).__name__})")
            raise DatabaseOperationError("list conversations by user") from error

    async def update_conversation(self, conversation_id: int, data: dict[str, Any]) -> Conversation | None:
        logger.info("Updating conversation")
        try:
            async with self._session_maker() as session:
                async with session.begin():
                    statement = (
                        update(Conversation)
                        .where(Conversation.id == conversation_id)
                        .values(**data)
                        .returning(Conversation)
                    )
                    return (await session.execute(statement)).scalar_one_or_none()
        except Exception as error:
            logger.error(f"Failed to update conversation ({type(error).__name__})")
            raise DatabaseOperationError("update conversation") from error

    async def delete_conversation(self, conversation_id: int) -> bool:
        logger.info("Deleting conversation")
        try:
            async with self._session_maker() as session:
                async with session.begin():
                    result = await session.execute(delete(Conversation).where(Conversation.id == conversation_id))
                    return result.rowcount > 0
        except Exception as error:
            logger.error(f"Failed to delete conversation ({type(error).__name__})")
            raise DatabaseOperationError("delete conversation") from error
