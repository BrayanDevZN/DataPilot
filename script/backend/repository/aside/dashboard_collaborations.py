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

    async def list_dashboard_collaborations_by_dashboard(
        self, dashboard_id: int, limit: int = 100, offset: int = 0
    ) -> list[dict[str, Any]]:
        logger.info("Listing dashboard collaborations by dashboard (aside)")
        return await self._list(SPEC, self.database.list_dashboard_collaborations_by_dashboard, dashboard_id, limit, offset)

    async def list_dashboard_collaborations_by_collaborator(
        self, collaborator_user_id: int, limit: int = 100, offset: int = 0
    ) -> list[dict[str, Any]]:
        logger.info("Listing dashboard collaborations by collaborator (aside)")
        return await self._list(
            SPEC, self.database.list_dashboard_collaborations_by_collaborator, collaborator_user_id, limit, offset
        )

    async def list_dashboard_collaborations_by_owner(
        self, owner_user_id: int, limit: int = 100, offset: int = 0
    ) -> list[dict[str, Any]]:
        logger.info("Listing dashboard collaborations by owner (aside)")
        return await self._list(SPEC, self.database.list_dashboard_collaborations_by_owner, owner_user_id, limit, offset)
