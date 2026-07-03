from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from loguru import logger
from starlette.exceptions import HTTPException as StarletteHTTPException

from ai_hub_agent.core.logging import current_request_id


async def http_exception_handler(
    request: Request, exc: StarletteHTTPException
) -> JSONResponse:
    logger.bind(
        status_code=exc.status_code,
        path=request.url.path,
        request_id=current_request_id(),
    ).warning("HTTP exception")
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "detail": exc.detail,
            "request_id": current_request_id(),
        },
    )


async def validation_exception_handler(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    logger.bind(
        path=request.url.path,
        request_id=current_request_id(),
    ).warning("Validation exception")
    return JSONResponse(
        status_code=422,
        content={
            "detail": "Request validation failed",
            "errors": exc.errors(),
            "request_id": current_request_id(),
        },
    )


async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    logger.bind(
        path=request.url.path,
        request_id=current_request_id(),
    ).exception("Unhandled exception")
    return JSONResponse(
        status_code=500,
        content={
            "detail": "Internal Server Error",
            "request_id": current_request_id(),
        },
    )


def register_exception_handlers(app: FastAPI) -> None:
    app.add_exception_handler(StarletteHTTPException, http_exception_handler)
    app.add_exception_handler(RequestValidationError, validation_exception_handler)
    app.add_exception_handler(Exception, unhandled_exception_handler)
