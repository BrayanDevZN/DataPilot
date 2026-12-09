"""HTTP routes for user-owned data sources.

A source is created or replaced from an uploaded file (CSV, JSON, Excel, Parquet). Sources made from an
SQL query or a web address are not available yet, so only files can be created here.
"""

from datetime import datetime, timedelta

from typing import Annotated

from fastapi import APIRouter, File, Form, Query, UploadFile, status

from script.backend.dependencies import AsideDep, CurrentUser
from script.backend.handles.owned import not_found, owned_data_source
from script.backend.ingestion.module import FileReader
from script.backend.schema.module import DataSourceUpdate, DeleteResponse

router = APIRouter(prefix="/data-sources", tags=["data-sources"])

reader = FileReader()

MAX_DASHBOARDS = 1000
SCHEDULED_TYPES = {"database", "web"}


def _file_payload(filename: str, snapshot) -> dict:
    return {
        "file_name": filename,
        "file_data": snapshot.rows,
        "row_count": snapshot.row_count,
        "column_count": snapshot.column_count,
        "source_type": "file",
        "connection_config": {},
        "sql_query": None,
        "refresh_interval_days": None,
        "last_synced_at": None,
        "next_sync_at": None,
    }


async def _read_upload(file: UploadFile) -> tuple[str, object]:
    filename = file.filename or "dataset"
    try:
        content = await file.read()
    finally:
        await file.close()
    return filename, await reader.read(filename, content)


@router.post("/file", status_code=status.HTTP_201_CREATED)
async def create_file_data_source(
    name: Annotated[str, Form(min_length=1, max_length=300)],
    file: Annotated[UploadFile, File()],
    current_user: CurrentUser,
    aside: AsideDep,
):
    filename, snapshot = await _read_upload(file)
    payload = {**_file_payload(filename, snapshot), "user_id": current_user["user_id"], "name": name.strip()}
    return {"data_source": await aside.create_data_source(payload)}


@router.patch("/file")
async def update_file_data_source(
    file: Annotated[UploadFile, File()],
    current_user: CurrentUser,
    aside: AsideDep,
    data_source_id: int = Query(..., gt=0),
    name: Annotated[str | None, Form(max_length=300)] = None,
):
    await owned_data_source(aside, data_source_id, current_user["user_id"])
    filename, snapshot = await _read_upload(file)
    payload = _file_payload(filename, snapshot)
    if name is not None and name.strip():
        payload["name"] = name.strip()
    item = await aside.update_data_source(data_source_id, payload)
    if item is None:
        raise not_found("Data source")
    return {"data_source": item}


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
