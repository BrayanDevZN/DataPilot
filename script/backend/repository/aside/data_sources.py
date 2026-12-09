"""Cache-aside for the data_sources table."""

from typing import Any

from script.backend.logs import logger
from script.backend.repository.aside.base import AsideBase, TableSpec
from script.backend.repository.database.models.module import DataSource


SPEC = TableSpec(DataSource)


class DataSourceAside(AsideBase):
    async def create_data_source(self, data: dict[str, Any]) -> dict[str, Any]:
        logger.info("Creating data source (aside)")
        return await self._create(SPEC, self.database.create_data_source, data)

    async def get_data_source(self, data_source_id: int) -> dict[str, Any] | None:
        logger.info("Getting data source (aside)")
        return await self._get(SPEC, "id", data_source_id, self.database.get_data_source)

    async def update_data_source(self, data_source_id: int, data: dict[str, Any]) -> dict[str, Any] | None:
        logger.info("Updating data source (aside)")
        return await self._update(SPEC, data_source_id, data, self.database.get_data_source, self.database.update_data_source)

    async def delete_data_source(self, data_source_id: int) -> bool:
        logger.info("Deleting data source (aside)")
        return await self._delete(SPEC, data_source_id, self.database.get_data_source, self.database.delete_data_source)

    async def list_data_sources_by_user(self, user_id: int, limit: int = 100, offset: int = 0) -> list[dict[str, Any]]:
        logger.info("Listing data sources by user (aside)")
        return await self._list(SPEC, self.database.list_data_sources_by_user, user_id, limit, offset)
