"""Cache-aside for the dashboards table."""

from typing import Any
from uuid import UUID

from script.backend.logs import logger
from script.backend.repository.aside.base import AsideBase, TableSpec
from script.backend.repository.database.models.module import Dashboard


SPEC = TableSpec(Dashboard, alt_fields=("public_id",))


class DashboardAside(AsideBase):
    async def create_dashboard(self, data: dict[str, Any]) -> dict[str, Any]:
        logger.info("Creating dashboard (aside)")
        return await self._create(SPEC, self.database.create_dashboard, data)

    async def get_dashboard(self, dashboard_id: int) -> dict[str, Any] | None:
        logger.info("Getting dashboard (aside)")
        return await self._get(SPEC, "id", dashboard_id, self.database.get_dashboard)

    async def get_dashboard_by_public_id(self, public_id: UUID) -> dict[str, Any] | None:
        logger.info("Getting dashboard by public_id (aside)")
        return await self._get(SPEC, "public_id", public_id, self.database.get_dashboard_by_public_id)

    async def update_dashboard(self, dashboard_id: int, data: dict[str, Any]) -> dict[str, Any] | None:
        logger.info("Updating dashboard (aside)")
        return await self._update(SPEC, dashboard_id, data, self.database.get_dashboard, self.database.update_dashboard)

    async def delete_dashboard(self, dashboard_id: int) -> bool:
        logger.info("Deleting dashboard (aside)")
        return await self._delete(SPEC, dashboard_id, self.database.get_dashboard, self.database.delete_dashboard)

    async def list_dashboards_by_user(self, user_id: int, limit: int = 100, offset: int = 0) -> list[dict[str, Any]]:
        logger.info("Listing dashboards by user (aside)")
        return await self._list(SPEC, self.database.list_dashboards_by_user, user_id, limit, offset)
