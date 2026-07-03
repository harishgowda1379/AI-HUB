from __future__ import annotations

from dataclasses import dataclass

from ai_hub_agent.app.events.bus import EventBus
from ai_hub_agent.app.events.models import ProcessUpdatedEvent
from ai_hub_agent.app.perception.backends import DefaultProcessBackend
from ai_hub_agent.app.perception.interfaces import ProcessBackend
from ai_hub_agent.app.perception.models import ProcessSnapshot
from ai_hub_agent.app.perception.sensors.base import BaseSensor


@dataclass(slots=True)
class ProcessSensor(BaseSensor[ProcessSnapshot]):
    backend: ProcessBackend

    def __init__(
        self,
        *,
        event_bus: EventBus,
        backend: ProcessBackend | None = None,
    ) -> None:
        BaseSensor.__init__(
            self,
            name="processes",
            event_bus=event_bus,
            event_type="PROCESS_UPDATED",
            source="perception.processes",
        )
        self.backend = backend or DefaultProcessBackend()

    def _read(self) -> ProcessSnapshot:
        return self.backend.read()

    def _build_event(self, snapshot: ProcessSnapshot) -> ProcessUpdatedEvent:
        return ProcessUpdatedEvent(
            source=self.source,
            payload=snapshot.model_dump(mode="json"),
        )
