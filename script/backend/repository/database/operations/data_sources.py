"""Operations on the data_sources table."""

from typing import Any

from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from script.backend.exceptions import DatabaseOperationError
from script.backend.logs import logger
from script.backend.repository.database.models.module import DataSource


class DataSourceOperations:
    def __init__(self, session_maker: async_sessionmaker[AsyncSession]) -> None:
        self._session_maker = session_maker

    async def create_data_source(self, data: dict[str, Any]) -> DataSource:
        logger.info("Creating data source")
        try:
            async with self._session_maker() as session:
                async with session.begin():
                    data_source = DataSource(**data)
                    session.add(data_source)
                    await session.flush()
                    await session.refresh(data_source)
                    return data_source
        except Exception as error:
            logger.error(f"Failed to create data source ({type(error).__name__})")
            raise DatabaseOperationError("create data source") from error

    async def get_data_source(self, data_source_id: int) -> DataSource | None:
        logger.info("Getting data source")
        try:
            async with self._session_maker() as session:
                async with session.begin():
                    return await session.get(DataSource, data_source_id)
        except Exception as error:
            logger.error(f"Failed to get data source ({type(error).__name__})")
            raise DatabaseOperationError("get data source") from error

    async def list_data_sources_by_user(
        self, user_id: int, limit: int = 100, offset: int = 0
    ) -> list[DataSource]:
        logger.info("Listing data sources by user")
        try:
            async with self._session_maker() as session:
                async with session.begin():
                    statement = (
                        select(DataSource)
                        .where(DataSource.user_id == user_id)
                        .order_by(DataSource.id)
                        .limit(limit)
                        .offset(offset)
                    )
                    return list((await session.execute(statement)).scalars().all())
        except Exception as error:
            logger.error(f"Failed to list data sources by user ({type(error).__name__})")
            raise DatabaseOperationError("list data sources by user") from error

    async def update_data_source(self, data_source_id: int, data: dict[str, Any]) -> DataSource | None:
        logger.info("Updating data source")
        try:
            async with self._session_maker() as session:
                async with session.begin():
                    statement = (
                        update(DataSource)
                        .where(DataSource.id == data_source_id)
                        .values(**data)
                        .returning(DataSource)
                    )
                    return (await session.execute(statement)).scalar_one_or_none()
        except Exception as error:
            logger.error(f"Failed to update data source ({type(error).__name__})")
            raise DatabaseOperationError("update data source") from error

    async def delete_data_source(self, data_source_id: int) -> bool:
        logger.info("Deleting data source")
        try:
            async with self._session_maker() as session:
                async with session.begin():
                    result = await session.execute(delete(DataSource).where(DataSource.id == data_source_id))
                    return result.rowcount > 0
        except Exception as error:
            logger.error(f"Failed to delete data source ({type(error).__name__})")
            raise DatabaseOperationError("delete data source") from error
