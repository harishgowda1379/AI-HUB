from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from ai_hub_agent.app.core.logging import logger
from ai_hub_agent.app.events.bus import EventBus
from ai_hub_agent.app.events.models import KeyboardInputEvent
from ai_hub_agent.app.desktop.adapters.base import DesktopAdapter


@dataclass(slots=True)
class KeyboardController:
    adapter: DesktopAdapter
    event_bus: EventBus | None = None

    def type_text(self, text: str, *, interval: float = 0.0, command_id: str | None = None) -> dict[str, Any]:
        self.adapter.type_text(text, interval=interval)
        payload = {"text": text, "interval": interval}
        self._publish(command_id=command_id, payload=payload)
        logger.bind(length=len(text), interval=interval).info("Keyboard input typed")
        return payload

    def press_key(self, key: str, *, command_id: str | None = None) -> dict[str, Any]:
        self.adapter.press_key(key)
        payload = {"key": key}
        self._publish(command_id=command_id, payload=payload)
        logger.bind(key=key).info("Key pressed")
        return payload

    def hotkey(self, keys: list[str], *, command_id: str | None = None) -> dict[str, Any]:
        self.adapter.hotkey(keys)
        payload = {"keys": keys}
        self._publish(command_id=command_id, payload=payload)
        logger.bind(keys=keys).info("Hotkey pressed")
        return payload

    def _publish(self, *, command_id: str | None, payload: dict[str, Any]) -> None:
        if self.event_bus is None:
            return
        self.event_bus.publish_sync(
            KeyboardInputEvent(
                source="keyboard-controller",
                command_id=command_id,
                payload=payload,
            )
        )

