"""HTTP routes for user-owned data sources.

Creating a source from a file or an SQL query, and refreshing one, need the ingestion service
that the new backend does not have yet; only reading, renaming, scheduling and deleting are here.
"""

from datetime import datetime, timedelta

from fastapi import APIRouter, Query, status

from script.backend.handles.dependencies import AsideDep, CurrentUser
from script.backend.handles.owned import not_found, owned_data_source
from script.backend.schema.module import DataSourceUpdate, DeleteResponse

router = APIRouter(prefix="/data-sources", tags=["data-sources"])

MAX_DASHBOARDS = 1000
SCHEDULED_TYPES = {"database", "web"}


@router.get("/")
async def list_data_sources(
    current_user: CurrentUser,
    aside: AsideDep,
    limit: int = Query(100, ge=1, le=1000),
    offset: int = Query(0, ge=0),
):
    items = await aside.list_data_sources_by_user(current_user["user_id"], limit, offset)
    return {"data_sources": items, "count": len(items)}


@router.get("/linked-dashboards")
async def get_linked_dashboards(
    current_user: CurrentUser,
    aside: AsideDep,
    data_source_id: int = Query(..., gt=0),
):
    await owned_data_source(aside, data_source_id, current_user["user_id"])

    dashboards = await aside.list_dashboards_by_user(current_user["user_id"], MAX_DASHBOARDS)
    linked = [item for item in dashboards if item["data_source_id"] == data_source_id]
    return {"dashboards": linked, "count": len(linked)}


@router.get("/{data_source_id}")
async def get_data_source(data_source_id: int, current_user: CurrentUser, aside: AsideDep):
    return {"data_source": await owned_data_source(aside, data_source_id, current_user["user_id"])}


@router.patch("/")
async def update_data_source_metadata(
    data: DataSourceUpdate,
    current_user: CurrentUser,
    aside: AsideDep,
    data_source_id: int = Query(..., gt=0),
):
    source = await owned_data_source(aside, data_source_id, current_user["user_id"])

    payload = data.model_dump(exclude_unset=True)
    if "refresh_interval_days" in payload:
        days = payload["refresh_interval_days"]
        scheduled = days is not None and source["source_type"] in SCHEDULED_TYPES
        payload["next_sync_at"] = datetime.now() + timedelta(days=days) if scheduled else None

    item = await aside.update_data_source(data_source_id, payload)
    if item is None:
        raise not_found("Data source")
    return {"data_source": item}


@router.delete("/", status_code=status.HTTP_202_ACCEPTED, response_model=DeleteResponse)
async def delete_data_source(current_user: CurrentUser, aside: AsideDep, data_source_id: int = Query(..., gt=0)):
    await owned_data_source(aside, data_source_id, current_user["user_id"])
    deleted = await aside.delete_data_source(data_source_id)
    return {"deleted": deleted, "id": data_source_id if deleted else None}
