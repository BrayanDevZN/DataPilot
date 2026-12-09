"""Rate limit: one limit per client and one global limit, counted in the cache saved by the lifespan."""

from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from script.backend.exceptions import TokenError
from script.backend.session import ACCESS_COOKIE
from script.backend.logs import logger

PUBLIC_ROUTES = {"/auth", "/auth/refresh", "/auth/logout", "/users", "/users/reset-password", "/sender/create-account", "/sender/change-password", "/sender/auth2"}
WINDOW = 60


class Middleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        state = request.app.state
        operations = state.database.cache.operations
        rate_limit = int(state.settings.requireds["RATE_LIMIT"])
        global_limit = int(state.settings.requireds["GLOBAL_RATE_LIMIT"])

        if await operations.incr_limited(f"rate_limit:{self._client(request)}", rate_limit, WINDOW) is None:
            return self._blocked("client")
        if await operations.incr_limited("rate_limit:global", global_limit, WINDOW) is None:
            return self._blocked("global")
        return await call_next(request)

    def _client(self, request: Request) -> str:
        """Public routes are limited by IP; the others by user when the token is valid, by IP otherwise."""
        if "/" + request.url.path.strip("/") not in PUBLIC_ROUTES:
            user = self._user(request)
            if user is not None:
                return f"user:{user}"
        return f"ip:{request.client.host if request.client else 'unknown'}"

    def _user(self, request: Request) -> str | None:
        token = request.cookies.get(ACCESS_COOKIE)
        if not token:
            scheme, _, bearer = request.headers.get("authorization", "").partition(" ")
            token = bearer.strip() if scheme.lower() == "bearer" else None
        if not token:
            return None
        try:
            claims = request.app.state.jwt.read_token(token)
        except TokenError:
            return None
        user = claims.get("public_id") or claims.get("user_id")
        return str(user) if user is not None and claims.get("token_type") == "access" else None

    @staticmethod
    def _blocked(scope: str) -> JSONResponse:
        logger.warning(f"Rate limit exceeded ({scope})")
        return JSONResponse(status_code=429, content={"detail": "Rate limit exceeded"})
