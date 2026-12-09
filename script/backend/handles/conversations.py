"""HTTP routes for user conversations."""

from fastapi import APIRouter, Query, status

from script.backend.handles.dependencies import AsideDep, CurrentUser
from script.backend.handles.owned import not_found, owned_conversation
from script.backend.schema.module import ConversationCreate, ConversationUpdate, DeleteResponse, ItemList

router = APIRouter(prefix="/conversations", tags=["conversations"])


@router.get("/", response_model=ItemList)
async def list_conversations(
    current_user: CurrentUser,
    aside: AsideDep,
    limit: int = Query(100, ge=1, le=1000),
    offset: int = Query(0, ge=0),
):
    items = await aside.list_conversations_by_user(current_user["user_id"], limit, offset)
    return {"items": items, "count": len(items)}


@router.post("/", status_code=status.HTTP_201_CREATED)
async def create_conversation(data: ConversationCreate, current_user: CurrentUser, aside: AsideDep):
    return await aside.create_conversation({"user_id": current_user["user_id"], "title": data.title})


@router.get("/{conversation_id}")
async def get_conversation(conversation_id: int, current_user: CurrentUser, aside: AsideDep):
    return await owned_conversation(aside, conversation_id, current_user["user_id"])


@router.patch("/")
async def update_conversation(
    data: ConversationUpdate,
    current_user: CurrentUser,
    aside: AsideDep,
    conversation_id: int = Query(..., gt=0),
):
    await owned_conversation(aside, conversation_id, current_user["user_id"])

    item = await aside.update_conversation(conversation_id, data.model_dump())
    if item is None:
        raise not_found("Conversation")
    return item


@router.delete("/", status_code=status.HTTP_202_ACCEPTED, response_model=DeleteResponse)
async def delete_conversation(
    current_user: CurrentUser,
    aside: AsideDep,
    conversation_id: int = Query(..., gt=0),
):
    await owned_conversation(aside, conversation_id, current_user["user_id"])
    deleted = await aside.delete_conversation(conversation_id)
    return {"deleted": deleted, "id": conversation_id if deleted else None}
