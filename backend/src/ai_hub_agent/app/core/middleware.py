from __future__ import annotations

from time import perf_counter
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.base import BaseHTTPMiddleware

from ai_hub_agent.app.core.logging import logger, request_id_context
from ai_hub_agent.app.core.settings import Settings


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        request_id = str(uuid4())
        token = request_id_context.set(request_id)
        start = perf_counter()

        logger.bind(method=request.method, path=request.url.path, request_id=request_id).info(
            "Request started"
        )

        try:
            response = await call_next(request)
        finally:
            request_id_context.reset(token)

        duration_ms = round((perf_counter() - start) * 1000, 2)
        response.headers["X-Request-ID"] = request_id
        logger.bind(
            method=request.method,
            path=request.url.path,
            status_code=response.status_code,
            duration_ms=duration_ms,
            request_id=request_id,
        ).info("Request completed")
        return response


def register_middlewares(app: FastAPI, settings: Settings) -> None:
    app.add_middleware(RequestLoggingMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=settings.cors_allow_credentials,
        allow_methods=settings.cors_allow_methods,
        allow_headers=settings.cors_allow_headers,
    )

