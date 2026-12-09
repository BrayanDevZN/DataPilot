"""Async SQLAlchemy engine creation and connection check."""

import asyncio

from sqlalchemy import event, text
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from script.backend.exceptions import DatabaseConnectionError
from script.backend.logs import logger

RETRIES = 3
RETRY_DELAY = 1


class DatabaseEngine:
    def __init__(self, url: str) -> None:
        # The url is only handed to the engine; it is never stored or logged here.
        self._engine = self._create_engine(url)

    def _create_engine(self, url: str) -> AsyncEngine:
        engine = create_async_engine(url)
        if engine.dialect.name == "sqlite":
            # SQLite ignores foreign keys unless asked: without this, deleting a conversation leaves its messages
            # behind and a new conversation that reuses the id shows them.
            event.listen(engine.sync_engine, "connect", self._enable_foreign_keys)
        logger.info(f"Engine created for dialect {engine.dialect.name}")
        return engine

    @staticmethod
    def _enable_foreign_keys(connection, _record) -> None:
        cursor = connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    async def _remove_orphans(self) -> None:
        """Deletes the rows left behind (before foreign keys were on) by a parent deleted with ON DELETE CASCADE."""
        if self._engine.dialect.name != "sqlite":
            return
        try:
            async with self._engine.begin() as connection:
                violations = (await connection.execute(text("PRAGMA foreign_key_check"))).all()
                cascades: dict[str, set[int]] = {}
                removed = 0
                for table, rowid, _parent, fk_id in violations:
                    if table not in cascades:
                        keys = (await connection.execute(text(f'PRAGMA foreign_key_list("{table}")'))).all()
                        cascades[table] = {key[0] for key in keys if str(key[6]).upper() == "CASCADE"}
                    if rowid is not None and fk_id in cascades[table]:
                        await connection.execute(text(f'DELETE FROM "{table}" WHERE rowid = :rowid'), {"rowid": rowid})
                        removed += 1
            if removed:
                logger.warning(f"Removed {removed} orphan rows left by deleted parents")
        except Exception as error:
            logger.warning(f"Could not check orphan rows ({type(error).__name__})")

    async def _test_connection(self) -> None:
        for attempt in range(1, RETRIES + 1):
            try:
                async with self._engine.connect() as connection:
                    await connection.execute(text("SELECT 1"))
            except Exception as error:
                logger.warning(
                    f"Connection attempt {attempt}/{RETRIES} failed ({type(error).__name__})"
                )
                if attempt < RETRIES:
                    await asyncio.sleep(RETRY_DELAY)
                continue

            logger.info(f"Database connection tested on attempt {attempt}")
            return

        await self._engine.dispose()
        logger.error(f"Database connection failed after {RETRIES} attempts")
        raise DatabaseConnectionError(RETRIES)

    async def run(self) -> AsyncEngine:
        await self._test_connection()
        await self._remove_orphans()
        return self._engine
