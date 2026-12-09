"""Operations on the dashboard_share_links table."""

from typing import Any

from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from script.backend.exceptions import DatabaseOperationError
from script.backend.logs import logger
from script.backend.repository.database.models.module import DashboardShareLink


class DashboardShareLinkOperations:
    def __init__(self, session_maker: async_sessionmaker[AsyncSession]) -> None:
        self._session_maker = session_maker

    async def create_dashboard_share_link(self, data: dict[str, Any]) -> DashboardShareLink:
        logger.info("Creating dashboard share link")
        try:
            async with self._session_maker() as session:
                async with session.begin():
                    link = DashboardShareLink(**data)
                    session.add(link)
                    await session.flush()
                    await session.refresh(link)
                    return link
        except Exception as error:
            logger.error(f"Failed to create dashboard share link ({type(error).__name__})")
            raise DatabaseOperationError("create dashboard share link") from error

    async def get_dashboard_share_link(self, link_id: int) -> DashboardShareLink | None:
        logger.info("Getting dashboard share link")
        try:
            async with self._session_maker() as session:
                async with session.begin():
                    return await session.get(DashboardShareLink, link_id)
        except Exception as error:
            logger.error(f"Failed to get dashboard share link ({type(error).__name__})")
            raise DatabaseOperationError("get dashboard share link") from error

    async def get_dashboard_share_link_by_token(self, token: str) -> DashboardShareLink | None:
        logger.info("Getting dashboard share link by token")
        try:
            async with self._session_maker() as session:
                async with session.begin():
                    statement = select(DashboardShareLink).where(DashboardShareLink.token == token)
                    return (await session.execute(statement)).scalar_one_or_none()
        except Exception as error:
            logger.error(f"Failed to get dashboard share link by token ({type(error).__name__})")
            raise DatabaseOperationError("get dashboard share link by token") from error

    async def list_dashboard_share_links_by_dashboard(
        self, dashboard_id: int, limit: int = 100, offset: int = 0
    ) -> list[DashboardShareLink]:
        logger.info("Listing dashboard share links by dashboard")
        try:
            async with self._session_maker() as session:
                async with session.begin():
                    statement = (
                        select(DashboardShareLink)
                        .where(DashboardShareLink.dashboard_id == dashboard_id)
                        .order_by(DashboardShareLink.id.desc())
                        .limit(limit)
                        .offset(offset)
                    )
                    return list((await session.execute(statement)).scalars().all())
        except Exception as error:
            logger.error(f"Failed to list dashboard share links ({type(error).__name__})")
            raise DatabaseOperationError("list dashboard share links") from error

    async def update_dashboard_share_link(self, link_id: int, data: dict[str, Any]) -> DashboardShareLink | None:
        logger.info("Updating dashboard share link")
        try:
            async with self._session_maker() as session:
                async with session.begin():
                    statement = (
                        update(DashboardShareLink)
                        .where(DashboardShareLink.id == link_id)
                        .values(**data)
                        .returning(DashboardShareLink)
                    )
                    return (await session.execute(statement)).scalar_one_or_none()
        except Exception as error:
            logger.error(f"Failed to update dashboard share link ({type(error).__name__})")
            raise DatabaseOperationError("update dashboard share link") from error

    async def count_dashboard_share_link_use(self, link_id: int) -> None:
        """Adds one to the number of times the link was used (done in the database, so two people at once both count)."""
        try:
            async with self._session_maker() as session:
                async with session.begin():
                    await session.execute(
                        update(DashboardShareLink)
                        .where(DashboardShareLink.id == link_id)
                        .values(uses=DashboardShareLink.uses + 1)
                    )
        except Exception as error:
            logger.error(f"Failed to count a share link use ({type(error).__name__})")
            raise DatabaseOperationError("count share link use") from error

    async def delete_dashboard_share_link(self, link_id: int) -> bool:
        logger.info("Deleting dashboard share link")
        try:
            async with self._session_maker() as session:
                async with session.begin():
                    result = await session.execute(delete(DashboardShareLink).where(DashboardShareLink.id == link_id))
                    return result.rowcount > 0
        except Exception as error:
            logger.error(f"Failed to delete dashboard share link ({type(error).__name__})")
            raise DatabaseOperationError("delete dashboard share link") from error
