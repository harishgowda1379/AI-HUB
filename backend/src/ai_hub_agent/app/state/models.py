from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from pydantic import Field

from ai_hub_agent.app.models.base import AppModel


class ApplicationState(AppModel):
    application_status: str = "starting"
    current_workflow: dict[str, Any] | None = None
    running_tasks: dict[str, dict[str, Any]] = Field(default_factory=dict)
    active_plugins: dict[str, dict[str, Any]] = Field(default_factory=dict)
    connected_ai_providers: dict[str, dict[str, Any]] = Field(default_factory=dict)
    current_window: dict[str, Any] | None = None
    clipboard_status: dict[str, Any] | None = None
    approval_queue: list[dict[str, Any]] = Field(default_factory=list)
    current_user_session: dict[str, Any] | None = None
    system_health: dict[str, Any] = Field(default_factory=dict)
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

