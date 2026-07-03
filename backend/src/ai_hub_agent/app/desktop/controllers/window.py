from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from ai_hub_agent.app.core.logging import logger
from ai_hub_agent.app.desktop.adapters.base import DesktopAdapter
from ai_hub_agent.app.desktop.models import WindowInfo
from ai_hub_agent.app.events.bus import EventBus
from ai_hub_agent.app.events.models import WindowChangedEvent


@dataclass(slots=True)
class WindowController:
    adapter: DesktopAdapter
    event_bus: EventBus | None = None

    def get_active_window(self, *, command_id: str | None = None) -> WindowInfo | None:
        window = self.adapter.get_active_window()
        self._publish(command_id=command_id, window=window, action="active")
        logger.bind(window_title=getattr(window, "title", None) if window else None).info(
            "Active window resolved"
        )
        return window

    def list_windows(self) -> list[WindowInfo]:
        windows = self.adapter.list_windows()
        logger.bind(count=len(windows)).info("Windows listed")
        return windows

    def find_by_title(self, title: str) -> list[WindowInfo]:
        windows = self.adapter.find_windows_by_title(title)
        logger.bind(title=title, count=len(windows)).info("Windows found by title")
        return windows

    def focus(
        self,
        *,
        title: str | None = None,
        handle: int | None = None,
        command_id: str | None = None,
    ) -> WindowInfo | None:
        window = self.adapter.focus_window(title=title, handle=handle)
        self._publish(command_id=command_id, window=window, action="focus")
        logger.bind(title=title, handle=handle).info("Window focused")
        return window

    def minimize(self, *, title: str | None = None, handle: int | None = None) -> WindowInfo | None:
        window = self.adapter.minimize_window(title=title, handle=handle)
        logger.bind(title=title, handle=handle).info("Window minimized")
        return window

    def maximize(self, *, title: str | None = None, handle: int | None = None) -> WindowInfo | None:
        window = self.adapter.maximize_window(title=title, handle=handle)
        logger.bind(title=title, handle=handle).info("Window maximized")
        return window

    def restore(self, *, title: str | None = None, handle: int | None = None) -> WindowInfo | None:
        window = self.adapter.restore_window(title=title, handle=handle)
        logger.bind(title=title, handle=handle).info("Window restored")
        return window

    def _publish(self, *, command_id: str | None, window: WindowInfo | None, action: str) -> None:
        if self.event_bus is None:
            return
        self.event_bus.publish_sync(
            WindowChangedEvent(
                source="window-controller",
                command_id=command_id,
                payload={"action": action, "window": None if window is None else window.model_dump(mode="json")},
            )
        )

