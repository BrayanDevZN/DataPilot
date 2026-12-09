"""Cache-aside for the dashboard_charts table."""

from typing import Any

from script.backend.logs import logger
from script.backend.repository.aside.base import AsideBase, TableSpec
from script.backend.repository.database.models.module import DashboardChart


SPEC = TableSpec(DashboardChart)


class DashboardChartAside(AsideBase):
    async def create_dashboard_chart(self, data: dict[str, Any]) -> dict[str, Any]:
        logger.info("Creating dashboard chart (aside)")
        return await self._create(SPEC, self.database.create_dashboard_chart, data)

    async def get_dashboard_chart(self, dashboard_chart_id: int) -> dict[str, Any] | None:
        logger.info("Getting dashboard chart (aside)")
        return await self._get(SPEC, "id", dashboard_chart_id, self.database.get_dashboard_chart)

    async def update_dashboard_chart(self, dashboard_chart_id: int, data: dict[str, Any]) -> dict[str, Any] | None:
        logger.info("Updating dashboard chart (aside)")
        return await self._update(SPEC, dashboard_chart_id, data, self.database.get_dashboard_chart, self.database.update_dashboard_chart)

    async def delete_dashboard_chart(self, dashboard_chart_id: int) -> bool:
        logger.info("Deleting dashboard chart (aside)")
        return await self._delete(SPEC, dashboard_chart_id, self.database.get_dashboard_chart, self.database.delete_dashboard_chart)
