"""HTTP routes for users."""

import asyncio

from fastapi import APIRouter, HTTPException, Response, status

from script.backend.handles.dependencies import AsideDep, CodesDep, CurrentUser, HashDep, SessionsDep
from script.backend.schema.module import DeleteResponse, LoginResponse, UserCreate, UserResponse, UserUpdate

router = APIRouter(prefix="/users", tags=["users"])


@router.post("/", status_code=status.HTTP_201_CREATED, response_model=LoginResponse)
async def create_user(
    data: UserCreate,
    response: Response,
    aside: AsideDep,
    hash: HashDep,
    sessions: SessionsDep,
    codes: CodesDep,
):
    payload = data.model_dump()
    code = payload.pop("code")
    email = str(payload["email"]).strip().lower()
    username = payload["username"].strip().lower()

    if await aside.get_user_by_email(email) is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered")
    if await aside.get_user_by_username(username) is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Username already registered")

    if not await codes.consume("create_account", email, code):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid or expired verification code")

    payload.update(
        email=email,
        username=username,
        password=await asyncio.to_thread(hash.hash_password, payload["password"]),
        role="user",
        status=True,
    )
    user = await aside.create_user(payload)
    return await sessions.create(response, user)


@router.get("/", response_model=UserResponse)
async def get_me(current_user: CurrentUser):
    return current_user


@router.patch("/", response_model=UserResponse)
async def update_me(data: UserUpdate, current_user: CurrentUser, aside: AsideDep, hash: HashDep):
    payload = data.model_dump(exclude_unset=True)
    if not payload:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No editable fields provided")

    for field, lookup in (("email", aside.get_user_by_email), ("username", aside.get_user_by_username)):
        if field in payload:
            payload[field] = str(payload[field]).strip().lower()
            other = await lookup(payload[field])
            if other is not None and other["user_id"] != current_user["user_id"]:
                raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=f"{field.capitalize()} already registered")

    if "password" in payload:
        payload["password"] = await asyncio.to_thread(hash.hash_password, payload["password"])

    user = await aside.update_user(current_user["user_id"], payload)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    return {key: value for key, value in user.items() if key != "password"}


@router.delete("/", status_code=status.HTTP_202_ACCEPTED, response_model=DeleteResponse)
async def delete_me(current_user: CurrentUser, aside: AsideDep):
    deleted = await aside.delete_user(current_user["user_id"])
    return {"deleted": deleted, "id": current_user["user_id"] if deleted else None}
