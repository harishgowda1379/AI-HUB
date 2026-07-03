from __future__ import annotations

from collections.abc import Generator
from functools import lru_cache

from fastapi import Request
from sqlalchemy.orm import Session

from ai_hub_agent.app.container import ApplicationContainer
from ai_hub_agent.app.core.settings import Settings
from ai_hub_agent.app.perception.engine import PerceptionEngine
from ai_hub_agent.app.perception.manager import SensorManager
from ai_hub_agent.app.providers.manager import ProviderManager
from ai_hub_agent.app.workflow.runtime import WorkflowRuntime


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


def get_perception_engine(request: Request) -> PerceptionEngine:
    container = get_container(request)
    return container.perception_engine


def get_sensor_manager(request: Request) -> SensorManager:
    container = get_container(request)
    return container.perception_manager


def get_workflow_runtime(request: Request) -> WorkflowRuntime:
    container = get_container(request)
    return container.workflow_runtime


def get_provider_manager(request: Request) -> ProviderManager:
    container = get_container(request)
    return container.provider_manager
