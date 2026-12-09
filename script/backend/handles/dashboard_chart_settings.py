"""HTTP routes for dashboard chart settings."""

from fastapi import APIRouter, HTTPException, Query, status

from script.backend.dependencies import AsideDep, CurrentUser
from script.backend.handles.owned import accessible_dashboard, not_found, owned_chart_setting, owned_dashboard
from script.backend.schema.module import (
    DashboardChartSettingsSave,
    DashboardChartSettingsUpdate,
    DeleteResponse,
    ItemList,
)

router = APIRouter(prefix="/dashboard-chart-settings", tags=["dashboard-chart-settings"])


@router.get("/", response_model=ItemList)
async def list_chart_settings(
    current_user: CurrentUser,
    aside: AsideDep,
    dashboard_id: int = Query(..., ge=1),
    limit: int = Query(100, ge=1, le=1000),
    offset: int = Query(0, ge=0),
):
    await owned_dashboard(aside, dashboard_id, current_user["user_id"])
    items = await aside.list_dashboard_chart_settings_by_dashboard(dashboard_id, limit, offset)
    return {"items": items, "count": len(items)}


@router.post("/", status_code=status.HTTP_201_CREATED)
async def save_chart_settings(data: DashboardChartSettingsSave, current_user: CurrentUser, aside: AsideDep):
    """Creates the settings of a chart (or the dashboard default, with no chart_id) or replaces the ones it has.

    The owner and collaborators with "edit" or "full" permission may do it.
    """
    payload = data.model_dump()
    dashboard_id, chart_id = payload.pop("dashboard_id"), payload.pop("chart_id")
    _, access = await accessible_dashboard(aside, dashboard_id, current_user["user_id"])
    if access == "read":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Read-only access")

    if chart_id is not None:
        chart = await aside.get_dashboard_chart(chart_id)
        if chart is None or chart["dashboard_id"] != dashboard_id:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Chart not found in this dashboard")
        current = await aside.get_dashboard_chart_settings_by_chart(chart_id)
    else:
        current = await aside.get_default_dashboard_chart_settings(dashboard_id)

    if current is not None:
        item = await aside.update_dashboard_chart_settings(current["id"], payload)
        if item is not None:
            return item
    return await aside.create_dashboard_chart_settings({**payload, "dashboard_id": dashboard_id, "chart_id": chart_id})


@router.get("/{setting_id}")
async def get_chart_setting(setting_id: int, current_user: CurrentUser, aside: AsideDep):
    return await owned_chart_setting(aside, setting_id, current_user["user_id"])


@router.patch("/")
async def update_chart_setting(
    data: DashboardChartSettingsUpdate,
    current_user: CurrentUser,
    aside: AsideDep,
    setting_id: int = Query(..., gt=0),
):
    await owned_chart_setting(aside, setting_id, current_user["user_id"])

    payload = data.model_dump(exclude_unset=True)
    if not payload:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No editable fields provided")

    item = await aside.update_dashboard_chart_settings(setting_id, payload)
    if item is None:
        raise not_found("Chart setting")
    return item


@router.delete("/", response_model=DeleteResponse)
async def delete_chart_setting(current_user: CurrentUser, aside: AsideDep, setting_id: int = Query(..., gt=0)):
    await owned_chart_setting(aside, setting_id, current_user["user_id"])
    deleted = await aside.delete_dashboard_chart_settings(setting_id)
    return {"deleted": deleted, "id": setting_id if deleted else None}
