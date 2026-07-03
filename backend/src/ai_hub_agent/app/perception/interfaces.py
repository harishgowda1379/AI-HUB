from __future__ import annotations

from collections.abc import Callable
from typing import Any, Protocol, TypeVar

from ai_hub_agent.app.events.models import BaseEvent
from ai_hub_agent.app.perception.models import (
    ClipboardSnapshot,
    MouseSnapshot,
    ProcessSnapshot,
    ScreenRegion,
    ScreenshotMetadata,
    SensorHealth,
    SystemSnapshot,
    WindowSnapshot,
)


SnapshotT = TypeVar("SnapshotT")


class Sensor(Protocol[SnapshotT]):
    name: str

    def start(self) -> None: ...

    def stop(self) -> None: ...

    def health_check(self) -> SensorHealth: ...

    def read(self) -> SnapshotT: ...


class EventPublisher(Protocol):
    def publish_sync(self, event: BaseEvent) -> None: ...


class WindowBackend(Protocol):
    def read(self) -> WindowSnapshot | None: ...


class ClipboardBackend(Protocol):
    def read(self) -> str: ...


class MouseBackend(Protocol):
    def read(self) -> MouseSnapshot: ...


class ProcessBackend(Protocol):
    def read(self) -> ProcessSnapshot: ...


class SystemBackend(Protocol):
    def read(self) -> SystemSnapshot: ...


class ScreenshotBackend(Protocol):
    def capture_full_screen(self) -> ScreenshotMetadata: ...

    def capture_region(self, region: ScreenRegion) -> ScreenshotMetadata: ...


SnapshotFactory = Callable[[], Any]
