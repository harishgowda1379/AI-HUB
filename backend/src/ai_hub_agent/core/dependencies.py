from __future__ import annotations

from collections.abc import Generator
from functools import lru_cache

from fastapi import Request
from sqlalchemy.orm import Session

from ai_hub_agent.core.container import ApplicationContainer
from ai_hub_agent.core.settings import Settings


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()


def get_container(request: Request) -> ApplicationContainer:
    return request.app.state.container


def get_db_session(request: Request) -> Generator[Session, None, None]:
    container = get_container(request)
    session = container.session_factory()
    try:
        yield session
    finally:
        session.close()

