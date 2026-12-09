"""HTTP routes for dashboard charts."""

from fastapi import APIRouter, HTTPException, Query, status

from script.backend.handles.dependencies import AsideDep, CurrentUser
from script.backend.handles.owned import not_found, owned_chart, owned_dashboard
from script.backend.schema.module import DashboardChartCreate, DashboardChartUpdate, DeleteResponse, ItemList

router = APIRouter(prefix="/dashboard-charts", tags=["dashboard-charts"])


@router.get("/", response_model=ItemList)
async def list_dashboard_charts(
    current_user: CurrentUser,
    aside: AsideDep,
    dashboard_id: int = Query(..., ge=1),
    limit: int = Query(100, ge=1, le=1000),
    offset: int = Query(0, ge=0),
):
    await owned_dashboard(aside, dashboard_id, current_user["user_id"])
    items = await aside.list_dashboard_charts_by_dashboard(dashboard_id, limit, offset)
    return {"items": items, "count": len(items)}


@router.post("/", status_code=status.HTTP_201_CREATED)
async def create_dashboard_chart(data: DashboardChartCreate, current_user: CurrentUser, aside: AsideDep):
    await owned_dashboard(aside, data.dashboard_id, current_user["user_id"])
    return await aside.create_dashboard_chart(data.model_dump())


@router.get("/{chart_id}")
async def get_dashboard_chart(chart_id: int, current_user: CurrentUser, aside: AsideDep):
    return await owned_chart(aside, chart_id, current_user["user_id"])


@router.patch("/")
async def update_dashboard_chart(
    data: DashboardChartUpdate,
    current_user: CurrentUser,
    aside: AsideDep,
    chart_id: int = Query(..., gt=0),
):
    await owned_chart(aside, chart_id, current_user["user_id"])

    payload = data.model_dump(exclude_unset=True)
    if not payload:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No editable fields provided")

    item = await aside.update_dashboard_chart(chart_id, payload)
    if item is None:
        raise not_found("Chart")
    return item


@router.delete("/", response_model=DeleteResponse)
async def delete_dashboard_chart(current_user: CurrentUser, aside: AsideDep, chart_id: int = Query(..., gt=0)):
    await owned_chart(aside, chart_id, current_user["user_id"])
    deleted = await aside.delete_dashboard_chart(chart_id)
    return {"deleted": deleted, "id": chart_id if deleted else None}
