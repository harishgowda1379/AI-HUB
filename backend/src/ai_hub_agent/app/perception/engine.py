from __future__ import annotations

from dataclasses import dataclass

from ai_hub_agent.app.perception.manager import SensorManager
from ai_hub_agent.app.perception.models import (
    ClipboardSnapshot,
    MouseSnapshot,
    ProcessSnapshot,
    ScreenRegion,
    ScreenshotMetadata,
    SystemSnapshot,
    WindowSnapshot,
)
from ai_hub_agent.app.perception.sensors.screenshot import ScreenshotService


@dataclass(slots=True)
class PerceptionEngine:
    sensor_manager: SensorManager
    screenshot_service: ScreenshotService

    def get_window(self) -> WindowSnapshot | None:
        return self.sensor_manager.read_current("active_window")

    def get_clipboard(self) -> ClipboardSnapshot:
        return self.sensor_manager.read_current("clipboard")

    def get_mouse(self) -> MouseSnapshot:
        return self.sensor_manager.read_current("mouse")

    def get_processes(self) -> ProcessSnapshot:
        return self.sensor_manager.read_current("processes")

    def get_system(self) -> SystemSnapshot:
        return self.sensor_manager.read_current("system")

    def capture_screenshot(
        self,
        *,
        region: ScreenRegion | None = None,
    ) -> ScreenshotMetadata:
        if region is None:
            return self.screenshot_service.capture_full_screen()
        return self.screenshot_service.capture_region(region)

    def start(self) -> None:
        self.sensor_manager.start_all()

    def stop(self) -> None:
        self.sensor_manager.stop_all()
