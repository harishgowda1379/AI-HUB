from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from ai_hub_agent.app.core.logging import logger
from ai_hub_agent.app.events.bus import EventBus
from ai_hub_agent.app.events.models import MouseMovedEvent
from ai_hub_agent.app.desktop.adapters.base import DesktopAdapter


@dataclass(slots=True)
class MouseController:
    adapter: DesktopAdapter
    event_bus: EventBus | None = None

    def move(self, x: int, y: int, *, duration: float = 0.0, relative: bool = False, command_id: str | None = None) -> dict[str, Any]:
        self.adapter.move_mouse(x, y, duration=duration, relative=relative)
        payload = {"x": x, "y": y, "duration": duration, "relative": relative}
        self._publish(command_id=command_id, payload=payload)
        logger.bind(**payload).info("Mouse moved")
        return payload

    def click(
        self,
        *,
        button: str = "left",
        clicks: int = 1,
        interval: float = 0.0,
        x: int | None = None,
        y: int | None = None,
    ) -> dict[str, Any]:
        self.adapter.click_mouse(button=button, clicks=clicks, interval=interval, x=x, y=y)
        payload = {"button": button, "clicks": clicks, "interval": interval, "x": x, "y": y}
        logger.bind(**payload).info("Mouse clicked")
        return payload

    def double_click(
        self,
        *,
        button: str = "left",
        interval: float = 0.0,
        x: int | None = None,
        y: int | None = None,
    ) -> dict[str, Any]:
        self.adapter.double_click(button=button, interval=interval, x=x, y=y)
        payload = {"button": button, "interval": interval, "x": x, "y": y}
        logger.bind(**payload).info("Mouse double clicked")
        return payload

    def right_click(self, *, x: int | None = None, y: int | None = None) -> dict[str, Any]:
        self.adapter.right_click(x=x, y=y)
        payload = {"x": x, "y": y}
        logger.bind(**payload).info("Mouse right clicked")
        return payload

    def scroll(
        self,
        *,
        amount: int = 0,
        dx: int = 0,
        dy: int = 0,
        x: int | None = None,
        y: int | None = None,
    ) -> dict[str, Any]:
        self.adapter.scroll(amount=amount, dx=dx, dy=dy, x=x, y=y)
        payload = {"amount": amount, "dx": dx, "dy": dy, "x": x, "y": y}
        logger.bind(**payload).info("Mouse scrolled")
        return payload

    def _publish(self, *, command_id: str | None, payload: dict[str, Any]) -> None:
        if self.event_bus is None:
            return
        self.event_bus.publish_sync(
            MouseMovedEvent(
                source="mouse-controller",
                command_id=command_id,
                payload=payload,
            )
        )

