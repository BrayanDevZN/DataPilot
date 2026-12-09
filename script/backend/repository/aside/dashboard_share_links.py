"""Cache-aside for the dashboard_share_links table."""

from typing import Any

from script.backend.logs import logger
from script.backend.repository.aside.base import AsideBase, TableSpec
from script.backend.repository.database.models.module import DashboardShareLink


SPEC = TableSpec(DashboardShareLink, alt_fields=("token",))


class DashboardShareLinkAside(AsideBase):
    async def create_dashboard_share_link(self, data: dict[str, Any]) -> dict[str, Any]:
        logger.info("Creating dashboard share link (aside)")
        return await self._create(SPEC, self.database.create_dashboard_share_link, data)

    async def get_dashboard_share_link(self, link_id: int) -> dict[str, Any] | None:
        logger.info("Getting dashboard share link (aside)")
        return await self._get(SPEC, "id", link_id, self.database.get_dashboard_share_link)

    async def get_dashboard_share_link_by_token(self, token: str) -> dict[str, Any] | None:
        logger.info("Getting dashboard share link by token (aside)")
        return await self._get(SPEC, "token", token, self.database.get_dashboard_share_link_by_token)

    async def list_dashboard_share_links_by_dashboard(
        self, dashboard_id: int, limit: int = 100, offset: int = 0
    ) -> list[dict[str, Any]]:
        logger.info("Listing dashboard share links by dashboard (aside)")
        return await self._list(SPEC, self.database.list_dashboard_share_links_by_dashboard, dashboard_id, limit, offset)

    async def count_dashboard_share_link_use(self, link: dict[str, Any]) -> None:
        logger.info("Counting a share link use (aside)")
        await self.database.count_dashboard_share_link_use(link["id"])
        await self._cache_delete(SPEC, link)  # the cached copy has the old count

    async def delete_dashboard_share_link(self, link_id: int) -> bool:
        logger.info("Deleting dashboard share link (aside)")
        return await self._delete(SPEC, link_id, self.database.get_dashboard_share_link, self.database.delete_dashboard_share_link)
