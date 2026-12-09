"""Cache-aside for the validation table."""

from typing import Any

from script.backend.logs import logger
from script.backend.repository.aside.base import AsideBase, TableSpec
from script.backend.repository.database.models.module import Validation


SPEC = TableSpec(Validation)


class ValidationAside(AsideBase):
    async def create_validation(self, data: dict[str, Any]) -> dict[str, Any]:
        logger.info("Creating validation (aside)")
        return await self._create(SPEC, self.database.create_validation, data)

    async def get_validation(self, validation_id: int) -> dict[str, Any] | None:
        logger.info("Getting validation (aside)")
        return await self._get(SPEC, "validation_id", validation_id, self.database.get_validation)

    async def delete_validation(self, validation_id: int) -> bool:
        logger.info("Deleting validation (aside)")
        return await self._delete(SPEC, validation_id, self.database.get_validation, self.database.delete_validation)
