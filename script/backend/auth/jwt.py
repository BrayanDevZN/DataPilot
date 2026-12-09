"""Create and read JWT tokens."""

import secrets
from datetime import datetime, timedelta, timezone
from typing import Any

import jwt

from script.backend.exceptions import TokenError, TokenExpiredError, TokenInvalidError
from script.backend.logs import logger

ALGORITHM = "HS256"


class Jwt:
    def __init__(self, sing: str | None = None, expires_in: int = 3600) -> None:
        if sing is None or not sing.strip():
            sing = secrets.token_urlsafe(32)
            logger.warning("No jwt sing given; using a random one (tokens will not survive a restart)")
        self._sing = sing
        self._expires_in = expires_in

    def create_token(self, payload: dict[str, Any], expires_in: int | None = None) -> str:
        if not isinstance(payload, dict):
            logger.error("Failed to create the token (payload is not a dict)")
            raise TokenError("The token payload must be a dict")

        now = datetime.now(timezone.utc)
        seconds = self._expires_in if expires_in is None else expires_in
        claims = payload | {"iat": now, "exp": now + timedelta(seconds=seconds)}
        try:
            token = jwt.encode(claims, self._sing, algorithm=ALGORITHM)
        except Exception as error:
            logger.error(f"Failed to create the token ({type(error).__name__})")
            raise TokenError("The token could not be created") from error
        logger.info("Token created")
        return token

    def read_token(self, token: str) -> dict[str, Any]:
        if not isinstance(token, str) or not token:
            logger.error("Failed to read the token (empty)")
            raise TokenInvalidError("The token must be a non-empty string")
        try:
            payload = jwt.decode(
                token,
                self._sing,
                algorithms=[ALGORITHM],
                options={"require": ["exp", "iat"]},
            )
        except jwt.ExpiredSignatureError as error:
            logger.warning("Token expired")
            raise TokenExpiredError() from error
        except jwt.PyJWTError as error:
            logger.error(f"Failed to read the token ({type(error).__name__})")
            raise TokenInvalidError() from error
        logger.info("Token read")
        return payload
