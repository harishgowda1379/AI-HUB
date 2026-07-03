from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from ai_hub_agent.app.core.logging import logger
from ai_hub_agent.app.desktop.adapters.base import DesktopAdapter
from ai_hub_agent.app.events.bus import EventBus
from ai_hub_agent.app.events.models import ClipboardUpdatedEvent


@dataclass(slots=True)
class ClipboardController:
    adapter: DesktopAdapter
    event_bus: EventBus | None = None

    def read(self, *, command_id: str | None = None) -> str:
        value = self.adapter.read_clipboard()
        self._publish(command_id=command_id, payload={"text": value, "action": "read"})
        logger.bind(length=len(value)).info("Clipboard read")
        return value

    def write(self, text: str, *, command_id: str | None = None) -> str:
        self.adapter.write_clipboard(text)
        self._publish(command_id=command_id, payload={"text": text, "action": "write"})
        logger.bind(length=len(text)).info("Clipboard written")
        return text

    def clear(self, *, command_id: str | None = None) -> str:
        self.adapter.clear_clipboard()
        self._publish(command_id=command_id, payload={"text": "", "action": "clear"})
        logger.info("Clipboard cleared")
        return ""

    def copy(self, text: str | None = None, *, command_id: str | None = None) -> str:
        if text is not None:
            self.write(text, command_id=command_id)
            return text
        value = self.read(command_id=command_id)
        return value

    def paste(self, text: str | None = None, *, command_id: str | None = None) -> str:
        if text is not None:
            self.write(text, command_id=command_id)
        value = self.read(command_id=command_id)
        logger.bind(length=len(value)).info("Clipboard pasted")
        return value

    def _publish(self, *, command_id: str | None, payload: dict[str, Any]) -> None:
        if self.event_bus is None:
            return
        self.event_bus.publish_sync(
            ClipboardUpdatedEvent(
                source="clipboard-controller",
                command_id=command_id,
                payload=payload,
            )
        )

