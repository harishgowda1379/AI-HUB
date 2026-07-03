from __future__ import annotations

import uvicorn
from fastapi import FastAPI

from ai_hub_agent.app.api.router import api_router
from ai_hub_agent.app.container import ApplicationContainer, build_container
from ai_hub_agent.app.core.exceptions import register_exception_handlers
from ai_hub_agent.app.core.logging import configure_logging
from ai_hub_agent.app.core.middleware import register_middlewares
from ai_hub_agent.app.core.settings import Settings
from ai_hub_agent.app.dependencies import get_settings
from ai_hub_agent.app.lifespan import lifespan


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    configure_logging(settings.log_level)

    app = FastAPI(title=settings.app_name, version=settings.app_version, lifespan=lifespan)

    container: ApplicationContainer = build_container(settings)
    app.state.settings = settings
    app.state.container = container

    register_middlewares(app, settings)
    register_exception_handlers(app)
    app.include_router(api_router)
    return app


def run() -> None:
    settings = get_settings()
    uvicorn.run(
        "ai_hub_agent.main:app",
        host=settings.host,
        port=settings.port,
        reload=settings.reload,
        log_config=None,
    )

