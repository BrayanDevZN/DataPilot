"""HTTP routes for users."""

import asyncio

from fastapi import APIRouter, HTTPException, Query, Response, status

from script.backend.dependencies import AsideDep, CodesDep, CurrentUser, HashDep, SessionsDep
from script.backend.schema.module import DeleteAccountRequest, DeleteResponse, LoginResponse, PasswordReset, ResetResponse, UserPublic, UserCreate, UserResponse, UserUpdate

router = APIRouter(prefix="/users", tags=["users"])


async def register_user(data: UserCreate, role: str, aside: AsideDep, hash: HashDep, codes: CodesDep) -> dict:
    """Checks the email, the username and the emailed code, and makes the account with the given role."""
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
        role=role,
        status=True,
    )
    return await aside.create_user(payload)


@router.post("/", status_code=status.HTTP_201_CREATED, response_model=LoginResponse)
async def create_user(
    data: UserCreate,
    response: Response,
    aside: AsideDep,
    hash: HashDep,
    sessions: SessionsDep,
    codes: CodesDep,
):
    user = await register_user(data, "user", aside, hash, codes)
    return await sessions.create(response, user)


@router.post("/reset-password", response_model=ResetResponse)
async def reset_password(data: PasswordReset, aside: AsideDep, hash: HashDep, codes: CodesDep):
    """Sets a new password for the email that received a code from POST /sender/change-password."""
    email = str(data.email).strip().lower()
    user = await aside.get_user_by_email(email)
    if user is None or not await codes.consume("change_password", email, data.code):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid or expired verification code")
    password = await asyncio.to_thread(hash.hash_password, data.password)
    await aside.update_user(user["user_id"], {"password": password, "password_set": True})
    return {"reset": True}


@router.get("/", response_model=UserResponse)
async def get_me(current_user: CurrentUser):
    return current_user


@router.get("/lookup", response_model=UserPublic)
async def lookup_user(current_user: CurrentUser, aside: AsideDep, username: str = Query(..., min_length=3, max_length=30)):
    """Finds another user by the exact username (to share a dashboard)."""
    found = await aside.get_user_by_username(username.strip().lstrip("@").lower())
    if found is None or found["user_id"] == current_user["user_id"]:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    return {key: found[key] for key in ("user_id", "name", "username", "profile_image")}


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
        if not current_user.get("password_set", True):
            # Nobody knows this account's password, so a session alone must not be enough to choose one.
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN, detail="Use the email code to create a password"
            )
        payload["password"] = await asyncio.to_thread(hash.hash_password, payload["password"])

    user = await aside.update_user(current_user["user_id"], payload)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    return {key: value for key, value in user.items() if key != "password"}


@router.delete("/", status_code=status.HTTP_202_ACCEPTED, response_model=DeleteResponse)
async def delete_me(
    current_user: CurrentUser, aside: AsideDep, codes: CodesDep, data: DeleteAccountRequest | None = None
):
    if not current_user.get("password_set", True):
        # No password to confirm with: the code emailed by POST /sender/delete-account is the confirmation.
        code = data.code if data else None
        if code is None or not await codes.consume("delete_account", current_user["email"], code):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid or expired verification code"
            )
    deleted = await aside.delete_user(current_user["user_id"])
    return {"deleted": deleted, "id": current_user["user_id"] if deleted else None}
