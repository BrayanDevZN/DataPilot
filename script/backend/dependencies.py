"""Dependencies that hand the objects created by the lifespan to the routes."""

from typing import Annotated, Any
from uuid import UUID

from fastapi import Depends, HTTPException, Request, status

from script.backend.agents.module import AgentManager
from script.backend.auth.module import Hash, Jwt
from script.backend.exceptions import TokenExpiredError, TokenInvalidError
from script.backend.codes import VerificationCodes
from script.backend.session import ACCESS_COOKIE, SessionManager
from script.backend.logs import logger
from script.backend.oauth.module import GoogleOAuth
from script.backend.repository.aside.manage import Aside
from script.backend.repository.cache.manage import CacheManager
from script.backend.repository.manage import DatabaseManager
from script.backend.sender.module import Sender

BEARER = {"WWW-Authenticate": "Bearer"}


def get_database(request: Request) -> DatabaseManager:
    return request.app.state.database


def get_aside(request: Request) -> Aside:
    return request.app.state.database.aside


def get_cache(request: Request) -> CacheManager:
    return request.app.state.database.cache


def get_agents(request: Request) -> AgentManager:
    return request.app.state.agent


def get_jwt(request: Request) -> Jwt:
    return request.app.state.jwt


def get_hash(request: Request) -> Hash:
    return request.app.state.hash


def get_sessions(request: Request) -> SessionManager:
    return request.app.state.sessions


def get_sender(request: Request) -> Sender:
    return request.app.state.sender


def get_google(request: Request) -> GoogleOAuth:
    return request.app.state.google


def get_codes(cache: Annotated[CacheManager, Depends(get_cache)]) -> VerificationCodes:
    return VerificationCodes(cache)


AsideDep = Annotated[Aside, Depends(get_aside)]
CacheDep = Annotated[CacheManager, Depends(get_cache)]
AgentsDep = Annotated[AgentManager, Depends(get_agents)]
JwtDep = Annotated[Jwt, Depends(get_jwt)]
HashDep = Annotated[Hash, Depends(get_hash)]
SessionsDep = Annotated[SessionManager, Depends(get_sessions)]
CodesDep = Annotated[VerificationCodes, Depends(get_codes)]
SenderDep = Annotated[Sender, Depends(get_sender)]
GoogleDep = Annotated[GoogleOAuth, Depends(get_google)]


def _unauthorized(detail: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=detail, headers=BEARER)


def _token(request: Request) -> str:
    cookie = request.cookies.get(ACCESS_COOKIE)
    if cookie and cookie.strip():
        return cookie.strip()

    scheme, _, bearer = request.headers.get("authorization", "").partition(" ")
    if scheme.lower() == "bearer" and bearer.strip():
        return bearer.strip()

    raise _unauthorized("Authentication token required")


async def get_current_user(request: Request, jwt: JwtDep, aside: AsideDep) -> dict[str, Any]:
    """The authenticated user (without the password hash), read from the access token."""
    try:
        claims = jwt.read_token(_token(request))
    except TokenExpiredError as error:
        raise _unauthorized("Authentication token expired") from error
    except TokenInvalidError as error:
        raise _unauthorized("Invalid authentication token") from error

    if claims.get("token_type") != "access":
        raise _unauthorized("Invalid access token type")

    try:
        if claims.get("public_id") is not None:
            user = await aside.get_user_by_public_id(UUID(str(claims["public_id"])))
        elif claims.get("user_id") is not None:
            user = await aside.get_user(int(claims["user_id"]))
        else:
            raise _unauthorized("Token does not identify a user")
    except (TypeError, ValueError) as error:
        raise _unauthorized("Invalid user identifier in token") from error

    if user is None:
        logger.warning("A valid token points to a user that no longer exists")
        raise _unauthorized("Authenticated user does not exist")

    if user.get("banned"):
        # a ban takes effect on the next request, even for someone who is logged in
        raise banned_error(user)

    return {key: value for key, value in user.items() if key != "password"}


CurrentUser = Annotated[dict[str, Any], Depends(get_current_user)]


def banned_error(user: dict[str, Any]) -> HTTPException:
    reason = (user.get("banned_reason") or "").strip()
    return HTTPException(
        status_code=status.HTTP_403_FORBIDDEN, detail=f"Account banned: {reason}" if reason else "Account banned"
    )


# who may manage whom: a role can only manage the roles below it
ROLE_RANK = {"user": 0, "admin": 1, "owner": 2}


def role_rank(role: str | None) -> int:
    return ROLE_RANK.get(role or "user", 0)


async def get_admin(current_user: CurrentUser) -> dict[str, Any]:
    """The authenticated user, only when the role (read from the database now, not from the token) is admin or owner."""
    if role_rank(current_user.get("role")) < ROLE_RANK["admin"]:
        logger.warning("A user without the admin role tried an admin route")
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Administrator access required")
    return current_user


AdminUser = Annotated[dict[str, Any], Depends(get_admin)]
