"""HTTP routes for user dashboards."""

from fastapi import APIRouter, HTTPException, Query, status

from script.backend.handles.dependencies import AsideDep, CurrentUser
from script.backend.handles.owned import not_found, owned_dashboard, owned_data_source
from script.backend.repository.aside.manage import Aside
from script.backend.schema.module import DashboardCreate, DashboardUpdate, DeleteResponse, ItemList

router = APIRouter(prefix="/dashboards", tags=["dashboards"])

MAX_CHILDREN = 1000


async def _validate_source(aside: Aside, source_id: int | None, user_id: int) -> None:
    if source_id is None:
        return
    try:
        await owned_data_source(aside, source_id, user_id)
    except HTTPException:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Data source does not belong to the current user"
        ) from None


@router.get("/", response_model=ItemList)
async def list_dashboards(
    current_user: CurrentUser,
    aside: AsideDep,
    limit: int = Query(100, ge=1, le=1000),
    offset: int = Query(0, ge=0),
):
    items = await aside.list_dashboards_by_user(current_user["user_id"], limit, offset)
    return {"items": items, "count": len(items)}


@router.post("/", status_code=status.HTTP_201_CREATED)
async def create_dashboard(data: DashboardCreate, current_user: CurrentUser, aside: AsideDep):
    payload = data.model_dump()
    await _validate_source(aside, payload.get("data_source_id"), current_user["user_id"])

    payload["user_id"] = current_user["user_id"]
    return await aside.create_dashboard(payload)


@router.get("/{dashboard_id}")
async def get_dashboard(dashboard_id: int, current_user: CurrentUser, aside: AsideDep):
    dashboard = await owned_dashboard(aside, dashboard_id, current_user["user_id"])

    charts = await aside.list_dashboard_charts_by_dashboard(dashboard_id, MAX_CHILDREN)
    settings = await aside.list_dashboard_chart_settings_by_dashboard(dashboard_id, MAX_CHILDREN)
    return {**dashboard, "charts": charts, "chart_settings": settings}


@router.patch("/")
async def update_dashboard(
    data: DashboardUpdate,
    current_user: CurrentUser,
    aside: AsideDep,
    dashboard_id: int = Query(..., gt=0),
):
    await owned_dashboard(aside, dashboard_id, current_user["user_id"])

    payload = data.model_dump(exclude_unset=True)
    if not payload:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No editable fields provided")
    if "data_source_id" in payload:
        await _validate_source(aside, payload["data_source_id"], current_user["user_id"])

    item = await aside.update_dashboard(dashboard_id, payload)
    if item is None:
        raise not_found("Dashboard")
    return item


@router.delete("/", status_code=status.HTTP_202_ACCEPTED, response_model=DeleteResponse)
async def delete_dashboard(current_user: CurrentUser, aside: AsideDep, dashboard_id: int = Query(..., gt=0)):
    await owned_dashboard(aside, dashboard_id, current_user["user_id"])
    deleted = await aside.delete_dashboard(dashboard_id)
    return {"deleted": deleted, "id": dashboard_id if deleted else None}
