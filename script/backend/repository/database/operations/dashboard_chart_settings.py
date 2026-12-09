"""Operations on the dashboard_chart_settings table."""

from typing import Any

from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from script.backend.exceptions import DatabaseOperationError
from script.backend.logs import logger
from script.backend.repository.database.models.module import DashboardChartSettings


class DashboardChartSettingsOperations:
    def __init__(self, session_maker: async_sessionmaker[AsyncSession]) -> None:
        self._session_maker = session_maker

    async def create_dashboard_chart_settings(self, data: dict[str, Any]) -> DashboardChartSettings:
        logger.info("Creating dashboard chart settings")
        try:
            async with self._session_maker() as session:
                async with session.begin():
                    dashboard_chart_settings = DashboardChartSettings(**data)
                    session.add(dashboard_chart_settings)
                    await session.flush()
                    await session.refresh(dashboard_chart_settings)
                    return dashboard_chart_settings
        except Exception as error:
            logger.error(f"Failed to create dashboard chart settings ({type(error).__name__})")
            raise DatabaseOperationError("create dashboard chart settings") from error

    async def get_dashboard_chart_settings(self, dashboard_chart_settings_id: int) -> DashboardChartSettings | None:
        logger.info("Getting dashboard chart settings")
        try:
            async with self._session_maker() as session:
                async with session.begin():
                    return await session.get(DashboardChartSettings, dashboard_chart_settings_id)
        except Exception as error:
            logger.error(f"Failed to get dashboard chart settings ({type(error).__name__})")
            raise DatabaseOperationError("get dashboard chart settings") from error

    async def get_dashboard_chart_settings_by_chart(self, chart_id: int) -> DashboardChartSettings | None:
        logger.info("Getting dashboard chart settings by chart")
        try:
            async with self._session_maker() as session:
                async with session.begin():
                    statement = select(DashboardChartSettings).where(DashboardChartSettings.chart_id == chart_id)
                    return (await session.execute(statement)).scalars().first()
        except Exception as error:
            logger.error(f"Failed to get dashboard chart settings by chart ({type(error).__name__})")
            raise DatabaseOperationError("get dashboard chart settings by chart") from error

    async def list_dashboard_chart_settings_by_dashboard(
        self, dashboard_id: int, limit: int = 100, offset: int = 0
    ) -> list[DashboardChartSettings]:
        logger.info("Listing dashboard chart settings by dashboard")
        try:
            async with self._session_maker() as session:
                async with session.begin():
                    statement = (
                        select(DashboardChartSettings)
                        .where(DashboardChartSettings.dashboard_id == dashboard_id)
                        .order_by(DashboardChartSettings.id)
                        .limit(limit)
                        .offset(offset)
                    )
                    return list((await session.execute(statement)).scalars().all())
        except Exception as error:
            logger.error(f"Failed to list dashboard chart settings by dashboard ({type(error).__name__})")
            raise DatabaseOperationError("list dashboard chart settings by dashboard") from error

    async def get_default_dashboard_chart_settings(
        self, dashboard_id: int
    ) -> DashboardChartSettings | None:
        logger.info("Getting default dashboard chart settings")
        try:
            async with self._session_maker() as session:
                async with session.begin():
                    statement = select(DashboardChartSettings).where(
                        DashboardChartSettings.dashboard_id == dashboard_id,
                        DashboardChartSettings.chart_id.is_(None),
                    )
                    return (await session.execute(statement)).scalars().first()
        except Exception as error:
            logger.error(f"Failed to get default dashboard chart settings ({type(error).__name__})")
            raise DatabaseOperationError("get default dashboard chart settings") from error

    async def update_dashboard_chart_settings(self, dashboard_chart_settings_id: int, data: dict[str, Any]) -> DashboardChartSettings | None:
        logger.info("Updating dashboard chart settings")
        try:
            async with self._session_maker() as session:
                async with session.begin():
                    statement = (
                        update(DashboardChartSettings)
                        .where(DashboardChartSettings.id == dashboard_chart_settings_id)
                        .values(**data)
                        .returning(DashboardChartSettings)
                    )
                    return (await session.execute(statement)).scalar_one_or_none()
        except Exception as error:
            logger.error(f"Failed to update dashboard chart settings ({type(error).__name__})")
            raise DatabaseOperationError("update dashboard chart settings") from error

    async def delete_dashboard_chart_settings(self, dashboard_chart_settings_id: int) -> bool:
        logger.info("Deleting dashboard chart settings")
        try:
            async with self._session_maker() as session:
                async with session.begin():
                    result = await session.execute(delete(DashboardChartSettings).where(DashboardChartSettings.id == dashboard_chart_settings_id))
                    return result.rowcount > 0
        except Exception as error:
            logger.error(f"Failed to delete dashboard chart settings ({type(error).__name__})")
            raise DatabaseOperationError("delete dashboard chart settings") from error
