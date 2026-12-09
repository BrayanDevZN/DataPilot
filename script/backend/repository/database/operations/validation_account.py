"""Operations on the validation_account table."""

from typing import Any

from sqlalchemy import delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from script.backend.exceptions import DatabaseOperationError
from script.backend.logs import logger
from script.backend.repository.database.models.module import ValidationAccount


class ValidationAccountOperations:
    def __init__(self, session_maker: async_sessionmaker[AsyncSession]) -> None:
        self._session_maker = session_maker

    async def create_validation_account(self, data: dict[str, Any]) -> ValidationAccount:
        logger.info("Creating validation account")
        try:
            async with self._session_maker() as session:
                async with session.begin():
                    validation_account = ValidationAccount(**data)
                    session.add(validation_account)
                    await session.flush()
                    await session.refresh(validation_account)
                    return validation_account
        except Exception as error:
            logger.error(f"Failed to create validation account ({type(error).__name__})")
            raise DatabaseOperationError("create validation account") from error

    async def get_validation_account(self, validation_account_id: int) -> ValidationAccount | None:
        logger.info("Getting validation account")
        try:
            async with self._session_maker() as session:
                async with session.begin():
                    return await session.get(ValidationAccount, validation_account_id)
        except Exception as error:
            logger.error(f"Failed to get validation account ({type(error).__name__})")
            raise DatabaseOperationError("get validation account") from error

    async def get_last_validation_account_by_email(self, email: str) -> ValidationAccount | None:
        logger.info("Getting last validation account by email")
        try:
            async with self._session_maker() as session:
                async with session.begin():
                    statement = (
                        select(ValidationAccount)
                        .where(func.lower(ValidationAccount.email) == email.lower())
                        .order_by(ValidationAccount.validation_id.desc())
                        .limit(1)
                    )
                    return (await session.execute(statement)).scalars().first()
        except Exception as error:
            logger.error(f"Failed to get last validation account by email ({type(error).__name__})")
            raise DatabaseOperationError("get last validation account by email") from error

    async def update_validation_account(self, validation_account_id: int, data: dict[str, Any]) -> ValidationAccount | None:
        logger.info("Updating validation account")
        try:
            async with self._session_maker() as session:
                async with session.begin():
                    statement = (
                        update(ValidationAccount)
                        .where(ValidationAccount.validation_id == validation_account_id)
                        .values(**data)
                        .returning(ValidationAccount)
                    )
                    return (await session.execute(statement)).scalar_one_or_none()
        except Exception as error:
            logger.error(f"Failed to update validation account ({type(error).__name__})")
            raise DatabaseOperationError("update validation account") from error

    async def delete_validation_account(self, validation_account_id: int) -> bool:
        logger.info("Deleting validation account")
        try:
            async with self._session_maker() as session:
                async with session.begin():
                    result = await session.execute(delete(ValidationAccount).where(ValidationAccount.validation_id == validation_account_id))
                    return result.rowcount > 0
        except Exception as error:
            logger.error(f"Failed to delete validation account ({type(error).__name__})")
            raise DatabaseOperationError("delete validation account") from error
