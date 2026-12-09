"""Operations on the dashboard_collaborations table."""

from typing import Any

from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from script.backend.exceptions import DatabaseOperationError
from script.backend.logs import logger
from script.backend.repository.database.models.module import DashboardCollaboration


class DashboardCollaborationOperations:
    def __init__(self, session_maker: async_sessionmaker[AsyncSession]) -> None:
        self._session_maker = session_maker

    async def create_dashboard_collaboration(self, data: dict[str, Any]) -> DashboardCollaboration:
        logger.info("Creating dashboard collaboration")
        try:
            async with self._session_maker() as session:
                async with session.begin():
                    dashboard_collaboration = DashboardCollaboration(**data)
                    session.add(dashboard_collaboration)
                    await session.flush()
                    await session.refresh(dashboard_collaboration)
                    return dashboard_collaboration
        except Exception as error:
            logger.error(f"Failed to create dashboard collaboration ({type(error).__name__})")
            raise DatabaseOperationError("create dashboard collaboration") from error

    async def get_dashboard_collaboration(self, dashboard_collaboration_id: int) -> DashboardCollaboration | None:
        logger.info("Getting dashboard collaboration")
        try:
            async with self._session_maker() as session:
                async with session.begin():
                    return await session.get(DashboardCollaboration, dashboard_collaboration_id)
        except Exception as error:
            logger.error(f"Failed to get dashboard collaboration ({type(error).__name__})")
            raise DatabaseOperationError("get dashboard collaboration") from error

    async def list_dashboard_collaborations_by_dashboard(
        self, dashboard_id: int, limit: int = 100, offset: int = 0
    ) -> list[DashboardCollaboration]:
        logger.info("Listing dashboard collaborations by dashboard")
        try:
            async with self._session_maker() as session:
                async with session.begin():
                    statement = (
                        select(DashboardCollaboration)
                        .where(DashboardCollaboration.dashboard_id == dashboard_id)
                        .order_by(DashboardCollaboration.id)
                        .limit(limit)
                        .offset(offset)
                    )
                    return list((await session.execute(statement)).scalars().all())
        except Exception as error:
            logger.error(f"Failed to list dashboard collaborations by dashboard ({type(error).__name__})")
            raise DatabaseOperationError("list dashboard collaborations by dashboard") from error

    async def list_dashboard_collaborations_by_collaborator(
        self, collaborator_user_id: int, limit: int = 100, offset: int = 0
    ) -> list[DashboardCollaboration]:
        logger.info("Listing dashboard collaborations by collaborator")
        try:
            async with self._session_maker() as session:
                async with session.begin():
                    statement = (
                        select(DashboardCollaboration)
                        .where(DashboardCollaboration.collaborator_user_id == collaborator_user_id)
                        .order_by(DashboardCollaboration.id)
                        .limit(limit)
                        .offset(offset)
                    )
                    return list((await session.execute(statement)).scalars().all())
        except Exception as error:
            logger.error(f"Failed to list dashboard collaborations by collaborator ({type(error).__name__})")
            raise DatabaseOperationError("list dashboard collaborations by collaborator") from error

    async def list_dashboard_collaborations_by_owner(
        self, owner_user_id: int, limit: int = 100, offset: int = 0
    ) -> list[DashboardCollaboration]:
        logger.info("Listing dashboard collaborations by owner")
        try:
            async with self._session_maker() as session:
                async with session.begin():
                    statement = (
                        select(DashboardCollaboration)
                        .where(DashboardCollaboration.owner_user_id == owner_user_id)
                        .order_by(DashboardCollaboration.id)
                        .limit(limit)
                        .offset(offset)
                    )
                    return list((await session.execute(statement)).scalars().all())
        except Exception as error:
            logger.error(f"Failed to list dashboard collaborations by owner ({type(error).__name__})")
            raise DatabaseOperationError("list dashboard collaborations by owner") from error

    async def update_dashboard_collaboration(self, dashboard_collaboration_id: int, data: dict[str, Any]) -> DashboardCollaboration | None:
        logger.info("Updating dashboard collaboration")
        try:
            async with self._session_maker() as session:
                async with session.begin():
                    statement = (
                        update(DashboardCollaboration)
                        .where(DashboardCollaboration.id == dashboard_collaboration_id)
                        .values(**data)
                        .returning(DashboardCollaboration)
                    )
                    return (await session.execute(statement)).scalar_one_or_none()
        except Exception as error:
            logger.error(f"Failed to update dashboard collaboration ({type(error).__name__})")
            raise DatabaseOperationError("update dashboard collaboration") from error

    async def delete_dashboard_collaboration(self, dashboard_collaboration_id: int) -> bool:
        logger.info("Deleting dashboard collaboration")
        try:
            async with self._session_maker() as session:
                async with session.begin():
                    result = await session.execute(delete(DashboardCollaboration).where(DashboardCollaboration.id == dashboard_collaboration_id))
                    return result.rowcount > 0
        except Exception as error:
            logger.error(f"Failed to delete dashboard collaboration ({type(error).__name__})")
            raise DatabaseOperationError("delete dashboard collaboration") from error
