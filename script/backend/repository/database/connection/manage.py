"""Single entry point for the engine and the session maker."""

from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from script.backend.logs import logger
from script.backend.repository.database.connection import session
from script.backend.repository.database.connection.engine import DatabaseEngine


class MakeConnect(DatabaseEngine):
    def __init__(self, url: str) -> None:
        super().__init__(url)

    async def get_engine(self) -> AsyncEngine:
        logger.info("Getting the database engine")
        return await self.run()

    def get_session_maker(self) -> async_sessionmaker[AsyncSession]:
        logger.info("Getting the session maker")
        return session.get_session_maker(self._engine)
