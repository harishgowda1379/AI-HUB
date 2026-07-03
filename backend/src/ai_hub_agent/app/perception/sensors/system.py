from __future__ import annotations

from dataclasses import dataclass

from ai_hub_agent.app.events.bus import EventBus
from ai_hub_agent.app.events.models import SystemUpdatedEvent
from ai_hub_agent.app.perception.backends import DefaultSystemBackend
from ai_hub_agent.app.perception.interfaces import SystemBackend
from ai_hub_agent.app.perception.models import SystemSnapshot
from ai_hub_agent.app.perception.sensors.base import BaseSensor


@dataclass(slots=True)
class SystemSensor(BaseSensor[SystemSnapshot]):
    backend: SystemBackend

    def __init__(
        self,
        *,
        event_bus: EventBus,
        backend: SystemBackend | None = None,
    ) -> None:
        BaseSensor.__init__(
            self,
            name="system",
            event_bus=event_bus,
            event_type="SYSTEM_UPDATED",
            source="perception.system",
        )
        self.backend = backend or DefaultSystemBackend()

    def _read(self) -> SystemSnapshot:
        return self.backend.read()

    def _build_event(self, snapshot: SystemSnapshot) -> SystemUpdatedEvent:
        return SystemUpdatedEvent(
            source=self.source,
            payload=snapshot.model_dump(mode="json"),
        )
