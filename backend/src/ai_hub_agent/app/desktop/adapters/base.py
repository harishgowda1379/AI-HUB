from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol

from ai_hub_agent.app.desktop.models import ScreenshotMetadata, ScreenshotRegion, WindowInfo


class DesktopAdapter(Protocol):
    def move_mouse(self, x: int, y: int, duration: float = 0.0, relative: bool = False) -> None:
        """Move the mouse cursor."""

    def click_mouse(
        self,
        *,
        button: str = "left",
        clicks: int = 1,
        interval: float = 0.0,
        x: int | None = None,
        y: int | None = None,
    ) -> None:
        """Click the mouse."""

    def double_click(
        self,
        *,
        button: str = "left",
        interval: float = 0.0,
        x: int | None = None,
        y: int | None = None,
    ) -> None:
        """Double click the mouse."""

    def right_click(self, *, x: int | None = None, y: int | None = None) -> None:
        """Right click the mouse."""

    def scroll(
        self,
        *,
        amount: int = 0,
        dx: int = 0,
        dy: int = 0,
        x: int | None = None,
        y: int | None = None,
    ) -> None:
        """Scroll the mouse wheel."""

    def type_text(self, text: str, interval: float = 0.0) -> None:
        """Type text into the active control."""

    def press_key(self, key: str) -> None:
        """Press a single key."""

    def hotkey(self, keys: Sequence[str]) -> None:
        """Press a hotkey combination."""

    def read_clipboard(self) -> str:
        """Read clipboard contents."""

    def write_clipboard(self, text: str) -> None:
        """Write clipboard contents."""

    def clear_clipboard(self) -> None:
        """Clear clipboard contents."""

    def get_active_window(self) -> WindowInfo | None:
        """Return the active window if available."""

    def list_windows(self) -> list[WindowInfo]:
        """List all windows visible to the adapter."""

    def find_windows_by_title(self, title: str) -> list[WindowInfo]:
        """Find windows by title."""

    def focus_window(self, *, title: str | None = None, handle: int | None = None) -> WindowInfo | None:
        """Focus a window by title or handle."""

    def minimize_window(self, *, title: str | None = None, handle: int | None = None) -> WindowInfo | None:
        """Minimize a window."""

    def maximize_window(self, *, title: str | None = None, handle: int | None = None) -> WindowInfo | None:
        """Maximize a window."""

    def restore_window(self, *, title: str | None = None, handle: int | None = None) -> WindowInfo | None:
        """Restore a window."""

    def capture_screenshot(
        self,
        *,
        full_screen: bool = True,
        region: ScreenshotRegion | None = None,
        save_path: str | None = None,
    ) -> ScreenshotMetadata:
        """Capture a screenshot and return metadata."""

