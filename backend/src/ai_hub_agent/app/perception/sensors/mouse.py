from __future__ import annotations

from dataclasses import dataclass

from ai_hub_agent.app.events.bus import EventBus
from ai_hub_agent.app.events.models import MouseMovedEvent
from ai_hub_agent.app.perception.backends import DefaultMouseBackend
from ai_hub_agent.app.perception.interfaces import MouseBackend
from ai_hub_agent.app.perception.models import MouseSnapshot
from ai_hub_agent.app.perception.sensors.base import BaseSensor


@dataclass(slots=True)
class MouseSensor(BaseSensor[MouseSnapshot]):
    backend: MouseBackend

    def __init__(
        self,
        *,
        event_bus: EventBus,
        backend: MouseBackend | None = None,
    ) -> None:
        BaseSensor.__init__(
            self,
            name="mouse",
            event_bus=event_bus,
            event_type="MOUSE_MOVED",
            source="perception.mouse",
        )
        self.backend = backend or DefaultMouseBackend()

    def _read(self) -> MouseSnapshot:
        return self.backend.read()

    def _build_event(self, snapshot: MouseSnapshot) -> MouseMovedEvent:
        return MouseMovedEvent(
            source=self.source,
            payload=snapshot.model_dump(mode="json"),
        )
