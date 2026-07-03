from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any
from uuid import UUID, uuid4

from pydantic import Field

from ai_hub_agent.app.models.base import AppModel


class MemoryScope(str, Enum):
    SHARED_CONTEXT = "shared_context"
    TASK = "task"
    WORKFLOW = "workflow"
    CONVERSATION = "conversation"
    PROJECT = "project"
    TEMPORARY = "temporary"
    PERSISTENT = "persistent"


class MemoryRecord(AppModel):
    memory_id: UUID = Field(default_factory=uuid4)
    scope: MemoryScope
    content: dict[str, Any] = Field(default_factory=dict)
    metadata: dict[str, Any] = Field(default_factory=dict)
    correlation_id: str | None = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class MemoryQuery(AppModel):
    scope: MemoryScope | None = None
    correlation_id: str | None = None
    metadata_filter: dict[str, Any] = Field(default_factory=dict)
    limit: int = 100
