"""Operations on the messages table."""

from typing import Any

from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from script.backend.exceptions import DatabaseOperationError
from script.backend.logs import logger
from script.backend.repository.database.models.module import Message


class MessageOperations:
    def __init__(self, session_maker: async_sessionmaker[AsyncSession]) -> None:
        self._session_maker = session_maker

    async def create_message(self, data: dict[str, Any]) -> Message:
        logger.info("Creating message")
        try:
            async with self._session_maker() as session:
                async with session.begin():
                    message = Message(**data)
                    session.add(message)
                    await session.flush()
                    await session.refresh(message)
                    return message
        except Exception as error:
            logger.error(f"Failed to create message ({type(error).__name__})")
            raise DatabaseOperationError("create message") from error

    async def get_message(self, message_id: int) -> Message | None:
        logger.info("Getting message")
        try:
            async with self._session_maker() as session:
                async with session.begin():
                    return await session.get(Message, message_id)
        except Exception as error:
            logger.error(f"Failed to get message ({type(error).__name__})")
            raise DatabaseOperationError("get message") from error

    async def list_messages_by_conversation(
        self, conversation_id: int, limit: int = 100, offset: int = 0
    ) -> list[Message]:
        logger.info("Listing messages by conversation")
        try:
            async with self._session_maker() as session:
                async with session.begin():
                    statement = (
                        select(Message)
                        .where(Message.conversation_id == conversation_id)
                        .order_by(Message.id)
                        .limit(limit)
                        .offset(offset)
                    )
                    return list((await session.execute(statement)).scalars().all())
        except Exception as error:
            logger.error(f"Failed to list messages by conversation ({type(error).__name__})")
            raise DatabaseOperationError("list messages by conversation") from error

    async def update_message(self, message_id: int, data: dict[str, Any]) -> Message | None:
        logger.info("Updating message")
        try:
            async with self._session_maker() as session:
                async with session.begin():
                    statement = update(Message).where(Message.id == message_id).values(**data).returning(Message)
                    return (await session.execute(statement)).scalar_one_or_none()
        except Exception as error:
            logger.error(f"Failed to update message ({type(error).__name__})")
            raise DatabaseOperationError("update message") from error

    async def delete_message(self, message_id: int) -> bool:
        logger.info("Deleting message")
        try:
            async with self._session_maker() as session:
                async with session.begin():
                    result = await session.execute(delete(Message).where(Message.id == message_id))
                    return result.rowcount > 0
        except Exception as error:
            logger.error(f"Failed to delete message ({type(error).__name__})")
            raise DatabaseOperationError("delete message") from error
