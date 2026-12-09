"""Finds a record and checks it belongs to the user; anything else is a 404."""

from typing import Any

from fastapi import HTTPException, status

from script.backend.logs import logger
from script.backend.repository.aside.manage import Aside


def not_found(what: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"{what} not found")


async def owned_conversation(aside: Aside, conversation_id: int, user_id: int) -> dict[str, Any]:
    item = await aside.get_conversation(conversation_id)
    if item is None or item["user_id"] != user_id:
        raise not_found("Conversation")
    return item


async def owned_message(aside: Aside, message_id: int, user_id: int) -> dict[str, Any]:
    item = await aside.get_message(message_id)
    if item is None:
        raise not_found("Message")
    try:
        await owned_conversation(aside, item["conversation_id"], user_id)
    except HTTPException:
        raise not_found("Message") from None
    return item


async def owned_dashboard(aside: Aside, dashboard_id: int, user_id: int) -> dict[str, Any]:
    item = await aside.get_dashboard(dashboard_id)
    if item is None or item["user_id"] != user_id:
        raise not_found("Dashboard")
    return item


async def owned_data_source(aside: Aside, data_source_id: int, user_id: int) -> dict[str, Any]:
    item = await aside.get_data_source(data_source_id)
    if item is None or item["user_id"] != user_id:
        raise not_found("Data source")
    return item


async def owned_chart(aside: Aside, chart_id: int, user_id: int) -> dict[str, Any]:
    item = await aside.get_dashboard_chart(chart_id)
    if item is None:
        raise not_found("Chart")
    try:
        await owned_dashboard(aside, item["dashboard_id"], user_id)
    except HTTPException:
        raise not_found("Chart") from None
    return item


async def owned_chart_setting(aside: Aside, setting_id: int, user_id: int) -> dict[str, Any]:
    item = await aside.get_dashboard_chart_settings(setting_id)
    if item is None:
        raise not_found("Chart setting")
    try:
        await owned_dashboard(aside, item["dashboard_id"], user_id)
    except HTTPException:
        raise not_found("Chart setting") from None
    return item


async def owned_notification(aside: Aside, notification_id: int, user_id: int) -> dict[str, Any]:
    item = await aside.get_collaboration_notification(notification_id)
    if item is None or item["user_id"] != user_id:
        raise not_found("Notification")
    return item


async def accessible_dashboard(aside: Aside, dashboard_id: int, user_id: int) -> tuple[dict[str, Any], str]:
    """The dashboard and what the user may do with it: "owner", or the permission of an accepted invitation."""
    item = await aside.get_dashboard(dashboard_id)
    if item is None:
        raise not_found("Dashboard")
    if item["user_id"] == user_id:
        return item, "owner"
    invitations = await aside.list_dashboard_collaborations_by_dashboard(dashboard_id, 1000)
    for invitation in invitations:
        if invitation["collaborator_user_id"] == user_id and invitation["status"] == "accepted":
            return item, invitation["permission"]
    raise not_found("Dashboard")


async def notify(
    aside: Aside,
    user_id: int,
    message: str,
    kind: str,
    *,
    dashboard_id: int | None = None,
    collaboration_id: int | None = None,
) -> None:
    """Leaves a notification for `user_id`. It never fails the request that caused it."""
    try:
        await aside.create_collaboration_notification({
            "user_id": user_id,
            "message": message[:5000],
            "notification_type": kind,
            "dashboard_id": dashboard_id,
            "collaboration_id": collaboration_id,
            "is_read": False,
        })
    except Exception as error:
        logger.warning(f"Could not create the notification ({type(error).__name__})")
