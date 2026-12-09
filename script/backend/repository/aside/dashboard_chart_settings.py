"""Cache-aside for the dashboard_chart_settings table."""

from typing import Any

from script.backend.logs import logger
from script.backend.repository.aside.base import AsideBase, TableSpec
from script.backend.repository.database.models.module import DashboardChartSettings


SPEC = TableSpec(DashboardChartSettings, alt_fields=("chart_id",))


class DashboardChartSettingsAside(AsideBase):
    async def create_dashboard_chart_settings(self, data: dict[str, Any]) -> dict[str, Any]:
        logger.info("Creating dashboard chart settings (aside)")
        return await self._create(SPEC, self.database.create_dashboard_chart_settings, data)

    async def get_dashboard_chart_settings(self, dashboard_chart_settings_id: int) -> dict[str, Any] | None:
        logger.info("Getting dashboard chart settings (aside)")
        return await self._get(SPEC, "id", dashboard_chart_settings_id, self.database.get_dashboard_chart_settings)

    async def get_dashboard_chart_settings_by_chart(self, chart_id: int) -> dict[str, Any] | None:
        logger.info("Getting dashboard chart settings by chart_id (aside)")
        return await self._get(SPEC, "chart_id", chart_id, self.database.get_dashboard_chart_settings_by_chart)

    async def update_dashboard_chart_settings(self, dashboard_chart_settings_id: int, data: dict[str, Any]) -> dict[str, Any] | None:
        logger.info("Updating dashboard chart settings (aside)")
        return await self._update(SPEC, dashboard_chart_settings_id, data, self.database.get_dashboard_chart_settings, self.database.update_dashboard_chart_settings)

    async def delete_dashboard_chart_settings(self, dashboard_chart_settings_id: int) -> bool:
        logger.info("Deleting dashboard chart settings (aside)")
        return await self._delete(SPEC, dashboard_chart_settings_id, self.database.get_dashboard_chart_settings, self.database.delete_dashboard_chart_settings)

    async def get_default_dashboard_chart_settings(self, dashboard_id: int) -> dict[str, Any] | None:
        logger.info("Getting the default dashboard chart settings (aside)")
        item = await self.database.get_default_dashboard_chart_settings(dashboard_id)
        return None if item is None else self._to_record(SPEC, item)

    async def list_dashboard_chart_settings_by_dashboard(
        self, dashboard_id: int, limit: int = 100, offset: int = 0
    ) -> list[dict[str, Any]]:
        logger.info("Listing dashboard chart settings by dashboard (aside)")
        return await self._list(SPEC, self.database.list_dashboard_chart_settings_by_dashboard, dashboard_id, limit, offset)
