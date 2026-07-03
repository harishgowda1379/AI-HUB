from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from ai_hub_agent.app.core.logging import logger
from ai_hub_agent.app.perception.interfaces import (
    ClipboardBackend,
    MouseBackend,
    ProcessBackend,
    ScreenshotBackend,
    SystemBackend,
    WindowBackend,
)
from ai_hub_agent.app.perception.models import (
    BatteryStatus,
    MouseSnapshot,
    Point,
    ProcessInfo,
    ProcessSnapshot,
    ScreenRegion,
    ScreenshotMetadata,
    Size,
    SystemSnapshot,
    WindowSnapshot,
)


def _import_optional(module_name: str) -> Any | None:
    try:
        module = __import__(module_name, fromlist=["_unused"])
    except Exception:  # pragma: no cover - platform dependent
        logger.bind(module=module_name).exception("Optional dependency unavailable")
        return None
    return module


@dataclass(slots=True)
class DefaultWindowBackend(WindowBackend):
    def read(self) -> WindowSnapshot | None:
        pygetwindow = _import_optional("pygetwindow")
        if pygetwindow is None:
            return None

        try:
            window = pygetwindow.getActiveWindow()
        except Exception:  # pragma: no cover - platform dependent
            logger.exception("Failed to read active window")
            return None

        if window is None:
            return None

        handle = getattr(window, "_hWnd", None) or getattr(window, "hWnd", None)
        process_id, process_name = self._process_details(handle)
        position = self._point_from_window(window)
        size = self._size_from_window(window)

        return WindowSnapshot(
            title=getattr(window, "title", None),
            process_name=process_name,
            process_id=process_id,
            handle=self._as_int(handle),
            position=position,
            size=size,
            minimized=bool(getattr(window, "isMinimized", False) or getattr(window, "minimized", False)),
            maximized=bool(getattr(window, "isMaximized", False) or getattr(window, "maximized", False)),
        )

    def _process_details(self, handle: Any) -> tuple[int | None, str | None]:
        if handle is None:
            return None, None

        try:
            import ctypes
            import psutil
        except Exception:  # pragma: no cover - optional dependency
            return None, None

        try:
            process_id = ctypes.c_ulong()
            ctypes.windll.user32.GetWindowThreadProcessId(handle, ctypes.byref(process_id))
            pid = int(process_id.value)
        except Exception:  # pragma: no cover - platform dependent
            return None, None

        try:
            return pid, psutil.Process(pid).name()
        except Exception:  # pragma: no cover - process may exit
            return pid, None

    def _point_from_window(self, window: Any) -> Point | None:
        left = getattr(window, "left", None)
        top = getattr(window, "top", None)
        if left is None or top is None:
            return None
        return Point(x=int(left), y=int(top))

    def _size_from_window(self, window: Any) -> Size | None:
        width = getattr(window, "width", None)
        height = getattr(window, "height", None)
        if width is None or height is None:
            return None
        return Size(width=int(width), height=int(height))

    def _as_int(self, value: Any) -> int | None:
        try:
            return int(value)
        except Exception:
            return None


@dataclass(slots=True)
class DefaultClipboardBackend(ClipboardBackend):
    def read(self) -> str:
        pyperclip = _import_optional("pyperclip")
        if pyperclip is None:
            return ""

        try:
            return str(pyperclip.paste() or "")
        except Exception:  # pragma: no cover - platform dependent
            logger.exception("Failed to read clipboard")
            return ""


@dataclass(slots=True)
class DefaultMouseBackend(MouseBackend):
    def read(self) -> MouseSnapshot:
        pyautogui = _import_optional("pyautogui")
        if pyautogui is None:
            return MouseSnapshot(x=0, y=0)

        try:
            position = pyautogui.position()
        except Exception:  # pragma: no cover - platform dependent
            logger.exception("Failed to read mouse position")
            return MouseSnapshot(x=0, y=0)

        return MouseSnapshot(x=int(position.x), y=int(position.y))


@dataclass(slots=True)
class DefaultProcessBackend(ProcessBackend):
    def read(self) -> ProcessSnapshot:
        psutil = _import_optional("psutil")
        if psutil is None:
            return ProcessSnapshot()

        processes: list[ProcessInfo] = []
        try:
            for process in psutil.process_iter(["pid", "name", "memory_info"]):
                info = process.info
                pid = int(info.get("pid") or 0)
                name = str(info.get("name") or "")
                cpu_usage = float(process.cpu_percent(interval=None) or 0.0)
                memory_info = info.get("memory_info")
                memory_usage = 0.0
                if memory_info is not None:
                    memory_usage = float(getattr(memory_info, "rss", 0) or 0.0)
                processes.append(
                    ProcessInfo(
                        name=name,
                        pid=pid,
                        cpu_usage=cpu_usage,
                        memory_usage=memory_usage,
                    )
                )
        except Exception:  # pragma: no cover - process list can be volatile
            logger.exception("Failed to read running processes")

        return ProcessSnapshot(processes=processes)


@dataclass(slots=True)
class DefaultSystemBackend(SystemBackend):
    def read(self) -> SystemSnapshot:
        psutil = _import_optional("psutil")
        if psutil is None:
            return SystemSnapshot()

        try:
            cpu_usage = float(psutil.cpu_percent(interval=None) or 0.0)
        except Exception:  # pragma: no cover - platform dependent
            cpu_usage = 0.0

        try:
            memory_usage = float(psutil.virtual_memory().percent or 0.0)
        except Exception:  # pragma: no cover - platform dependent
            memory_usage = 0.0

        try:
            disk_usage = float(psutil.disk_usage(self._disk_root()).percent or 0.0)
        except Exception:  # pragma: no cover - platform dependent
            disk_usage = 0.0

        battery = self._battery_status(psutil)
        network_connected = self._network_connected(psutil)

        return SystemSnapshot(
            cpu_usage=cpu_usage,
            memory_usage=memory_usage,
            disk_usage=disk_usage,
            battery=battery,
            network_connected=network_connected,
        )

    def _battery_status(self, psutil_module: Any) -> BatteryStatus | None:
        try:
            battery = psutil_module.sensors_battery()
        except Exception:  # pragma: no cover - platform dependent
            return None

        if battery is None:
            return None

        return BatteryStatus(
            present=True,
            percent=float(getattr(battery, "percent", 0.0) or 0.0),
            plugged_in=bool(getattr(battery, "power_plugged", False)),
            seconds_left=getattr(battery, "secsleft", None),
        )

    def _network_connected(self, psutil_module: Any) -> bool:
        try:
            interfaces = psutil_module.net_if_stats()
        except Exception:  # pragma: no cover - platform dependent
            return False

        return any(bool(getattr(stats, "isup", False)) for stats in interfaces.values())

    def _disk_root(self) -> str:
        anchor = Path.cwd().anchor
        return anchor or "/"


@dataclass(slots=True)
class DefaultScreenshotBackend(ScreenshotBackend):
    def capture_full_screen(self) -> ScreenshotMetadata:
        return self._capture(region=None)

    def capture_region(self, region: ScreenRegion) -> ScreenshotMetadata:
        return self._capture(region=region)

    def _capture(self, region: ScreenRegion | None) -> ScreenshotMetadata:
        mss = _import_optional("mss")
        if mss is None:
            return ScreenshotMetadata(region=region)

        try:
            with mss.mss() as source:
                if region is None:
                    monitor = source.monitors[1]
                    shot = source.grab(monitor)
                    return ScreenshotMetadata(
                        region=ScreenRegion(
                            left=int(monitor["left"]),
                            top=int(monitor["top"]),
                            width=int(monitor["width"]),
                            height=int(monitor["height"]),
                        ),
                        monitor=1,
                        width=int(shot.width),
                        height=int(shot.height),
                        bytes_length=len(shot.rgb),
                    )

                shot = source.grab(
                    {
                        "left": region.left,
                        "top": region.top,
                        "width": region.width,
                        "height": region.height,
                    }
                )
                return ScreenshotMetadata(
                    region=region,
                    width=int(shot.width),
                    height=int(shot.height),
                    bytes_length=len(shot.rgb),
                )
        except Exception:  # pragma: no cover - platform dependent
            logger.exception("Failed to capture screenshot")
            return ScreenshotMetadata(region=region)
