"""Operations on the users table."""

from typing import Any
from uuid import UUID

from sqlalchemy import delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from script.backend.exceptions import DatabaseOperationError
from script.backend.logs import logger
from script.backend.repository.database.models.module import User


class UserOperations:
    def __init__(self, session_maker: async_sessionmaker[AsyncSession]) -> None:
        self._session_maker = session_maker

    async def create_user(self, data: dict[str, Any]) -> User:
        logger.info("Creating user")
        try:
            async with self._session_maker() as session:
                async with session.begin():
                    user = User(**data)
                    session.add(user)
                    await session.flush()
                    await session.refresh(user)
                    return user
        except Exception as error:
            logger.error(f"Failed to create user ({type(error).__name__})")
            raise DatabaseOperationError("create user") from error

    async def get_user(self, user_id: int) -> User | None:
        logger.info("Getting user")
        try:
            async with self._session_maker() as session:
                async with session.begin():
                    return await session.get(User, user_id)
        except Exception as error:
            logger.error(f"Failed to get user ({type(error).__name__})")
            raise DatabaseOperationError("get user") from error

    async def get_user_by_public_id(self, public_id: UUID) -> User | None:
        logger.info("Getting user by public_id")
        try:
            async with self._session_maker() as session:
                async with session.begin():
                    statement = select(User).where(User.public_id == public_id)
                    return (await session.execute(statement)).scalars().first()
        except Exception as error:
            logger.error(f"Failed to get user by public id ({type(error).__name__})")
            raise DatabaseOperationError("get user by public id") from error

    async def get_user_by_email(self, email: str) -> User | None:
        logger.info("Getting user by email")
        try:
            async with self._session_maker() as session:
                async with session.begin():
                    statement = select(User).where(func.lower(User.email) == email.lower())
                    return (await session.execute(statement)).scalars().first()
        except Exception as error:
            logger.error(f"Failed to get user by email ({type(error).__name__})")
            raise DatabaseOperationError("get user by email") from error

    async def get_user_by_username(self, username: str) -> User | None:
        logger.info("Getting user by username")
        try:
            async with self._session_maker() as session:
                async with session.begin():
                    statement = select(User).where(func.lower(User.username) == username.lower())
                    return (await session.execute(statement)).scalars().first()
        except Exception as error:
            logger.error(f"Failed to get user by username ({type(error).__name__})")
            raise DatabaseOperationError("get user by username") from error

    async def update_user(self, user_id: int, data: dict[str, Any]) -> User | None:
        logger.info("Updating user")
        try:
            async with self._session_maker() as session:
                async with session.begin():
                    statement = (
                        update(User)
                        .where(User.user_id == user_id)
                        .values(**data)
                        .returning(User)
                    )
                    return (await session.execute(statement)).scalar_one_or_none()
        except Exception as error:
            logger.error(f"Failed to update user ({type(error).__name__})")
            raise DatabaseOperationError("update user") from error

    async def delete_user(self, user_id: int) -> bool:
        logger.info("Deleting user")
        try:
            async with self._session_maker() as session:
                async with session.begin():
                    result = await session.execute(delete(User).where(User.user_id == user_id))
                    return result.rowcount > 0
        except Exception as error:
            logger.error(f"Failed to delete user ({type(error).__name__})")
            raise DatabaseOperationError("delete user") from error
