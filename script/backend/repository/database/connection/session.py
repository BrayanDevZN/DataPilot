"""Async session factory."""

from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from script.backend.logs import logger


def get_session_maker(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    session_maker = async_sessionmaker(engine, expire_on_commit=False)
    logger.info("Session maker created")
    return session_maker
