from __future__ import annotations

from dataclasses import dataclass

from ai_hub_agent.app.events.bus import EventBus
from ai_hub_agent.app.events.models import WindowChangedEvent
from ai_hub_agent.app.perception.backends import DefaultWindowBackend
from ai_hub_agent.app.perception.interfaces import WindowBackend
from ai_hub_agent.app.perception.models import WindowSnapshot
from ai_hub_agent.app.perception.sensors.base import BaseSensor


@dataclass(slots=True)
class ActiveWindowSensor(BaseSensor[WindowSnapshot | None]):
    backend: WindowBackend

    def __init__(
        self,
        *,
        event_bus: EventBus,
        backend: WindowBackend | None = None,
    ) -> None:
        BaseSensor.__init__(
            self,
            name="active_window",
            event_bus=event_bus,
            event_type="WINDOW_CHANGED",
            source="perception.active_window",
        )
        self.backend = backend or DefaultWindowBackend()

    def _read(self) -> WindowSnapshot | None:
        return self.backend.read()

    def _build_event(self, snapshot: WindowSnapshot | None) -> WindowChangedEvent:
        return WindowChangedEvent(
            source=self.source,
            payload=snapshot.model_dump(mode="json") if snapshot is not None else {},
        )
