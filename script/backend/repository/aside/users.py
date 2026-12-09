"""Cache-aside for the users table."""

from typing import Any
from uuid import UUID

from script.backend.logs import logger
from script.backend.repository.aside.base import AsideBase, TableSpec
from script.backend.repository.database.models.module import User


SPEC = TableSpec(User, alt_fields=("public_id", "email", "username"), lower_fields=("email", "username"))


class UserAside(AsideBase):
    async def create_user(self, data: dict[str, Any]) -> dict[str, Any]:
        logger.info("Creating user (aside)")
        return await self._create(SPEC, self.database.create_user, data)

    async def get_user(self, user_id: int) -> dict[str, Any] | None:
        logger.info("Getting user (aside)")
        return await self._get(SPEC, "user_id", user_id, self.database.get_user)

    async def get_user_by_public_id(self, public_id: UUID) -> dict[str, Any] | None:
        logger.info("Getting user by public_id (aside)")
        return await self._get(SPEC, "public_id", public_id, self.database.get_user_by_public_id)

    async def get_user_by_email(self, email: str) -> dict[str, Any] | None:
        logger.info("Getting user by email (aside)")
        return await self._get(SPEC, "email", email, self.database.get_user_by_email)

    async def get_user_by_username(self, username: str) -> dict[str, Any] | None:
        logger.info("Getting user by username (aside)")
        return await self._get(SPEC, "username", username, self.database.get_user_by_username)

    async def update_user(self, user_id: int, data: dict[str, Any]) -> dict[str, Any] | None:
        logger.info("Updating user (aside)")
        return await self._update(SPEC, user_id, data, self.database.get_user, self.database.update_user)

    async def delete_user(self, user_id: int) -> bool:
        logger.info("Deleting user (aside)")
        return await self._delete(SPEC, user_id, self.database.get_user, self.database.delete_user)
