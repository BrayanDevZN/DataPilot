"""HTTP routes for conversation messages."""

from datetime import datetime

from fastapi import APIRouter, HTTPException, Query, status

from script.backend.dependencies import AsideDep, CurrentUser
from script.backend.handles.owned import not_found, owned_conversation, owned_message
from script.backend.schema.module import DeleteResponse, ItemList, MessageCreate, MessageUpdate

router = APIRouter(prefix="/messages", tags=["messages"])


@router.get("/", response_model=ItemList)
async def list_messages(
    current_user: CurrentUser,
    aside: AsideDep,
    conversation_id: int = Query(..., ge=1),
    limit: int = Query(100, ge=1, le=1000),
    offset: int = Query(0, ge=0),
):
    await owned_conversation(aside, conversation_id, current_user["user_id"])
    items = await aside.list_messages_by_conversation(conversation_id, limit, offset)
    return {"items": items, "count": len(items)}


@router.post("/", status_code=status.HTTP_201_CREATED)
async def create_message(data: MessageCreate, current_user: CurrentUser, aside: AsideDep):
    await owned_conversation(aside, data.conversation_id, current_user["user_id"])

    message = await aside.create_message(
        {
            "conversation_id": data.conversation_id,
            "role": data.role,
            "content": data.content,
            "attachments": data.attachments_json(),
        }
    )
    # A new message moves the conversation to the top of the list.
    await aside.update_conversation(data.conversation_id, {"updated_at": datetime.now()})
    return message


@router.get("/{message_id}")
async def get_message(message_id: int, current_user: CurrentUser, aside: AsideDep):
    return await owned_message(aside, message_id, current_user["user_id"])


@router.patch("/")
async def update_message(
    data: MessageUpdate,
    current_user: CurrentUser,
    aside: AsideDep,
    message_id: int = Query(..., gt=0),
):
    await owned_message(aside, message_id, current_user["user_id"])

    payload = data.model_dump(exclude_unset=True)
    if not payload:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No editable fields provided")

    item = await aside.update_message(message_id, payload)
    if item is None:
        raise not_found("Message")
    return item


@router.delete("/", response_model=DeleteResponse)
async def delete_message(current_user: CurrentUser, aside: AsideDep, message_id: int = Query(..., gt=0)):
    await owned_message(aside, message_id, current_user["user_id"])
    deleted = await aside.delete_message(message_id)
    return {"deleted": deleted, "id": message_id if deleted else None}
