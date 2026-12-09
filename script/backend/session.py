"""Cookie-backed access and refresh token sessions."""

from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import uuid4

from fastapi import HTTPException, Request, Response, status

from script.backend.auth.module import Jwt
from script.backend.exceptions import CacheOperationError, TokenExpiredError, TokenInvalidError
from script.backend.logs import logger
from script.backend.repository.cache.manage import CacheManager

ACCESS_COOKIE = "X-token_user"
REFRESH_COOKIE = "X-refresh_user"
AUTH2_COOKIE = "X-auth2_user"
AUTH2_PATH = "/sender/auth2"
AUTH2_TOKEN_TTL = timedelta(minutes=5)
ACCESS_TOKEN_TTL = timedelta(hours=12)
REFRESH_TOKEN_TTL = timedelta(days=30)


class SessionManager:
    def __init__(self, jwt: Jwt, cache: CacheManager, *, secure: bool = False, samesite: str = "lax") -> None:
        self.jwt = jwt
        self.cache = cache
        self.secure = secure
        self.samesite = samesite

    @staticmethod
    def public_user(user: dict[str, Any]) -> dict[str, Any]:
        return {key: value for key, value in user.items() if key != "password"}

    @staticmethod
    def _refresh_key(jti: str) -> str:
        return f"refresh_token:{jti}"

    @staticmethod
    def _unauthorized(detail: str) -> HTTPException:
        return HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=detail)

    def _set_cookie(self, response: Response, key: str, value: str, ttl: timedelta, expires: datetime) -> None:
        response.set_cookie(
            key=key,
            value=value,
            max_age=int(ttl.total_seconds()),
            expires=expires,
            httponly=True,
            secure=self.secure,
            samesite=self.samesite,
            path="/",
        )

    async def create(self, response: Response, user: dict[str, Any]) -> dict[str, Any]:
        """Sets the access and refresh cookies and remembers the refresh token."""
        now = datetime.now(timezone.utc)
        access_exp, refresh_exp = now + ACCESS_TOKEN_TTL, now + REFRESH_TOKEN_TTL
        jti = str(uuid4())
        claims = {
            "user_id": user["user_id"],
            "public_id": str(user["public_id"]),
            "role": user.get("role", "user"),
        }
        access = self.jwt.create_token({**claims, "token_type": "access"}, int(ACCESS_TOKEN_TTL.total_seconds()))
        refresh = self.jwt.create_token(
            {**claims, "token_type": "refresh", "jti": jti}, int(REFRESH_TOKEN_TTL.total_seconds())
        )

        try:
            await self.cache.operations.set_key(
                self._refresh_key(jti), str(user["user_id"]), ex=int(REFRESH_TOKEN_TTL.total_seconds())
            )
        except CacheOperationError as error:
            logger.error("The refresh token could not be stored")
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Session store unavailable"
            ) from error

        self._set_cookie(response, ACCESS_COOKIE, access, ACCESS_TOKEN_TTL, access_exp)
        self._set_cookie(response, REFRESH_COOKIE, refresh, REFRESH_TOKEN_TTL, refresh_exp)
        logger.info("Session created")
        return {
            "authenticated": True,
            "auth2_required": False,
            "access_expires_at": int(access_exp.timestamp()),
            "refresh_expires_at": int(refresh_exp.timestamp()),
            "user": self.public_user(user),
        }

    async def consume_refresh(self, request: Request) -> dict[str, Any]:
        """Validates the refresh cookie and uses its token up: a refresh token works only once."""
        token = request.cookies.get(REFRESH_COOKIE)
        if not token:
            raise self._unauthorized("Refresh token required")

        try:
            claims = self.jwt.read_token(token)
        except TokenExpiredError as error:
            raise self._unauthorized("Refresh token expired") from error
        except TokenInvalidError as error:
            raise self._unauthorized("Invalid refresh token") from error

        if claims.get("token_type") != "refresh":
            raise self._unauthorized("Invalid refresh token type")

        jti, user_id = claims.get("jti"), claims.get("user_id")
        if not jti or user_id is None:
            raise self._unauthorized("Invalid refresh token claims")

        key = self._refresh_key(jti)
        try:
            stored = await self.cache.operations.get_key(key)
            # Deleting is what consumes it; only one of two concurrent requests deletes the key.
            consumed = stored is not None and await self.cache.operations.delete_keys(key) == 1
        except CacheOperationError as error:
            logger.error("The refresh token could not be checked")
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Session store unavailable"
            ) from error

        if not consumed or str(stored) != str(user_id):
            raise self._unauthorized("Refresh token revoked")
        return claims

    def clear(self, response: Response) -> None:
        for cookie in (ACCESS_COOKIE, REFRESH_COOKIE):
            response.delete_cookie(cookie, path="/", httponly=True, samesite=self.samesite, secure=self.secure)

    def create_auth2(self, response: Response, email: str) -> None:
        """Remembers who is logging in, so the two-factor email goes to the right address."""
        token = self.jwt.create_token(
            {"email": email.strip().lower(), "token_type": "auth2_user"}, int(AUTH2_TOKEN_TTL.total_seconds())
        )
        expires = datetime.now(timezone.utc) + AUTH2_TOKEN_TTL
        response.set_cookie(
            key=AUTH2_COOKIE,
            value=token,
            max_age=int(AUTH2_TOKEN_TTL.total_seconds()),
            expires=expires,
            httponly=True,
            secure=self.secure,
            samesite=self.samesite,
            path=AUTH2_PATH,
        )

    def read_auth2(self, request: Request) -> str:
        """The email of the login waiting for its two-factor code."""
        token = request.cookies.get(AUTH2_COOKIE)
        if not token:
            raise self._unauthorized("Two-factor authentication cookie required")
        try:
            claims = self.jwt.read_token(token)
        except TokenExpiredError as error:
            raise self._unauthorized("Two-factor authentication cookie expired") from error
        except TokenInvalidError as error:
            raise self._unauthorized("Invalid two-factor authentication cookie") from error

        email = claims.get("email")
        if claims.get("token_type") != "auth2_user" or not isinstance(email, str) or not email.strip():
            raise self._unauthorized("Invalid two-factor authentication cookie")
        return email

    def clear_auth2(self, response: Response) -> None:
        response.delete_cookie(AUTH2_COOKIE, path=AUTH2_PATH, httponly=True, samesite=self.samesite, secure=self.secure)
