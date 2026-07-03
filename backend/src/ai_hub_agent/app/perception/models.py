from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from uuid import UUID, uuid4

from pydantic import Field

from ai_hub_agent.app.models.base import AppModel


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class SensorStatus(str, Enum):
    STOPPED = "STOPPED"
    RUNNING = "RUNNING"
    DEGRADED = "DEGRADED"
    ERROR = "ERROR"


class Point(AppModel):
    x: int
    y: int


class Size(AppModel):
    width: int
    height: int


class ScreenRegion(AppModel):
    left: int
    top: int
    width: int
    height: int


class WindowSnapshot(AppModel):
    title: str | None = None
    process_name: str | None = None
    process_id: int | None = None
    handle: int | None = None
    position: Point | None = None
    size: Size | None = None
    minimized: bool = False
    maximized: bool = False
    captured_at: datetime = Field(default_factory=utcnow)


class ClipboardSnapshot(AppModel):
    text: str = ""
    last_updated_at: datetime | None = None
    captured_at: datetime = Field(default_factory=utcnow)


class MouseSnapshot(AppModel):
    x: int
    y: int
    captured_at: datetime = Field(default_factory=utcnow)


class ProcessInfo(AppModel):
    name: str
    pid: int
    cpu_usage: float = 0.0
    memory_usage: float = 0.0


class ProcessSnapshot(AppModel):
    processes: list[ProcessInfo] = Field(default_factory=list)
    captured_at: datetime = Field(default_factory=utcnow)


class BatteryStatus(AppModel):
    present: bool = False
    percent: float | None = None
    plugged_in: bool | None = None
    seconds_left: int | None = None


class SystemSnapshot(AppModel):
    cpu_usage: float = 0.0
    memory_usage: float = 0.0
    disk_usage: float = 0.0
    battery: BatteryStatus | None = None
    network_connected: bool = False
    captured_at: datetime = Field(default_factory=utcnow)


class ScreenshotMetadata(AppModel):
    screenshot_id: UUID = Field(default_factory=uuid4)
    captured_at: datetime = Field(default_factory=utcnow)
    region: ScreenRegion | None = None
    monitor: int | None = None
    width: int = 0
    height: int = 0
    bytes_length: int = 0
    format: str = "png"


class SensorHealth(AppModel):
    sensor_name: str
    status: SensorStatus
    last_read_at: datetime | None = None
    error: str | None = None
