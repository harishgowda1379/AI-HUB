from __future__ import annotations

from ai_hub_agent.app.models.base import AppModel


class HealthResponse(AppModel):
    status: str
    database: str

