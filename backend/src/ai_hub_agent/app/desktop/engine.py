from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from ai_hub_agent.app.core.logging import logger
from ai_hub_agent.app.desktop.adapters.base import DesktopAdapter
from ai_hub_agent.app.desktop.commands import DesktopCommand
from ai_hub_agent.app.desktop.controllers.clipboard import ClipboardController
from ai_hub_agent.app.desktop.controllers.keyboard import KeyboardController
from ai_hub_agent.app.desktop.controllers.mouse import MouseController
from ai_hub_agent.app.desktop.controllers.screenshot import ScreenshotController
from ai_hub_agent.app.desktop.controllers.window import WindowController
from ai_hub_agent.app.desktop.executor import DesktopCommandExecutor
from ai_hub_agent.app.desktop.models import CommandHistoryEntry, CommandResult, ScreenshotRegion, WindowInfo
from ai_hub_agent.app.desktop.models import ScreenshotMetadata
from ai_hub_agent.app.events.bus import EventBus


@dataclass(slots=True)
class DesktopCommandEngine:
    adapter: DesktopAdapter
    event_bus: EventBus | None = None
    mouse_controller: MouseController | None = None
    keyboard_controller: KeyboardController | None = None
    clipboard_controller: ClipboardController | None = None
    window_controller: WindowController | None = None
    screenshot_controller: ScreenshotController | None = None
    executor: DesktopCommandExecutor | None = None

    def __post_init__(self) -> None:
        self.mouse_controller = MouseController(self.adapter, self.event_bus)
        self.keyboard_controller = KeyboardController(self.adapter, self.event_bus)
        self.clipboard_controller = ClipboardController(self.adapter, self.event_bus)
        self.window_controller = WindowController(self.adapter, self.event_bus)
        self.screenshot_controller = ScreenshotController(self.adapter, self.event_bus)
        self.executor = DesktopCommandExecutor(
            mouse_controller=self.mouse_controller,
            keyboard_controller=self.keyboard_controller,
            clipboard_controller=self.clipboard_controller,
            window_controller=self.window_controller,
            screenshot_controller=self.screenshot_controller,
            event_bus=self.event_bus,
        )

    def execute(self, command: DesktopCommand) -> CommandResult:
        logger.bind(command_id=str(command.command_id), command_name=command.command_name).info(
            "Desktop command execution requested"
        )
        return self.executor.execute(command)

    def submit(self, command: DesktopCommand) -> UUID:
        return self.executor.submit(command)

    def cancel(self, command_id: UUID) -> CommandResult:
        return self.executor.cancel(command_id)

    def retry(self, command_id: UUID) -> CommandResult:
        return self.executor.retry(command_id)

    def history(self) -> list[CommandHistoryEntry]:
        return self.executor.history()

    def get_result(self, command_id: UUID) -> CommandResult | None:
        return self.executor.get_result(command_id)

    def active_window(self) -> WindowInfo | None:
        return self.window_controller.get_active_window()

    def capture_region(self, region: ScreenshotRegion) -> ScreenshotMetadata:
        return self.screenshot_controller.capture_region(region)
