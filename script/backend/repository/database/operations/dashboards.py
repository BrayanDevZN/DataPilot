"""Operations on the dashboards table."""

from typing import Any
from uuid import UUID

from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from script.backend.exceptions import DatabaseOperationError
from script.backend.logs import logger
from script.backend.repository.database.models.module import Dashboard


class DashboardOperations:
    def __init__(self, session_maker: async_sessionmaker[AsyncSession]) -> None:
        self._session_maker = session_maker

    async def create_dashboard(self, data: dict[str, Any]) -> Dashboard:
        logger.info("Creating dashboard")
        try:
            async with self._session_maker() as session:
                async with session.begin():
                    dashboard = Dashboard(**data)
                    session.add(dashboard)
                    await session.flush()
                    await session.refresh(dashboard)
                    return dashboard
        except Exception as error:
            logger.error(f"Failed to create dashboard ({type(error).__name__})")
            raise DatabaseOperationError("create dashboard") from error

    async def get_dashboard(self, dashboard_id: int) -> Dashboard | None:
        logger.info("Getting dashboard")
        try:
            async with self._session_maker() as session:
                async with session.begin():
                    return await session.get(Dashboard, dashboard_id)
        except Exception as error:
            logger.error(f"Failed to get dashboard ({type(error).__name__})")
            raise DatabaseOperationError("get dashboard") from error

    async def get_dashboard_by_public_id(self, public_id: UUID) -> Dashboard | None:
        logger.info("Getting dashboard by public_id")
        try:
            async with self._session_maker() as session:
                async with session.begin():
                    statement = select(Dashboard).where(Dashboard.public_id == public_id)
                    return (await session.execute(statement)).scalars().first()
        except Exception as error:
            logger.error(f"Failed to get dashboard by public id ({type(error).__name__})")
            raise DatabaseOperationError("get dashboard by public id") from error

    async def list_dashboards_by_user(
        self, user_id: int, limit: int = 100, offset: int = 0
    ) -> list[Dashboard]:
        logger.info("Listing dashboards by user")
        try:
            async with self._session_maker() as session:
                async with session.begin():
                    statement = (
                        select(Dashboard)
                        .where(Dashboard.user_id == user_id)
                        .order_by(Dashboard.updated_at.desc())
                        .limit(limit)
                        .offset(offset)
                    )
                    return list((await session.execute(statement)).scalars().all())
        except Exception as error:
            logger.error(f"Failed to list dashboards by user ({type(error).__name__})")
            raise DatabaseOperationError("list dashboards by user") from error

    async def update_dashboard(self, dashboard_id: int, data: dict[str, Any]) -> Dashboard | None:
        logger.info("Updating dashboard")
        try:
            async with self._session_maker() as session:
                async with session.begin():
                    statement = (
                        update(Dashboard)
                        .where(Dashboard.id == dashboard_id)
                        .values(**data)
                        .returning(Dashboard)
                    )
                    return (await session.execute(statement)).scalar_one_or_none()
        except Exception as error:
            logger.error(f"Failed to update dashboard ({type(error).__name__})")
            raise DatabaseOperationError("update dashboard") from error

    async def delete_dashboard(self, dashboard_id: int) -> bool:
        logger.info("Deleting dashboard")
        try:
            async with self._session_maker() as session:
                async with session.begin():
                    result = await session.execute(delete(Dashboard).where(Dashboard.id == dashboard_id))
                    return result.rowcount > 0
        except Exception as error:
            logger.error(f"Failed to delete dashboard ({type(error).__name__})")
            raise DatabaseOperationError("delete dashboard") from error
