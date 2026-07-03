from __future__ import annotations

import io
import time
from dataclasses import dataclass
from typing import Any

from ai_hub_agent.app.desktop.adapters.windows import WindowsDesktopAdapter
from ai_hub_agent.app.desktop.commands import (
    FocusWindowCommand,
    GetActiveWindowCommand,
    MoveMouseCommand,
    MoveMouseParameters,
    ReadClipboardCommand,
    TakeScreenshotCommand,
    TakeScreenshotParameters,
    TypeTextCommand,
    TypeTextParameters,
    WriteClipboardCommand,
    WriteClipboardParameters,
)
from ai_hub_agent.app.desktop.engine import DesktopCommandEngine
from ai_hub_agent.app.desktop.models import ScreenshotMetadata, ScreenshotRegion, WindowInfo
from ai_hub_agent.app.events.bus import EventBus


@dataclass
class FakeWindow:
    title: str
    _hWnd: int
    active: bool = False
    minimized: bool = False
    maximized: bool = False

    def activate(self) -> None:
        self.active = True

    def minimize(self) -> None:
        self.minimized = True

    def maximize(self) -> None:
        self.maximized = True

    def restore(self) -> None:
        self.minimized = False
        self.maximized = False


class FakeImage:
    def __init__(self, width: int = 800, height: int = 600, mode: str = "RGB") -> None:
        self.size = (width, height)
        self.mode = mode

    def save(self, target, format: str = "PNG") -> None:  # noqa: A002
        data = b"fake-image"
        if isinstance(target, str):
            with open(target, "wb") as handle:
                handle.write(data)
            return
        target.write(data)


class FakePyAutoGui:
    def __init__(self) -> None:
        self.calls: list[tuple[str, tuple[Any, ...], dict[str, Any]]] = []
        self.active_window = FakeWindow("Active Window", 1001)
        self.windows = [self.active_window, FakeWindow("Editor", 1002)]

    def moveTo(self, x, y, duration=0.0):  # noqa: N802
        self.calls.append(("moveTo", (x, y), {"duration": duration}))

    def moveRel(self, x, y, duration=0.0):  # noqa: N802
        self.calls.append(("moveRel", (x, y), {"duration": duration}))

    def click(self, **kwargs):
        self.calls.append(("click", (), kwargs))

    def doubleClick(self, **kwargs):  # noqa: N802
        self.calls.append(("doubleClick", (), kwargs))

    def rightClick(self, **kwargs):  # noqa: N802
        self.calls.append(("rightClick", (), kwargs))

    def scroll(self, *args, **kwargs):
        self.calls.append(("scroll", args, kwargs))

    def write(self, text, interval=0.0):
        self.calls.append(("write", (text,), {"interval": interval}))

    def press(self, key):
        self.calls.append(("press", (key,), {}))

    def hotkey(self, *keys):
        self.calls.append(("hotkey", keys, {}))

    def getActiveWindow(self):  # noqa: N802
        return self.active_window

    def screenshot(self, region=None):
        self.calls.append(("screenshot", (), {"region": region}))
        return FakeImage()


class FakePyperclip:
    def __init__(self) -> None:
        self.value = ""
        self.calls: list[tuple[str, str]] = []

    def paste(self):
        self.calls.append(("paste", self.value))
        return self.value

    def copy(self, text):
        self.value = text
        self.calls.append(("copy", text))


class FakePyGetWindow:
    def __init__(self, windows: list[FakeWindow]) -> None:
        self.windows = windows
        self.calls: list[tuple[str, str | int | None]] = []

    def getActiveWindow(self):  # noqa: N802
        return self.windows[0]

    def getAllWindows(self):  # noqa: N802
        return list(self.windows)

    def getWindowsWithTitle(self, title):  # noqa: N802
        return [window for window in self.windows if title.lower() in window.title.lower()]


def build_engine(
    *,
    pyautogui_backend: Any | None = None,
    pyperclip_backend: Any | None = None,
    pygetwindow_backend: Any | None = None,
) -> tuple[DesktopCommandEngine, EventBus]:
    event_bus = EventBus()
    adapter = WindowsDesktopAdapter(
        mouse_backend=pyautogui_backend,
        keyboard_backend=pyautogui_backend,
        clipboard_backend=pyperclip_backend,
        window_backend=pygetwindow_backend,
        screenshot_backend=pyautogui_backend,
    )
    return DesktopCommandEngine(adapter=adapter, event_bus=event_bus), event_bus


def test_controller_delegation_and_events() -> None:
    pyautogui_backend = FakePyAutoGui()
    pyperclip_backend = FakePyperclip()
    pygetwindow_backend = FakePyGetWindow(pyautogui_backend.windows)
    engine, event_bus = build_engine(
        pyautogui_backend=pyautogui_backend,
        pyperclip_backend=pyperclip_backend,
        pygetwindow_backend=pygetwindow_backend,
    )

    received: list[str] = []
    event_bus.subscribe("MOUSE_MOVED", lambda event: received.append(event.event_type))
    event_bus.subscribe("CLIPBOARD_UPDATED", lambda event: received.append(event.event_type))
    event_bus.subscribe("WINDOW_CHANGED", lambda event: received.append(event.event_type))
    event_bus.subscribe("SCREENSHOT_CAPTURED", lambda event: received.append(event.event_type))

    mouse_payload = engine.mouse_controller.move(10, 20, command_id="cmd-1")
    engine.clipboard_controller.write("hello", command_id="cmd-2")
    window = engine.window_controller.focus(title="Editor", command_id="cmd-3")
    screenshot = engine.screenshot_controller.capture_region(
        ScreenshotRegion(left=1, top=2, width=3, height=4),
        command_id="cmd-4",
    )

    assert mouse_payload["x"] == 10
    assert pyautogui_backend.calls[0][0] == "moveTo"
    assert pyperclip_backend.value == "hello"
    assert isinstance(window, WindowInfo)
    assert window.title == "Editor"
    assert screenshot.width == 800
    assert received == ["MOUSE_MOVED", "CLIPBOARD_UPDATED", "WINDOW_CHANGED", "SCREENSHOT_CAPTURED"]


def test_windows_adapter_delegates_to_backends() -> None:
    pyautogui_backend = FakePyAutoGui()
    pyperclip_backend = FakePyperclip()
    pygetwindow_backend = FakePyGetWindow(pyautogui_backend.windows)
    adapter = WindowsDesktopAdapter(
        mouse_backend=pyautogui_backend,
        keyboard_backend=pyautogui_backend,
        clipboard_backend=pyperclip_backend,
        window_backend=pygetwindow_backend,
        screenshot_backend=pyautogui_backend,
    )

    adapter.move_mouse(1, 2)
    adapter.click_mouse(button="right", clicks=2)
    adapter.type_text("abc")
    adapter.write_clipboard("payload")
    active = adapter.get_active_window()
    screenshot = adapter.capture_screenshot(region=ScreenshotRegion(left=0, top=0, width=10, height=10))

    assert pyautogui_backend.calls[0][0] == "moveTo"
    assert pyautogui_backend.calls[1][0] == "click"
    assert pyautogui_backend.calls[2][0] == "write"
    assert pyperclip_backend.value == "payload"
    assert active is not None and active.title == "Active Window"
    assert isinstance(screenshot, ScreenshotMetadata)
    assert screenshot.bytes_length > 0


def test_executor_completes_commands_and_records_history() -> None:
    engine, event_bus = build_engine(
        pyautogui_backend=FakePyAutoGui(),
        pyperclip_backend=FakePyperclip(),
        pygetwindow_backend=FakePyGetWindow([FakeWindow("Active Window", 1001)]),
    )

    events: list[str] = []
    for event_name in ("COMMAND_CREATED", "COMMAND_STARTED", "COMMAND_COMPLETED"):
        event_bus.subscribe(event_name, lambda event, name=event_name: events.append(name))

    result = engine.execute(
        MoveMouseCommand(parameters=MoveMouseParameters(x=5, y=7, duration=0.0))
    )

    assert result.success is True
    assert result.status.value == "COMPLETED"
    assert engine.get_result(result.command_id) is not None
    assert events == ["COMMAND_CREATED", "COMMAND_STARTED", "COMMAND_COMPLETED"]
    assert len(engine.history()) == 1


def test_timeout_and_retry_logic() -> None:
    class SlowBackend(FakePyAutoGui):
        def moveTo(self, x, y, duration=0.0):  # noqa: N802
            time.sleep(0.2)
            super().moveTo(x, y, duration=duration)

    class FlakyBackend(FakePyAutoGui):
        def __init__(self) -> None:
            super().__init__()
            self.calls_count = 0

        def moveTo(self, x, y, duration=0.0):  # noqa: N802
            self.calls_count += 1
            if self.calls_count == 1:
                raise RuntimeError("boom")
            super().moveTo(x, y, duration=duration)

    timeout_engine, _ = build_engine(
        pyautogui_backend=SlowBackend(),
        pyperclip_backend=FakePyperclip(),
        pygetwindow_backend=FakePyGetWindow([FakeWindow("Active Window", 1001)]),
    )
    timeout_result = timeout_engine.execute(
        MoveMouseCommand(
            parameters=MoveMouseParameters(x=1, y=1),
            timeout=0.05,
        )
    )
    assert timeout_result.timed_out is True
    assert timeout_result.status.value == "TIMEOUT"

    retry_engine, _ = build_engine(
        pyautogui_backend=FlakyBackend(),
        pyperclip_backend=FakePyperclip(),
        pygetwindow_backend=FakePyGetWindow([FakeWindow("Active Window", 1001)]),
    )
    command = MoveMouseCommand(
        parameters=MoveMouseParameters(x=2, y=3),
        retry_limit=1,
    )
    first_result = retry_engine.execute(command)
    assert first_result.status.value == "FAILED"
    second_result = retry_engine.retry(command.command_id)
    assert second_result.status.value == "COMPLETED"


def test_clipboard_and_window_detection_services() -> None:
    engine, _ = build_engine(
        pyautogui_backend=FakePyAutoGui(),
        pyperclip_backend=FakePyperclip(),
        pygetwindow_backend=FakePyGetWindow([FakeWindow("Active Window", 1001), FakeWindow("Editor", 1002)]),
    )

    engine.clipboard_controller.write("sample")
    assert engine.clipboard_controller.read() == "sample"
    windows = engine.window_controller.list_windows()
    assert len(windows) == 2
    active = engine.window_controller.get_active_window()
    assert active is not None and active.title == "Active Window"

