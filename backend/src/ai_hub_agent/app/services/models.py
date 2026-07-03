from __future__ import annotations

from pydantic import Field

from ai_hub_agent.app.models.base import AppModel


class ServiceDefinition(AppModel):
    service_name: str
    description: str | None = None
    dependencies: list[str] = Field(default_factory=list)
    singleton: bool = True

