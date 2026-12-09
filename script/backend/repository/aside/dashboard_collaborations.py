"""Cache-aside for the dashboard_collaborations table."""

from typing import Any

from script.backend.logs import logger
from script.backend.repository.aside.base import AsideBase, TableSpec
from script.backend.repository.database.models.module import DashboardCollaboration


SPEC = TableSpec(DashboardCollaboration)


class DashboardCollaborationAside(AsideBase):
    async def create_dashboard_collaboration(self, data: dict[str, Any]) -> dict[str, Any]:
        logger.info("Creating dashboard collaboration (aside)")
        return await self._create(SPEC, self.database.create_dashboard_collaboration, data)

    async def get_dashboard_collaboration(self, dashboard_collaboration_id: int) -> dict[str, Any] | None:
        logger.info("Getting dashboard collaboration (aside)")
        return await self._get(SPEC, "id", dashboard_collaboration_id, self.database.get_dashboard_collaboration)

    async def update_dashboard_collaboration(self, dashboard_collaboration_id: int, data: dict[str, Any]) -> dict[str, Any] | None:
        logger.info("Updating dashboard collaboration (aside)")
        return await self._update(SPEC, dashboard_collaboration_id, data, self.database.get_dashboard_collaboration, self.database.update_dashboard_collaboration)

    async def delete_dashboard_collaboration(self, dashboard_collaboration_id: int) -> bool:
        logger.info("Deleting dashboard collaboration (aside)")
        return await self._delete(SPEC, dashboard_collaboration_id, self.database.get_dashboard_collaboration, self.database.delete_dashboard_collaboration)
