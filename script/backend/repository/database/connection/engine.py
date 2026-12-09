"""Async SQLAlchemy engine creation and connection check."""

import asyncio

from sqlalchemy import text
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
        logger.info(f"Engine created for dialect {engine.dialect.name}")
        return engine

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
        return self._engine
