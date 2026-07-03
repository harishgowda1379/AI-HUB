from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any
from uuid import UUID, uuid4

from pydantic import Field

from ai_hub_agent.app.models.base import AppModel


class CommandStatus(str, Enum):
    CREATED = "CREATED"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"
    TIMEOUT = "TIMEOUT"


class WindowInfo(AppModel):
    handle: int | None = None
    title: str = ""
    process_name: str | None = None
    is_active: bool = False
    is_minimized: bool = False
    is_maximized: bool = False


class ScreenshotRegion(AppModel):
    left: int
    top: int
    width: int
    height: int


class ScreenshotMetadata(AppModel):
    width: int
    height: int
    mode: str
    format: str = "PNG"
    region: ScreenshotRegion | None = None
    bytes_length: int = 0
    path: str | None = None
    image_bytes: bytes | None = None


class CommandResult(AppModel):
    command_id: UUID
    command_name: str
    status: CommandStatus
    success: bool
    started_at: datetime
    finished_at: datetime
    duration_ms: float
    output: dict[str, Any] = Field(default_factory=dict)
    error: str | None = None
    retry_count: int = 0
    timed_out: bool = False
    cancelled: bool = False


@dataclass(slots=True)
class CommandHistoryEntry:
    command: Any
    command_name: str
    attempts: int = 0
    status: CommandStatus = CommandStatus.CREATED
    result: CommandResult | None = None
    error: str | None = None
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


