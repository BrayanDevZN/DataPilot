"""Cache-aside for the validation_account table."""

from typing import Any

from script.backend.logs import logger
from script.backend.repository.aside.base import AsideBase, TableSpec
from script.backend.repository.database.models.module import ValidationAccount


SPEC = TableSpec(ValidationAccount)


class ValidationAccountAside(AsideBase):
    async def create_validation_account(self, data: dict[str, Any]) -> dict[str, Any]:
        logger.info("Creating validation account (aside)")
        return await self._create(SPEC, self.database.create_validation_account, data)

    async def get_validation_account(self, validation_account_id: int) -> dict[str, Any] | None:
        logger.info("Getting validation account (aside)")
        return await self._get(SPEC, "validation_id", validation_account_id, self.database.get_validation_account)

    async def update_validation_account(self, validation_account_id: int, data: dict[str, Any]) -> dict[str, Any] | None:
        logger.info("Updating validation account (aside)")
        return await self._update(SPEC, validation_account_id, data, self.database.get_validation_account, self.database.update_validation_account)

    async def delete_validation_account(self, validation_account_id: int) -> bool:
        logger.info("Deleting validation account (aside)")
        return await self._delete(SPEC, validation_account_id, self.database.get_validation_account, self.database.delete_validation_account)
