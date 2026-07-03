from __future__ import annotations

import asyncio
from dataclasses import dataclass

from ai_hub_agent.app.core.logging import logger
from ai_hub_agent.app.events.bus import EventBus
from ai_hub_agent.app.events.models import ScreenCapturedEvent
from ai_hub_agent.app.perception.backends import DefaultScreenshotBackend
from ai_hub_agent.app.perception.interfaces import ScreenshotBackend
from ai_hub_agent.app.perception.models import ScreenRegion, ScreenshotMetadata


@dataclass(slots=True)
class ScreenshotService:
    event_bus: EventBus
    backend: ScreenshotBackend

    def __init__(
        self,
        *,
        event_bus: EventBus,
        backend: ScreenshotBackend | None = None,
    ) -> None:
        self.event_bus = event_bus
        self.backend = backend or DefaultScreenshotBackend()

    def capture_full_screen(self) -> ScreenshotMetadata:
        metadata = self.backend.capture_full_screen()
        self._publish(metadata)
        return metadata

    def capture_region(self, region: ScreenRegion) -> ScreenshotMetadata:
        metadata = self.backend.capture_region(region)
        self._publish(metadata)
        return metadata

    def _publish(self, metadata: ScreenshotMetadata) -> None:
        event = ScreenCapturedEvent(
            source="perception.screenshot",
            payload=metadata.model_dump(mode="json"),
        )
        logger.bind(event_type=event.event_type).info("Screenshot metadata published")
        try:
            asyncio.get_running_loop()
        except RuntimeError:
            self.event_bus.publish_sync(event)
            return

        asyncio.create_task(self.event_bus.publish(event))
