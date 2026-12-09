"""Turns the errors of the lower layers into HTTP answers (call `register_exception_handlers(app)` once)."""

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse

from script.backend.exceptions import CacheOperationError, DataToolError, DatabaseOperationError, ResponseError, SenderError
from script.backend.logs import logger


def _answer(code: int, detail: str) -> JSONResponse:
    return JSONResponse(status_code=code, content={"detail": detail})


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(DatabaseOperationError)
    async def database_error(request: Request, error: DatabaseOperationError) -> JSONResponse:
        logger.error(f"{request.method} {request.url.path} failed: {error}")
        return _answer(status.HTTP_500_INTERNAL_SERVER_ERROR, "Database operation failed")

    @app.exception_handler(CacheOperationError)
    async def cache_error(request: Request, error: CacheOperationError) -> JSONResponse:
        logger.error(f"{request.method} {request.url.path} failed: {error}")
        return _answer(status.HTTP_503_SERVICE_UNAVAILABLE, "Cache unavailable")

    @app.exception_handler(ResponseError)
    async def model_error(request: Request, error: ResponseError) -> JSONResponse:
        logger.error(f"{request.method} {request.url.path} failed: {error}")
        return _answer(status.HTTP_502_BAD_GATEWAY, str(error))

    @app.exception_handler(DataToolError)
    async def data_error(request: Request, error: DataToolError) -> JSONResponse:
        logger.warning(f"{request.method} {request.url.path} rejected: {error}")
        return _answer(status.HTTP_400_BAD_REQUEST, str(error))

    @app.exception_handler(SenderError)
    async def sender_error(request: Request, error: SenderError) -> JSONResponse:
        logger.error(f"{request.method} {request.url.path} failed: {error}")
        return _answer(status.HTTP_502_BAD_GATEWAY, str(error))
