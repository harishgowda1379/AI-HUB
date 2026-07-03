from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from ai_hub_agent.app.events.bus import EventBus
from ai_hub_agent.app.events.models import ClipboardChangedEvent
from ai_hub_agent.app.perception.backends import DefaultClipboardBackend
from ai_hub_agent.app.perception.interfaces import ClipboardBackend
from ai_hub_agent.app.perception.models import ClipboardSnapshot, utcnow
from ai_hub_agent.app.perception.sensors.base import BaseSensor


@dataclass(slots=True)
class ClipboardSensor(BaseSensor[ClipboardSnapshot]):
    backend: ClipboardBackend
    _last_updated_at: datetime | None = None

    def __init__(
        self,
        *,
        event_bus: EventBus,
        backend: ClipboardBackend | None = None,
    ) -> None:
        BaseSensor.__init__(
            self,
            name="clipboard",
            event_bus=event_bus,
            event_type="CLIPBOARD_CHANGED",
            source="perception.clipboard",
        )
        self.backend = backend or DefaultClipboardBackend()
        self._last_updated_at = None

    def _read(self) -> ClipboardSnapshot:
        text = self.backend.read()
        previous_text = self._last_snapshot.text if self._last_snapshot is not None else None
        last_updated_at = self._last_updated_at
        if text != previous_text:
            last_updated_at = utcnow()
            self._last_updated_at = last_updated_at
        return ClipboardSnapshot(text=text, last_updated_at=last_updated_at)

    def _build_event(self, snapshot: ClipboardSnapshot) -> ClipboardChangedEvent:
        return ClipboardChangedEvent(
            source=self.source,
            payload=snapshot.model_dump(mode="json"),
        )
