"""Authentication routes for login, token refresh and logout."""

import asyncio
import re
import secrets
from typing import Any

from fastapi import APIRouter, HTTPException, Request, Response, status

from script.backend.exceptions import HashError
from script.backend.dependencies import AsideDep, CacheDep, CodesDep, GoogleDep, HashDep, SessionsDep, banned_error
from script.backend.handles.admin import BOOTSTRAP_LOCK, BOOTSTRAP_LOCK_SECONDS
from script.backend.logs import logger
from script.backend.schema.module import GoogleLoginRequest, LoginRequest, LoginResponse, LogoutResponse, RefreshResponse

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

    if user.get("banned"):
        raise banned_error(user)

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


async def _free_username(aside: AsideDep, email: str) -> str:
    """A username from the email's name part that nobody has yet (3 to 30 letters, digits or underscores)."""
    base = re.sub(r"[^a-z0-9_]", "", email.split("@")[0].lower())[:24].ljust(3, "0")
    candidate = base
    while await aside.get_user_by_username(candidate) is not None:
        candidate = f"{base}{secrets.randbelow(10_000):04d}"
    return candidate


@router.post("/google", response_model=LoginResponse)
async def google_login(
    data: GoogleLoginRequest,
    response: Response,
    aside: AsideDep,
    hash: HashDep,
    sessions: SessionsDep,
    google: GoogleDep,
    cache: CacheDep,
):
    """Logs in with a Google ID token. An account with the same email (made with a password or with Google) is reused."""
    identity = await google.verify(data.credential)

    user = await aside.get_user_by_email(identity.email)
    making_owner = data.intent == "owner"
    if making_owner and await aside.database.admin_has_owner():
        logger.warning("The owner sign up with Google was tried but an owner already exists")
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="An owner already exists")
    if user is not None and data.intent in ("register", "owner"):
        logger.info("Google sign-up refused: the email already has an account")
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="This email already has an account")
    if user is not None:
        # Google vouches for the email, so this is the same person; two-factor is not asked on top of Google.
        if user.get("banned"):
            raise banned_error(user)
        logger.info("Google login on an existing account")
        return await sessions.create(response, user)

    if making_owner:
        # same lock as the e-mail sign up of the owner: only one request can make it
        if await cache.operations.incr_limited(BOOTSTRAP_LOCK, 1, ex=BOOTSTRAP_LOCK_SECONDS) is None:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="An owner is already being created")
        if await aside.database.admin_has_owner():
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="An owner already exists")

    logger.info("Creating an account from Google")
    # The password column is required; this one is random and never shown, so only Google (or a password reset by email) opens it.
    password = await asyncio.to_thread(hash.hash_password, secrets.token_urlsafe(32))
    try:
        user = await _create_google_user(aside, identity, password, google, "owner" if making_owner else "user")
    except BaseException:
        if making_owner:
            await cache.operations.delete_keys(BOOTSTRAP_LOCK)
        raise
    return await sessions.create(response, user)


async def _create_google_user(aside: Any, identity: Any, password: str, google: Any, role: str) -> dict[str, Any]:
    return await aside.create_user(
        {
            "name": identity.name[:200],
            "username": await _free_username(aside, identity.email),
            "email": identity.email,
            "password": password,
            "role": role,
            "status": True,
            "auth2": False,
            "password_set": False,
            "age": 0,  # Google does not tell the age or gender; 0 means "not informed"
            "gender": "PREFIRO NÃO DIZER",
            "profile_image": await google.download_photo(identity.picture),
        }
    )


@router.post("/refresh", response_model=RefreshResponse)
async def refresh(request: Request, response: Response, aside: AsideDep, sessions: SessionsDep):
    claims = await sessions.consume_refresh(request)

    user = await aside.get_user(int(claims["user_id"]))
    if user is None:
        sessions.clear(response)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Refresh token user does not exist"
        )

    if user.get("banned"):
        sessions.clear(response)
        raise banned_error(user)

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
