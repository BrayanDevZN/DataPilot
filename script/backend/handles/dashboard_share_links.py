"""HTTP routes for dashboard share links: the owner makes and revokes them, anyone logged in can join through one."""

import secrets
from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import APIRouter, HTTPException, Query, status

from script.backend.dependencies import AsideDep, CurrentUser
from script.backend.handles.owned import not_found, notify, owned_dashboard
from script.backend.logs import logger
from script.backend.repository.aside.manage import Aside
from script.backend.schema.module import DashboardShareLinkCreate, DashboardShareLinkJoin, DeleteResponse, ItemList

PERMISSIONS = {"read": "visualizar", "edit": "editar", "full": "controle total"}
RANK = {"read": 0, "edit": 1, "full": 2}
MAX_LINKS_PER_DASHBOARD = 20

router = APIRouter(prefix="/dashboard-share-links", tags=["dashboard-share-links"])


def _now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)  # the columns hold UTC without a zone


def _expired(link: dict[str, Any]) -> bool:
    return link["expires_at"] is not None and link["expires_at"] <= _now()


async def _usable_link(aside: Aside, token: str) -> dict[str, Any]:
    """The link for the token; an unknown, revoked or expired one is a 404 (the same answer, so tokens cannot be probed)."""
    link = await aside.get_dashboard_share_link_by_token(token)
    if link is None or _expired(link):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Share link not found or expired")
    return link


async def _person(aside: Aside, user_id: int) -> dict[str, Any] | None:
    user = await aside.get_user(user_id)
    if user is None:
        return None
    return {key: user[key] for key in ("user_id", "name", "username", "profile_image")}


@router.post("/", status_code=status.HTTP_201_CREATED)
async def create_share_link(data: DashboardShareLinkCreate, current_user: CurrentUser, aside: AsideDep):
    user_id = current_user["user_id"]
    await owned_dashboard(aside, data.dashboard_id, user_id)

    existing = await aside.list_dashboard_share_links_by_dashboard(data.dashboard_id, MAX_LINKS_PER_DASHBOARD + 1)
    if len(existing) >= MAX_LINKS_PER_DASHBOARD:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Too many share links; revoke one before making another"
        )

    expires_at = _now() + timedelta(days=data.expires_in_days) if data.expires_in_days else None
    link = await aside.create_dashboard_share_link({
        "dashboard_id": data.dashboard_id,
        "owner_user_id": user_id,
        "token": secrets.token_urlsafe(32),
        "permission": data.permission,
        "expires_at": expires_at,
    })
    logger.info("Share link created")
    return link


@router.get("/", response_model=ItemList)
async def list_share_links(current_user: CurrentUser, aside: AsideDep, dashboard_id: int = Query(..., ge=1)):
    """The links of a dashboard of the user, newest first (expired ones included, so they can be cleaned up)."""
    await owned_dashboard(aside, dashboard_id, current_user["user_id"])
    items = await aside.list_dashboard_share_links_by_dashboard(dashboard_id, MAX_LINKS_PER_DASHBOARD + 1)
    return {"items": items, "count": len(items)}


@router.delete("/", response_model=DeleteResponse)
async def revoke_share_link(current_user: CurrentUser, aside: AsideDep, link_id: int = Query(..., gt=0)):
    """Revoking stops the link from working; the people who already joined keep their access."""
    link = await aside.get_dashboard_share_link(link_id)
    if link is None or link["owner_user_id"] != current_user["user_id"]:
        raise not_found("Share link")
    deleted = await aside.delete_dashboard_share_link(link_id)
    return {"deleted": deleted, "id": link_id if deleted else None}


@router.get("/preview")
async def preview_share_link(current_user: CurrentUser, aside: AsideDep, token: str = Query(..., min_length=20, max_length=64)):
    """What the link opens, shown before the person decides to join."""
    link = await _usable_link(aside, token)
    dashboard = await aside.get_dashboard(link["dashboard_id"])
    if dashboard is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Share link not found or expired")
    return {
        "dashboard_id": dashboard["id"],
        "dashboard_title": dashboard["title"],
        "permission": link["permission"],
        "owner": await _person(aside, link["owner_user_id"]),
        "is_owner": link["owner_user_id"] == current_user["user_id"],
    }


@router.post("/join")
async def join_with_share_link(data: DashboardShareLinkJoin, current_user: CurrentUser, aside: AsideDep):
    """Gives the user access to the dashboard of the link. Someone who already has the same or more access keeps it."""
    user_id = current_user["user_id"]
    link = await _usable_link(aside, data.token)
    if link["owner_user_id"] == user_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="You own this dashboard")

    dashboard = await aside.get_dashboard(link["dashboard_id"])
    if dashboard is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Share link not found or expired")

    invitations = await aside.list_dashboard_collaborations_by_dashboard(link["dashboard_id"], 1000)
    existing = next((item for item in invitations if item["collaborator_user_id"] == user_id), None)

    if existing is not None and existing["status"] == "accepted" and RANK[existing["permission"]] >= RANK[link["permission"]]:
        return {**existing, "already_had_access": True}

    values = {"permission": link["permission"], "status": "accepted"}
    item = await aside.update_dashboard_collaboration(existing["id"], values) if existing is not None else None
    if item is None:
        item = await aside.create_dashboard_collaboration({
            "dashboard_id": link["dashboard_id"],
            "owner_user_id": link["owner_user_id"],
            "collaborator_user_id": user_id,
            **values,
        })
    await aside.count_dashboard_share_link_use(link)

    await notify(
        aside, link["owner_user_id"],
        f'{current_user["name"]} entrou no dashboard "{dashboard["title"]}" pelo link ({PERMISSIONS[link["permission"]]}).',
        "link_joined", dashboard_id=link["dashboard_id"], collaboration_id=item["id"],
    )
    return {**item, "already_had_access": False}
