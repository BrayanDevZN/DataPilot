"""Turns the errors of the lower layers into HTTP answers (call `register_exception_handlers(app)` once)."""

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse

from script.backend.exceptions import (
    CacheConnectionError, CacheOperationError, DatabaseConnectionError, DatabaseOperationError, DataToolError,
    GoogleAuthError, GoogleUnavailableError, HashError, IngestionError, ResponseError, SenderError, TokenError,
)
from script.backend.logs import logger

# (error, status, detail shown to the client; None shows the error's own message, which is written to be safe)
ERRORS = [
    (DatabaseOperationError, status.HTTP_500_INTERNAL_SERVER_ERROR, "Database operation failed"),
    (DatabaseConnectionError, status.HTTP_503_SERVICE_UNAVAILABLE, "Database unavailable"),
    (CacheOperationError, status.HTTP_503_SERVICE_UNAVAILABLE, "Cache unavailable"),
    (CacheConnectionError, status.HTTP_503_SERVICE_UNAVAILABLE, "Cache unavailable"),
    (HashError, status.HTTP_500_INTERNAL_SERVER_ERROR, "Password could not be processed"),
    (TokenError, status.HTTP_401_UNAUTHORIZED, "Invalid or expired token"),
    (GoogleAuthError, status.HTTP_401_UNAUTHORIZED, None),
    (GoogleUnavailableError, status.HTTP_503_SERVICE_UNAVAILABLE, None),
    (ResponseError, status.HTTP_502_BAD_GATEWAY, None),
    (SenderError, status.HTTP_502_BAD_GATEWAY, None),
    (DataToolError, status.HTTP_400_BAD_REQUEST, None),
    (IngestionError, status.HTTP_400_BAD_REQUEST, None),
]


def register_exception_handlers(app: FastAPI) -> None:
    def handler(code: int, detail: str | None):
        async def answer(request: Request, error: Exception) -> JSONResponse:
            log = logger.error if code >= 500 else logger.warning
            log(f"{request.method} {request.url.path} failed ({type(error).__name__}): {error}")
            return JSONResponse(status_code=code, content={"detail": detail or str(error)})

        return answer

    for error, code, detail in ERRORS:
        app.add_exception_handler(error, handler(code, detail))
    # Anything else: the same JSON shape instead of a bare "Internal Server Error".
    app.add_exception_handler(Exception, handler(status.HTTP_500_INTERNAL_SERVER_ERROR, "Internal server error"))
