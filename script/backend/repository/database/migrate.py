"""Create and drop every table registered in Base.metadata."""

from sqlalchemy.ext.asyncio import AsyncEngine

from script.backend.exceptions import DatabaseMigrationError
from script.backend.logs import logger
from script.backend.repository.database.base import Base
from script.backend.repository.database.models import module  # noqa: F401  registers the models


class Migrate:
    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine

    async def create_tables(self) -> None:
        logger.info("Creating tables")
        try:
            async with self._engine.begin() as connection:
                await connection.run_sync(Base.metadata.create_all)
        except Exception as error:
            logger.error(f"Failed to create tables ({type(error).__name__})")
            raise DatabaseMigrationError("create tables") from error
        logger.info(f"Tables created: {len(Base.metadata.tables)}")

    async def drop_tables(self) -> None:
        logger.info("Dropping tables")
        try:
            async with self._engine.begin() as connection:
                await connection.run_sync(Base.metadata.drop_all)
        except Exception as error:
            logger.error(f"Failed to drop tables ({type(error).__name__})")
            raise DatabaseMigrationError("drop tables") from error
        logger.info("Tables dropped")
