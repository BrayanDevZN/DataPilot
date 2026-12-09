"""HTTP routes for dashboard collaborations."""

from typing import Any

from fastapi import APIRouter, HTTPException, Query, status

from script.backend.dependencies import AsideDep, CurrentUser
from script.backend.handles.owned import not_found, owned_dashboard
from script.backend.repository.aside.manage import Aside
from script.backend.schema.module import (
    DashboardCollaborationCreate,
    DashboardCollaborationRespond,
    DashboardCollaborationUpdate,
    DeleteResponse,
    ItemList,
)

router = APIRouter(prefix="/dashboard-collaborations", tags=["dashboard-collaborations"])

MAX_PER_DASHBOARD = 1000


async def _owned_collaboration(aside: Aside, collaboration_id: int, user_id: int) -> dict[str, Any]:
    item = await aside.get_dashboard_collaboration(collaboration_id)
    if item is None or item["owner_user_id"] != user_id:
        raise not_found("Collaboration")
    return item


async def _person(aside: Aside, user_id: int) -> dict[str, Any] | None:
    user = await aside.get_user(user_id)
    if user is None:
        return None
    return {key: user[key] for key in ("user_id", "name", "username", "profile_image")}


async def _with_people(aside: Aside, item: dict[str, Any]) -> dict[str, Any]:
    """The collaboration with who owns and who collaborates, and the title of the dashboard."""
    dashboard = await aside.get_dashboard(item["dashboard_id"])
    return {
        **item,
        "owner": await _person(aside, item["owner_user_id"]),
        "collaborator": await _person(aside, item["collaborator_user_id"]),
        "dashboard_title": dashboard["title"] if dashboard else None,
    }


@router.get("/", response_model=ItemList)
async def list_collaborations(
    current_user: CurrentUser,
    aside: AsideDep,
    dashboard_id: int | None = Query(None, ge=1),
    limit: int = Query(100, ge=1, le=1000),
    offset: int = Query(0, ge=0),
):
    """The collaborations the user owns and the ones the user was invited to."""
    user_id = current_user["user_id"]
    owned = await aside.list_dashboard_collaborations_by_owner(user_id, limit, offset)
    received = await aside.list_dashboard_collaborations_by_collaborator(user_id, limit, offset)

    items = {item["id"]: item for item in [*owned, *received]}
    if dashboard_id is not None:
        items = {key: item for key, item in items.items() if item["dashboard_id"] == dashboard_id}
    enriched = [await _with_people(aside, item) for item in items.values()]
    return {"items": enriched, "count": len(enriched)}


@router.post("/", status_code=status.HTTP_201_CREATED)
async def create_collaboration(data: DashboardCollaborationCreate, current_user: CurrentUser, aside: AsideDep):
    """Invites a user; inviting the same user again resets the invitation to pending with the new permission."""
    user_id = current_user["user_id"]
    await owned_dashboard(aside, data.dashboard_id, user_id)

    if await aside.get_user(data.collaborator_user_id) is None:
        raise not_found("Collaborator user")
    if data.collaborator_user_id == user_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="You cannot invite yourself")

    invitations = await aside.list_dashboard_collaborations_by_dashboard(data.dashboard_id, MAX_PER_DASHBOARD)
    existing = next((item for item in invitations if item["collaborator_user_id"] == data.collaborator_user_id), None)

    if existing is not None:
        item = await aside.update_dashboard_collaboration(
            existing["id"], {"permission": data.permission, "status": "pending"}
        )
        if item is not None:
            return item
    return await aside.create_dashboard_collaboration({
        "dashboard_id": data.dashboard_id,
        "owner_user_id": user_id,
        "collaborator_user_id": data.collaborator_user_id,
        "permission": data.permission,
        "status": "pending",
    })


@router.get("/{collaboration_id}")
async def get_collaboration(collaboration_id: int, current_user: CurrentUser, aside: AsideDep):
    item = await aside.get_dashboard_collaboration(collaboration_id)
    if item is None or current_user["user_id"] not in (item["owner_user_id"], item["collaborator_user_id"]):
        raise not_found("Collaboration")
    return item


@router.patch("/")
async def update_collaboration(
    data: DashboardCollaborationUpdate,
    current_user: CurrentUser,
    aside: AsideDep,
    collaboration_id: int = Query(..., gt=0),
):
    await _owned_collaboration(aside, collaboration_id, current_user["user_id"])

    item = await aside.update_dashboard_collaboration(collaboration_id, {"permission": data.permission})
    if item is None:
        raise not_found("Collaboration")
    return item


@router.post("/respond")
async def respond_collaboration(
    data: DashboardCollaborationRespond,
    current_user: CurrentUser,
    aside: AsideDep,
    collaboration_id: int = Query(..., gt=0),
):
    item = await aside.get_dashboard_collaboration(collaboration_id)
    if item is None or item["collaborator_user_id"] != current_user["user_id"] or item["status"] != "pending":
        raise not_found("Pending collaboration")

    updated = await aside.update_dashboard_collaboration(collaboration_id, {"status": data.response})
    if updated is None:
        raise not_found("Pending collaboration")
    return updated


@router.delete("/", response_model=DeleteResponse)
async def delete_collaboration(current_user: CurrentUser, aside: AsideDep, collaboration_id: int = Query(..., gt=0)):
    """The owner removes anyone's access; a collaborator removes their own."""
    item = await aside.get_dashboard_collaboration(collaboration_id)
    if item is None or current_user["user_id"] not in (item["owner_user_id"], item["collaborator_user_id"]):
        raise not_found("Collaboration")
    deleted = await aside.delete_dashboard_collaboration(collaboration_id)
    return {"deleted": deleted, "id": collaboration_id if deleted else None}
