"""HTTP routes for user-owned data sources.

A source is created or replaced from an uploaded file (CSV, JSON, Excel, Parquet) or from a read-only SQL
query on a PostgreSQL database. Sources made from a web address are not available yet.
"""

from datetime import datetime, timedelta

from typing import Annotated

from fastapi import APIRouter, File, Form, HTTPException, Query, UploadFile, status

from script.backend.dependencies import AsideDep, CurrentUser
from script.backend.handles.owned import not_found, owned_data_source
from script.backend.ingestion.module import FileReader, SQLQueryTool
from script.backend.schema.module import (
    DataSourceUpdate, DeleteResponse, SQLDataSourceCreate, SQLDataSourceExecute, SQLDataSourceUpdate,
)

router = APIRouter(prefix="/data-sources", tags=["data-sources"])

reader = FileReader()
sql_tool = SQLQueryTool()
SQL_NAME = "PostgreSQL query"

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


def _sync_times(days: int | None) -> dict:
    now = datetime.now()
    return {"last_synced_at": now, "next_sync_at": now + timedelta(days=days) if days is not None else None}


def _sql_payload(snapshot, database_url: str, query: str, days: int | None) -> dict:
    return {
        "file_name": SQL_NAME,
        "file_data": snapshot.rows,
        "row_count": snapshot.row_count,
        "column_count": snapshot.column_count,
        "source_type": "database",
        "connection_config": {"database_url": database_url},
        "sql_query": query,
        "refresh_interval_days": days,
        **_sync_times(days),
    }


def _database_url(source: dict) -> str | None:
    value = (source.get("connection_config") or {}).get("database_url")
    return str(value).strip() if value else None


@router.post("/sql", status_code=status.HTTP_201_CREATED)
async def create_sql_data_source(data: SQLDataSourceCreate, current_user: CurrentUser, aside: AsideDep):
    database_url = sql_tool.validate_database_url(data.database_url)
    query = sql_tool.validate_query(data.query)
    snapshot = await sql_tool.execute(database_url, query)
    payload = {
        **_sql_payload(snapshot, database_url, query, data.refresh_interval_days),
        "user_id": current_user["user_id"],
        "name": data.name.strip(),
    }
    return {"data_source": await aside.create_data_source(payload)}


@router.patch("/sql")
async def update_sql_data_source(
    data: SQLDataSourceUpdate,
    current_user: CurrentUser,
    aside: AsideDep,
    data_source_id: int = Query(..., gt=0),
):
    source = await owned_data_source(aside, data_source_id, current_user["user_id"])
    database_url = data.database_url if data.database_url is not None else _database_url(source)
    query = data.query if data.query is not None else source.get("sql_query")
    if not database_url or not query:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="The database URL and the query are required")
    days = data.refresh_interval_days if "refresh_interval_days" in data.model_fields_set else source["refresh_interval_days"]

    database_url = sql_tool.validate_database_url(database_url)
    query = sql_tool.validate_query(query)
    snapshot = await sql_tool.execute(database_url, query)
    item = await aside.update_data_source(data_source_id, _sql_payload(snapshot, database_url, query, days))
    if item is None:
        raise not_found("Data source")
    return {"data_source": item}


@router.post("/sql/execute")
async def execute_saved_sql_query(
    data: SQLDataSourceExecute,
    current_user: CurrentUser,
    aside: AsideDep,
    data_source_id: int = Query(..., gt=0),
):
    source = await owned_data_source(aside, data_source_id, current_user["user_id"])
    if source["source_type"] != "database":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="The data source is not a database source")

    database_url = _database_url(source)
    query = data.query or source.get("sql_query")
    if not database_url or not query:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="The source has no connection or no query")

    query = sql_tool.validate_query(query)
    snapshot = await sql_tool.execute(database_url, query)
    save = data.query is not None and data.save_query
    payload = {
        "file_data": snapshot.rows,
        "row_count": snapshot.row_count,
        "column_count": snapshot.column_count,
        **_sync_times(source["refresh_interval_days"]),
        **({"sql_query": query} if save else {}),
    }
    item = await aside.update_data_source(data_source_id, payload)
    if item is None:
        raise not_found("Data source")
    return {"data_source": item, "executed_query": query, "saved_query": query if save else source.get("sql_query")}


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
