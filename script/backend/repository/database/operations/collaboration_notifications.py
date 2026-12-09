"""Operations on the collaboration_notifications table."""

from typing import Any

from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from script.backend.exceptions import DatabaseOperationError
from script.backend.logs import logger
from script.backend.repository.database.models.module import CollaborationNotification


class CollaborationNotificationOperations:
    def __init__(self, session_maker: async_sessionmaker[AsyncSession]) -> None:
        self._session_maker = session_maker

    async def create_collaboration_notification(self, data: dict[str, Any]) -> CollaborationNotification:
        logger.info("Creating collaboration notification")
        try:
            async with self._session_maker() as session:
                async with session.begin():
                    collaboration_notification = CollaborationNotification(**data)
                    session.add(collaboration_notification)
                    await session.flush()
                    await session.refresh(collaboration_notification)
                    return collaboration_notification
        except Exception as error:
            logger.error(f"Failed to create collaboration notification ({type(error).__name__})")
            raise DatabaseOperationError("create collaboration notification") from error

    async def get_collaboration_notification(self, collaboration_notification_id: int) -> CollaborationNotification | None:
        logger.info("Getting collaboration notification")
        try:
            async with self._session_maker() as session:
                async with session.begin():
                    return await session.get(CollaborationNotification, collaboration_notification_id)
        except Exception as error:
            logger.error(f"Failed to get collaboration notification ({type(error).__name__})")
            raise DatabaseOperationError("get collaboration notification") from error

    async def list_collaboration_notifications_by_user(
        self, user_id: int, limit: int = 100, offset: int = 0
    ) -> list[CollaborationNotification]:
        logger.info("Listing collaboration notifications by user")
        try:
            async with self._session_maker() as session:
                async with session.begin():
                    statement = (
                        select(CollaborationNotification)
                        .where(CollaborationNotification.user_id == user_id)
                        .order_by(CollaborationNotification.created_at.desc())
                        .limit(limit)
                        .offset(offset)
                    )
                    return list((await session.execute(statement)).scalars().all())
        except Exception as error:
            logger.error(f"Failed to list collaboration notifications by user ({type(error).__name__})")
            raise DatabaseOperationError("list collaboration notifications by user") from error

    async def update_collaboration_notification(self, collaboration_notification_id: int, data: dict[str, Any]) -> CollaborationNotification | None:
        logger.info("Updating collaboration notification")
        try:
            async with self._session_maker() as session:
                async with session.begin():
                    statement = (
                        update(CollaborationNotification)
                        .where(CollaborationNotification.id == collaboration_notification_id)
                        .values(**data)
                        .returning(CollaborationNotification)
                    )
                    return (await session.execute(statement)).scalar_one_or_none()
        except Exception as error:
            logger.error(f"Failed to update collaboration notification ({type(error).__name__})")
            raise DatabaseOperationError("update collaboration notification") from error

    async def mark_all_collaboration_notifications_read(self, user_id: int) -> int:
        logger.info("Marking all collaboration notifications as read")
        try:
            async with self._session_maker() as session:
                async with session.begin():
                    result = await session.execute(
                        update(CollaborationNotification)
                        .where(
                            CollaborationNotification.user_id == user_id,
                            CollaborationNotification.is_read.is_(False),
                        )
                        .values(is_read=True)
                    )
                    return result.rowcount
        except Exception as error:
            logger.error(f"Failed to mark all collaboration notifications read ({type(error).__name__})")
            raise DatabaseOperationError("mark all collaboration notifications read") from error

    async def delete_collaboration_notification(self, collaboration_notification_id: int) -> bool:
        logger.info("Deleting collaboration notification")
        try:
            async with self._session_maker() as session:
                async with session.begin():
                    result = await session.execute(delete(CollaborationNotification).where(CollaborationNotification.id == collaboration_notification_id))
                    return result.rowcount > 0
        except Exception as error:
            logger.error(f"Failed to delete collaboration notification ({type(error).__name__})")
            raise DatabaseOperationError("delete collaboration notification") from error
