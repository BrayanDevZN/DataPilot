"""Admin routes: see and manage users and dashboards, send notices, and make the owner.

Roles, from the lowest: user < admin < owner. A role can only manage the roles below it:
an admin manages normal users, the owner manages admins and normal users. Only the owner changes roles.
"""

from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, HTTPException, Query, Response, status

from script.backend.dependencies import AdminUser, AsideDep, CacheDep, CodesDep, HashDep, SessionsDep, role_rank
from script.backend.handles.owned import not_found, notify
from script.backend.handles.users import register_user
from script.backend.logs import logger
from script.backend.schema.module import (
    AdminBan, AdminDashboardUpdate, AdminNotificationCreate, AdminUserUpdate, DeleteResponse, ItemList,
    LoginResponse, UserCreate,
)

router = APIRouter(prefix="/admin", tags=["admin"])

BOOTSTRAP_LOCK = "owner_bootstrap_lock"
BOOTSTRAP_LOCK_SECONDS = 60


def _bad_request(detail: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=detail)


def _forbidden(detail: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=detail)


def _public(user: dict[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in user.items() if key not in ("password", "profile_image")}


def _manages(admin: dict[str, Any], role: str | None) -> bool:
    """True when the person logged in outranks `role`."""
    return role_rank(admin["role"]) > role_rank(role)


def _flags(admin: dict[str, Any], user: dict[str, Any]) -> dict[str, Any]:
    """What the person logged in may do with this user (the panel shows only those actions)."""
    itself = admin["user_id"] == user["user_id"]
    manageable = not itself and _manages(admin, user["role"])
    return {"manageable": manageable, "can_change_role": manageable and admin["role"] == "owner"}


async def _target(aside: AsideDep, user_id: int) -> dict[str, Any]:
    user = await aside.get_user(user_id)
    if user is None:
        raise not_found("User")
    return user


def _must_manage(admin: dict[str, Any], user: dict[str, Any], action: str) -> None:
    if admin["user_id"] == user["user_id"]:
        raise _bad_request(f"You cannot {action} your own account")
    if not _manages(admin, user["role"]):
        logger.warning(f"Admin {admin['user_id']} tried to {action} a user of the same or a higher role")
        raise _forbidden("You cannot manage this user")


# ----- the owner -----


@router.get("/bootstrap")
async def bootstrap_status(aside: AsideDep):
    """Tells the sign up page whether the owner can still be made."""
    return {"available": not await aside.database.admin_has_owner()}


@router.post("/bootstrap", status_code=status.HTTP_201_CREATED, response_model=LoginResponse)
async def create_owner(
    data: UserCreate,
    response: Response,
    aside: AsideDep,
    cache: CacheDep,
    hash: HashDep,
    sessions: SessionsDep,
    codes: CodesDep,
):
    """Makes the account the owner, but only while there is no owner at all."""
    if await aside.database.admin_has_owner():
        logger.warning("The owner sign up was tried but an owner already exists")
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="An owner already exists")

    # Two requests at the same moment must not both make an owner: only one gets the lock.
    if await cache.operations.incr_limited(BOOTSTRAP_LOCK, 1, ex=BOOTSTRAP_LOCK_SECONDS) is None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="An owner is already being created")

    try:
        if await aside.database.admin_has_owner():  # someone finished between the first check and the lock
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="An owner already exists")
        user = await register_user(data, "owner", aside, hash, codes)
    except BaseException:
        await cache.operations.delete_keys(BOOTSTRAP_LOCK)  # a failed try must not block the next one
        raise

    logger.info("The owner was created")
    return await sessions.create(response, user)


# ----- overview -----


@router.get("/stats")
async def stats(_admin: AdminUser, aside: AsideDep):
    return await aside.database.admin_totals()


# ----- users -----


@router.get("/users", response_model=ItemList)
async def list_users(
    admin: AdminUser,
    aside: AsideDep,
    search: str | None = Query(None, max_length=100),
    role: str | None = Query(None, pattern="^(user|admin|owner)$"),
    banned: bool | None = None,
    limit: int = Query(25, ge=1, le=100),
    offset: int = Query(0, ge=0),
):
    items, total = await aside.database.admin_list_users(search, role, banned, limit, offset)
    return {"items": [{**item, **_flags(admin, item)} for item in items], "count": total}


@router.get("/users/{user_id}")
async def get_user(user_id: int, admin: AdminUser, aside: AsideDep):
    user = await _target(aside, user_id)
    return {**_public(user), **_flags(admin, user), "counts": await aside.database.admin_user_counts(user_id)}


@router.patch("/users/{user_id}")
async def update_user(user_id: int, data: AdminUserUpdate, admin: AdminUser, aside: AsideDep):
    user = await _target(aside, user_id)
    payload = data.model_dump(exclude_unset=True)
    if not payload:
        raise _bad_request("No editable fields provided")

    _must_manage(admin, user, "change the role of" if "role" in payload else "edit")
    if "role" in payload and admin["role"] != "owner":
        raise _forbidden("Only the owner can change roles")
    if "username" in payload:
        payload["username"] = payload["username"].strip().lower()
        other = await aside.get_user_by_username(payload["username"])
        if other is not None and other["user_id"] != user_id:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Username already registered")

    updated = await aside.update_user(user_id, payload)
    if updated is None:
        raise not_found("User")
    logger.info(f"Admin {admin['user_id']} changed user {user_id}: {', '.join(payload)}")
    return {**_public(updated), **_flags(admin, updated)}


@router.post("/users/{user_id}/ban")
async def ban_user(user_id: int, data: AdminBan, admin: AdminUser, aside: AsideDep):
    user = await _target(aside, user_id)
    _must_manage(admin, user, "ban")
    reason = (data.reason or "").strip() or None
    updated = await aside.update_user(user_id, {
        "banned": True,
        "banned_reason": reason,
        "banned_at": datetime.now(timezone.utc).replace(tzinfo=None),
    })
    if updated is None:
        raise not_found("User")
    logger.info(f"Admin {admin['user_id']} banned user {user_id}")
    return {**_public(updated), **_flags(admin, updated)}


@router.post("/users/{user_id}/unban")
async def unban_user(user_id: int, admin: AdminUser, aside: AsideDep):
    user = await _target(aside, user_id)
    _must_manage(admin, user, "unban")
    updated = await aside.update_user(user_id, {"banned": False, "banned_reason": None, "banned_at": None})
    if updated is None:
        raise not_found("User")
    logger.info(f"Admin {admin['user_id']} unbanned user {user_id}")
    return {**_public(updated), **_flags(admin, updated)}


@router.delete("/users/{user_id}", response_model=DeleteResponse)
async def delete_user(user_id: int, admin: AdminUser, aside: AsideDep):
    user = await _target(aside, user_id)
    _must_manage(admin, user, "delete")
    deleted = await aside.delete_user(user_id)
    logger.info(f"Admin {admin['user_id']} deleted user {user_id}")
    return {"deleted": deleted, "id": user_id if deleted else None}


# ----- dashboards -----


def _dashboard_flags(admin: dict[str, Any], owner_id: int, owner_role: str | None) -> dict[str, bool]:
    """A dashboard can be changed by its owner or by a role above the owner's."""
    return {"manageable": owner_id == admin["user_id"] or _manages(admin, owner_role)}


async def _manageable_dashboard(admin: dict[str, Any], aside: AsideDep, dashboard_id: int) -> dict[str, Any]:
    dashboard = await aside.get_dashboard(dashboard_id)
    if dashboard is None:
        raise not_found("Dashboard")
    owner = await aside.get_user(dashboard["user_id"])
    if not _dashboard_flags(admin, dashboard["user_id"], owner["role"] if owner else None)["manageable"]:
        logger.warning(f"Admin {admin['user_id']} tried to change a dashboard of a user of the same or a higher role")
        raise _forbidden("You cannot manage this user")
    return dashboard


@router.get("/dashboards", response_model=ItemList)
async def list_dashboards(
    admin: AdminUser,
    aside: AsideDep,
    search: str | None = Query(None, max_length=100),
    user_id: int | None = Query(None, ge=1),
    limit: int = Query(25, ge=1, le=100),
    offset: int = Query(0, ge=0),
):
    items, total = await aside.database.admin_list_dashboards(search, user_id, limit, offset)
    return {
        "items": [{**item, **_dashboard_flags(admin, item["user_id"], item["owner_role"])} for item in items],
        "count": total,
    }


@router.get("/dashboards/{dashboard_id}")
async def get_dashboard(dashboard_id: int, admin: AdminUser, aside: AsideDep):
    dashboard = await aside.get_dashboard(dashboard_id)
    if dashboard is None:
        raise not_found("Dashboard")
    owner = await aside.get_user(dashboard["user_id"])
    return {
        **dashboard,
        "owner_username": owner["username"] if owner else None,
        "owner_name": owner["name"] if owner else None,
        **_dashboard_flags(admin, dashboard["user_id"], owner["role"] if owner else None),
    }


@router.patch("/dashboards/{dashboard_id}")
async def update_dashboard(dashboard_id: int, data: AdminDashboardUpdate, admin: AdminUser, aside: AsideDep):
    await _manageable_dashboard(admin, aside, dashboard_id)
    updated = await aside.update_dashboard(dashboard_id, {"title": data.title})
    if updated is None:
        raise not_found("Dashboard")
    logger.info(f"Admin {admin['user_id']} renamed dashboard {dashboard_id}")
    return updated


@router.delete("/dashboards/{dashboard_id}", response_model=DeleteResponse)
async def delete_dashboard(dashboard_id: int, admin: AdminUser, aside: AsideDep):
    await _manageable_dashboard(admin, aside, dashboard_id)
    deleted = await aside.delete_dashboard(dashboard_id)
    logger.info(f"Admin {admin['user_id']} deleted dashboard {dashboard_id}")
    return {"deleted": deleted, "id": dashboard_id if deleted else None}


# ----- notices -----


@router.post("/notifications", status_code=status.HTTP_201_CREATED)
async def send_notification(data: AdminNotificationCreate, admin: AdminUser, aside: AsideDep):
    """Leaves a notice in the notifications of some users, or of everyone who can still log in."""
    if data.everyone:
        targets = await aside.database.admin_list_user_ids(excluding=admin["user_id"])
    else:
        targets = []
        for user_id in dict.fromkeys(data.user_ids):  # no repeated ids, same order
            if user_id != admin["user_id"] and await aside.get_user(user_id) is not None:
                targets.append(user_id)
        if not targets:
            raise not_found("User")

    text = f'Aviso de {admin["name"]} (@{admin["username"]}): {data.message.strip()}'
    for user_id in targets:
        await notify(aside, user_id, text, "admin_message")
    logger.info(f"Admin {admin['user_id']} sent a notice to {len(targets)} user(s)")
    return {"sent": len(targets)}
