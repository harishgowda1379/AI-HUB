from __future__ import annotations

import importlib
import io
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from ai_hub_agent.app.core.logging import logger
from ai_hub_agent.app.desktop.adapters.base import DesktopAdapter
from ai_hub_agent.app.desktop.models import ScreenshotMetadata, ScreenshotRegion, WindowInfo


@dataclass(slots=True)
class WindowsDesktopAdapter(DesktopAdapter):
    mouse_backend: Any | None = None
    keyboard_backend: Any | None = None
    clipboard_backend: Any | None = None
    window_backend: Any | None = None
    screenshot_backend: Any | None = None

    def move_mouse(self, x: int, y: int, duration: float = 0.0, relative: bool = False) -> None:
        backend = self._mouse_backend()
        if relative and hasattr(backend, "moveRel"):
            backend.moveRel(x, y, duration=duration)
        else:
            backend.moveTo(x, y, duration=duration)

    def click_mouse(
        self,
        *,
        button: str = "left",
        clicks: int = 1,
        interval: float = 0.0,
        x: int | None = None,
        y: int | None = None,
    ) -> None:
        backend = self._mouse_backend()
        backend.click(x=x, y=y, clicks=clicks, interval=interval, button=button)

    def double_click(
        self,
        *,
        button: str = "left",
        interval: float = 0.0,
        x: int | None = None,
        y: int | None = None,
    ) -> None:
        backend = self._mouse_backend()
        backend.doubleClick(x=x, y=y, interval=interval, button=button)

    def right_click(self, *, x: int | None = None, y: int | None = None) -> None:
        backend = self._mouse_backend()
        backend.rightClick(x=x, y=y)

    def scroll(
        self,
        *,
        amount: int = 0,
        dx: int = 0,
        dy: int = 0,
        x: int | None = None,
        y: int | None = None,
    ) -> None:
        backend = self._mouse_backend()
        if dx or dy:
            backend.hscroll(dx)
            backend.scroll(dy)
            return
        backend.scroll(amount, x=x, y=y)

    def type_text(self, text: str, interval: float = 0.0) -> None:
        self._keyboard_backend().write(text, interval=interval)

    def press_key(self, key: str) -> None:
        self._keyboard_backend().press(key)

    def hotkey(self, keys: Sequence[str]) -> None:
        self._keyboard_backend().hotkey(*keys)

    def read_clipboard(self) -> str:
        return self._clipboard_backend().paste()

    def write_clipboard(self, text: str) -> None:
        self._clipboard_backend().copy(text)

    def clear_clipboard(self) -> None:
        self._clipboard_backend().copy("")

    def get_active_window(self) -> WindowInfo | None:
        window = self._window_backend().getActiveWindow()
        return self._to_window_info(window, is_active=True) if window is not None else None

    def list_windows(self) -> list[WindowInfo]:
        windows = self._window_backend().getAllWindows()
        return [self._to_window_info(window) for window in windows]

    def find_windows_by_title(self, title: str) -> list[WindowInfo]:
        windows = self._window_backend().getWindowsWithTitle(title)
        return [self._to_window_info(window) for window in windows]

    def focus_window(self, *, title: str | None = None, handle: int | None = None) -> WindowInfo | None:
        window = self._resolve_window(title=title, handle=handle)
        if window is None:
            return None
        window.activate()
        return self._to_window_info(window, is_active=True)

    def minimize_window(self, *, title: str | None = None, handle: int | None = None) -> WindowInfo | None:
        window = self._resolve_window(title=title, handle=handle)
        if window is None:
            return None
        window.minimize()
        return self._to_window_info(window, is_minimized=True)

    def maximize_window(self, *, title: str | None = None, handle: int | None = None) -> WindowInfo | None:
        window = self._resolve_window(title=title, handle=handle)
        if window is None:
            return None
        window.maximize()
        return self._to_window_info(window, is_maximized=True)

    def restore_window(self, *, title: str | None = None, handle: int | None = None) -> WindowInfo | None:
        window = self._resolve_window(title=title, handle=handle)
        if window is None:
            return None
        window.restore()
        return self._to_window_info(window)

    def capture_screenshot(
        self,
        *,
        full_screen: bool = True,
        region: ScreenshotRegion | None = None,
        save_path: str | None = None,
    ) -> ScreenshotMetadata:
        backend = self._screenshot_backend()
        region_tuple = None if region is None else (region.left, region.top, region.width, region.height)
        image = backend.screenshot(region=region_tuple) if full_screen or region_tuple is not None else backend.screenshot()
        width, height = image.size
        with io.BytesIO() as buffer:
            image.save(buffer, format="PNG")
            image_bytes = buffer.getvalue()
        if save_path is not None:
            image.save(save_path)
        metadata = ScreenshotMetadata(
            width=width,
            height=height,
            mode=getattr(image, "mode", "RGB"),
            region=region,
            bytes_length=len(image_bytes),
            path=save_path,
            image_bytes=image_bytes,
        )
        logger.bind(width=width, height=height, path=save_path).info("Screenshot captured")
        return metadata

    def _mouse_backend(self) -> Any:
        return self.mouse_backend or self._load_module("pyautogui")

    def _keyboard_backend(self) -> Any:
        return self.keyboard_backend or self._load_module("pyautogui")

    def _clipboard_backend(self) -> Any:
        return self.clipboard_backend or self._load_module("pyperclip")

    def _window_backend(self) -> Any:
        return self.window_backend or self._load_module("pygetwindow")

    def _screenshot_backend(self) -> Any:
        return self.screenshot_backend or self._load_module("pyautogui")

    @staticmethod
    def _load_module(module_name: str) -> Any:
        try:
            return importlib.import_module(module_name)
        except ModuleNotFoundError as exc:
            raise RuntimeError(
                f"Desktop adapter backend '{module_name}' is not installed"
            ) from exc

    @staticmethod
    def _to_window_info(window: Any, *, is_active: bool = False, is_minimized: bool = False, is_maximized: bool = False) -> WindowInfo:
        handle = getattr(window, "_hWnd", None) or getattr(window, "handle", None)
        title = getattr(window, "title", "") or ""
        return WindowInfo(
            handle=handle,
            title=title,
            process_name=getattr(window, "process", None),
            is_active=is_active,
            is_minimized=is_minimized,
            is_maximized=is_maximized,
        )

    def _resolve_window(self, *, title: str | None, handle: int | None) -> Any | None:
        window_api = self._window_backend()
        if handle is not None:
            for window in window_api.getAllWindows():
                if getattr(window, "_hWnd", None) == handle or getattr(window, "handle", None) == handle:
                    return window
        if title is not None:
            matches = window_api.getWindowsWithTitle(title)
            if matches:
                return matches[0]
        return None

