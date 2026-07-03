from __future__ import annotations

from pydantic import Field

from ai_hub_agent.app.models.base import AppModel


class PluginMetadata(AppModel):
    plugin_id: str
    name: str
    version: str
    description: str = ""
    entrypoint: str
    author: str | None = None
    capabilities: list[str] = Field(default_factory=list)
    dependencies: list[str] = Field(default_factory=list)

