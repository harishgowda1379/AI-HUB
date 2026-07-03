from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from ai_hub_agent.app.core.logging import logger
from ai_hub_agent.app.desktop.adapters.base import DesktopAdapter
from ai_hub_agent.app.desktop.models import ScreenshotMetadata, ScreenshotRegion
from ai_hub_agent.app.events.bus import EventBus
from ai_hub_agent.app.events.models import ScreenshotCapturedEvent


@dataclass(slots=True)
class ScreenshotController:
    adapter: DesktopAdapter
    event_bus: EventBus | None = None

    def capture_full_screen(self, *, command_id: str | None = None, save_path: str | None = None) -> ScreenshotMetadata:
        metadata = self.adapter.capture_screenshot(full_screen=True, save_path=save_path)
        self._publish(command_id=command_id, metadata=metadata)
        logger.bind(width=metadata.width, height=metadata.height).info("Full screen captured")
        return metadata

    def capture_region(
        self,
        region: ScreenshotRegion,
        *,
        command_id: str | None = None,
        save_path: str | None = None,
    ) -> ScreenshotMetadata:
        metadata = self.adapter.capture_screenshot(full_screen=False, region=region, save_path=save_path)
        self._publish(command_id=command_id, metadata=metadata)
        logger.bind(width=metadata.width, height=metadata.height).info("Region captured")
        return metadata

    def _publish(self, *, command_id: str | None, metadata: ScreenshotMetadata) -> None:
        if self.event_bus is None:
            return
        self.event_bus.publish_sync(
            ScreenshotCapturedEvent(
                source="screenshot-controller",
                command_id=command_id,
                payload=metadata.model_dump(mode="json"),
            )
        )

