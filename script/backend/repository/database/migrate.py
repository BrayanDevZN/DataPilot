"""Create and drop every table registered in Base.metadata."""

from sqlalchemy import inspect, text
from sqlalchemy.ext.asyncio import AsyncEngine
from sqlalchemy.schema import CreateColumn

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
                await connection.run_sync(self._add_missing_columns)
        except Exception as error:
            logger.error(f"Failed to create tables ({type(error).__name__})")
            raise DatabaseMigrationError("create tables") from error
        logger.info(f"Tables created: {len(Base.metadata.tables)}")

    @staticmethod
    def _add_missing_columns(connection) -> None:
        """create_all never changes a table that exists: add the columns the models gained since (when safe to add)."""
        inspector = inspect(connection)
        for table in Base.metadata.sorted_tables:
            existing = {column["name"] for column in inspector.get_columns(table.name)}
            for column in table.columns:
                if column.name in existing:
                    continue
                if not column.nullable and column.server_default is None:
                    logger.warning(f"Column {table.name}.{column.name} is missing and cannot be added automatically")
                    continue
                connection.execute(
                    text(f"ALTER TABLE {table.name} ADD COLUMN {CreateColumn(column).compile(dialect=connection.dialect)}")
                )
                logger.info(f"Column added: {table.name}.{column.name}")

    async def drop_tables(self) -> None:
        logger.info("Dropping tables")
        try:
            async with self._engine.begin() as connection:
                await connection.run_sync(Base.metadata.drop_all)
        except Exception as error:
            logger.error(f"Failed to drop tables ({type(error).__name__})")
            raise DatabaseMigrationError("drop tables") from error
        logger.info("Tables dropped")
