"""HTTP routes for collaboration notifications."""

from fastapi import APIRouter, HTTPException, Query, status

from script.backend.handles.dependencies import AsideDep, CurrentUser
from script.backend.handles.owned import not_found, owned_notification
from script.backend.schema.module import (
    CollaborationNotificationCreate,
    CollaborationNotificationUpdate,
    DeleteResponse,
    ItemList,
    UpdatedCount,
)

router = APIRouter(prefix="/collaboration-notifications", tags=["collaboration-notifications"])


@router.get("/", response_model=ItemList)
async def list_notifications(
    current_user: CurrentUser,
    aside: AsideDep,
    limit: int = Query(30, ge=1, le=1000),
    offset: int = Query(0, ge=0),
):
    items = await aside.list_collaboration_notifications_by_user(current_user["user_id"], limit, offset)
    return {"items": items, "count": len(items)}


@router.post("/", status_code=status.HTTP_202_ACCEPTED)
async def create_notification(data: CollaborationNotificationCreate, current_user: CurrentUser, aside: AsideDep):
    payload = data.model_dump()
    payload.update(user_id=current_user["user_id"], is_read=False)
    return await aside.create_collaboration_notification(payload)


@router.patch("/read-all", response_model=UpdatedCount)
async def mark_all_notifications_read(current_user: CurrentUser, aside: AsideDep):
    return {"updated": await aside.mark_all_collaboration_notifications_read(current_user["user_id"])}


@router.get("/{notification_id}")
async def get_notification(notification_id: int, current_user: CurrentUser, aside: AsideDep):
    return await owned_notification(aside, notification_id, current_user["user_id"])


@router.patch("/")
async def update_notification(
    data: CollaborationNotificationUpdate,
    current_user: CurrentUser,
    aside: AsideDep,
    notification_id: int = Query(..., gt=0),
):
    if data.is_read is not True:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Only marking a notification as read is supported"
        )
    await owned_notification(aside, notification_id, current_user["user_id"])

    item = await aside.update_collaboration_notification(notification_id, {"is_read": True})
    if item is None:
        raise not_found("Notification")
    return item


@router.delete("/", response_model=DeleteResponse)
async def delete_notification(current_user: CurrentUser, aside: AsideDep, notification_id: int = Query(..., gt=0)):
    await owned_notification(aside, notification_id, current_user["user_id"])
    deleted = await aside.delete_collaboration_notification(notification_id)
    return {"deleted": deleted, "id": notification_id if deleted else None}
