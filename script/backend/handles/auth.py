"""Authentication routes for login, token refresh and logout."""

import asyncio
from typing import Any

from fastapi import APIRouter, HTTPException, Request, Response, status

from script.backend.exceptions import HashError
from script.backend.dependencies import AsideDep, CodesDep, HashDep, SessionsDep
from script.backend.logs import logger
from script.backend.schema.module import LoginRequest, LoginResponse, LogoutResponse, RefreshResponse

router = APIRouter(prefix="/auth", tags=["auth"])


async def _find_user(aside: AsideDep, identifier: str) -> dict[str, Any] | None:
    identifier = identifier.strip().lower()
    if "@" in identifier:
        return await aside.get_user_by_email(identifier)
    return await aside.get_user_by_username(identifier)


@router.post("/", response_model=LoginResponse)
async def login(
    data: LoginRequest,
    response: Response,
    aside: AsideDep,
    hash: HashDep,
    sessions: SessionsDep,
    codes: CodesDep,
):
    user = await _find_user(aside, data.identifier)

    valid = False
    if user is not None:
        try:
            valid = await asyncio.to_thread(hash.verify_password, data.password, user["password"])
        except HashError:
            logger.error("A stored password hash could not be checked")
    if not valid:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")

    if data.code is not None:
        if not await codes.consume("auth2", user["email"], data.code):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired two-factor code"
            )
        sessions.clear_auth2(response)
    elif user.get("auth2", False):
        # The code is asked for and emailed by POST /sender/auth2, which finds the user in this cookie.
        sessions.create_auth2(response, user["email"])
        response.status_code = status.HTTP_202_ACCEPTED
        return {"authenticated": False, "auth2_required": True, "message": "required auth2"}

    return await sessions.create(response, user)


@router.post("/refresh", response_model=RefreshResponse)
async def refresh(request: Request, response: Response, aside: AsideDep, sessions: SessionsDep):
    claims = await sessions.consume_refresh(request)

    user = await aside.get_user(int(claims["user_id"]))
    if user is None:
        sessions.clear(response)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Refresh token user does not exist"
        )

    session = await sessions.create(response, user)
    return {
        "authenticated": True,
        "access_expires_at": session["access_expires_at"],
        "refresh_expires_at": session["refresh_expires_at"],
    }


@router.post("/logout", response_model=LogoutResponse)
async def logout(request: Request, response: Response, sessions: SessionsDep):
    try:
        await sessions.consume_refresh(request)
    except HTTPException:
        pass  # logging out must work even when the refresh token is already gone

    sessions.clear(response)
    return {"logged_out": True}
