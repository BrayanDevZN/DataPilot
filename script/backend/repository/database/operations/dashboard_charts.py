"""Operations on the dashboard_charts table."""

from typing import Any

from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from script.backend.exceptions import DatabaseOperationError
from script.backend.logs import logger
from script.backend.repository.database.models.module import DashboardChart


class DashboardChartOperations:
    def __init__(self, session_maker: async_sessionmaker[AsyncSession]) -> None:
        self._session_maker = session_maker

    async def create_dashboard_chart(self, data: dict[str, Any]) -> DashboardChart:
        logger.info("Creating dashboard chart")
        try:
            async with self._session_maker() as session:
                async with session.begin():
                    dashboard_chart = DashboardChart(**data)
                    session.add(dashboard_chart)
                    await session.flush()
                    await session.refresh(dashboard_chart)
                    return dashboard_chart
        except Exception as error:
            logger.error(f"Failed to create dashboard chart ({type(error).__name__})")
            raise DatabaseOperationError("create dashboard chart") from error

    async def get_dashboard_chart(self, dashboard_chart_id: int) -> DashboardChart | None:
        logger.info("Getting dashboard chart")
        try:
            async with self._session_maker() as session:
                async with session.begin():
                    return await session.get(DashboardChart, dashboard_chart_id)
        except Exception as error:
            logger.error(f"Failed to get dashboard chart ({type(error).__name__})")
            raise DatabaseOperationError("get dashboard chart") from error

    async def list_dashboard_charts_by_dashboard(
        self, dashboard_id: int, limit: int = 100, offset: int = 0
    ) -> list[DashboardChart]:
        logger.info("Listing dashboard charts by dashboard")
        try:
            async with self._session_maker() as session:
                async with session.begin():
                    statement = (
                        select(DashboardChart)
                        .where(DashboardChart.dashboard_id == dashboard_id)
                        .order_by(DashboardChart.id)
                        .limit(limit)
                        .offset(offset)
                    )
                    return list((await session.execute(statement)).scalars().all())
        except Exception as error:
            logger.error(f"Failed to list dashboard charts by dashboard ({type(error).__name__})")
            raise DatabaseOperationError("list dashboard charts by dashboard") from error

    async def update_dashboard_chart(self, dashboard_chart_id: int, data: dict[str, Any]) -> DashboardChart | None:
        logger.info("Updating dashboard chart")
        try:
            async with self._session_maker() as session:
                async with session.begin():
                    statement = (
                        update(DashboardChart)
                        .where(DashboardChart.id == dashboard_chart_id)
                        .values(**data)
                        .returning(DashboardChart)
                    )
                    return (await session.execute(statement)).scalar_one_or_none()
        except Exception as error:
            logger.error(f"Failed to update dashboard chart ({type(error).__name__})")
            raise DatabaseOperationError("update dashboard chart") from error

    async def delete_dashboard_chart(self, dashboard_chart_id: int) -> bool:
        logger.info("Deleting dashboard chart")
        try:
            async with self._session_maker() as session:
                async with session.begin():
                    result = await session.execute(delete(DashboardChart).where(DashboardChart.id == dashboard_chart_id))
                    return result.rowcount > 0
        except Exception as error:
            logger.error(f"Failed to delete dashboard chart ({type(error).__name__})")
            raise DatabaseOperationError("delete dashboard chart") from error
