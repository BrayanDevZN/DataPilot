"""Operations on the validation table."""

from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from script.backend.exceptions import DatabaseOperationError
from script.backend.logs import logger
from script.backend.repository.database.models.module import Validation


class ValidationOperations:
    def __init__(self, session_maker: async_sessionmaker[AsyncSession]) -> None:
        self._session_maker = session_maker

    async def create_validation(self, data: dict[str, Any]) -> Validation:
        logger.info("Creating validation")
        try:
            async with self._session_maker() as session:
                async with session.begin():
                    validation = Validation(**data)
                    session.add(validation)
                    await session.flush()
                    await session.refresh(validation)
                    return validation
        except Exception as error:
            logger.error(f"Failed to create validation ({type(error).__name__})")
            raise DatabaseOperationError("create validation") from error

    async def get_validation(self, validation_id: int) -> Validation | None:
        logger.info("Getting validation")
        try:
            async with self._session_maker() as session:
                async with session.begin():
                    return await session.get(Validation, validation_id)
        except Exception as error:
            logger.error(f"Failed to get validation ({type(error).__name__})")
            raise DatabaseOperationError("get validation") from error

    async def get_last_validation_by_user(self, user_id: int) -> Validation | None:
        logger.info("Getting last validation by user")
        try:
            async with self._session_maker() as session:
                async with session.begin():
                    statement = (
                        select(Validation)
                        .where(Validation.user_id == user_id)
                        .order_by(Validation.validation_id.desc())
                        .limit(1)
                    )
                    return (await session.execute(statement)).scalars().first()
        except Exception as error:
            logger.error(f"Failed to get last validation by user ({type(error).__name__})")
            raise DatabaseOperationError("get last validation by user") from error

    async def delete_validation(self, validation_id: int) -> bool:
        logger.info("Deleting validation")
        try:
            async with self._session_maker() as session:
                async with session.begin():
                    result = await session.execute(delete(Validation).where(Validation.validation_id == validation_id))
                    return result.rowcount > 0
        except Exception as error:
            logger.error(f"Failed to delete validation ({type(error).__name__})")
            raise DatabaseOperationError("delete validation") from error

    async def delete_validations_by_user(self, user_id: int) -> int:
        logger.info("Deleting validations by user")
        try:
            async with self._session_maker() as session:
                async with session.begin():
                    result = await session.execute(
                        delete(Validation).where(Validation.user_id == user_id)
                    )
                    return result.rowcount
        except Exception as error:
            logger.error(f"Failed to delete validations by user ({type(error).__name__})")
            raise DatabaseOperationError("delete validations by user") from error
