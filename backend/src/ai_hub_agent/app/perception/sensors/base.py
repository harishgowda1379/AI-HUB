from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Generic, TypeVar

from ai_hub_agent.app.core.logging import logger
from ai_hub_agent.app.events.bus import EventBus
from ai_hub_agent.app.events.models import BaseEvent
from ai_hub_agent.app.perception.interfaces import Sensor
from ai_hub_agent.app.perception.models import SensorHealth, SensorStatus


SnapshotT = TypeVar("SnapshotT")


@dataclass(slots=True)
class BaseSensor(Generic[SnapshotT], Sensor[SnapshotT]):
    name: str
    event_bus: EventBus
    event_type: str
    source: str
    _running: bool = field(default=False, init=False, repr=False)
    _last_snapshot: SnapshotT | None = field(default=None, init=False, repr=False)
    _last_read_at: datetime | None = field(default=None, init=False, repr=False)
    _last_error: str | None = field(default=None, init=False, repr=False)

    def start(self) -> None:
        if self._running:
            return
        self._running = True
        logger.bind(sensor=self.name).info("Sensor started")

    def stop(self) -> None:
        if not self._running:
            return
        self._running = False
        logger.bind(sensor=self.name).info("Sensor stopped")

    def health_check(self) -> SensorHealth:
        if self._last_error is not None:
            status = SensorStatus.ERROR
        elif self._running:
            status = SensorStatus.RUNNING
        else:
            status = SensorStatus.STOPPED

        return SensorHealth(
            sensor_name=self.name,
            status=status,
            last_read_at=self._last_read_at,
            error=self._last_error,
        )

    def read(self) -> SnapshotT:
        try:
            snapshot = self._read()
        except Exception as exc:
            self._last_error = str(exc)
            logger.bind(sensor=self.name).exception("Sensor read failed")
            raise

        self._last_error = None
        self._last_read_at = datetime.now(timezone.utc)
        changed = snapshot != self._last_snapshot
        self._last_snapshot = snapshot
        if changed:
            self._publish(snapshot)
        return snapshot

    def _publish(self, snapshot: SnapshotT) -> None:
        event = self._build_event(snapshot)
        logger.bind(sensor=self.name, event_type=event.event_type).info(
            "Sensor event published"
        )

        try:
            asyncio.get_running_loop()
        except RuntimeError:
            self.event_bus.publish_sync(event)
            return

        asyncio.create_task(self.event_bus.publish(event))

    def _build_event(self, snapshot: SnapshotT) -> BaseEvent:
        payload: dict[str, Any]
        if hasattr(snapshot, "model_dump"):
            payload = {"value": snapshot.model_dump(mode="json")}
        else:
            payload = {"value": snapshot}
        return BaseEvent(
            source=self.source,
            event_type=self.event_type,
            payload=payload,
        )

    def _read(self) -> SnapshotT:
        raise NotImplementedError
