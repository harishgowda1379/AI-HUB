from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from fastapi.testclient import TestClient

from ai_hub_agent.app.events.bus import EventBus
from ai_hub_agent.app.factory import create_app
from ai_hub_agent.app.perception.manager import SensorManager
from ai_hub_agent.app.perception.models import (
    ClipboardSnapshot,
    MouseSnapshot,
    Point,
    ProcessInfo,
    ProcessSnapshot,
    ScreenRegion,
    ScreenshotMetadata,
    SensorHealth,
    SensorStatus,
    Size,
    SystemSnapshot,
    WindowSnapshot,
)
from ai_hub_agent.app.perception.sensors.active_window import ActiveWindowSensor
from ai_hub_agent.app.perception.sensors.clipboard import ClipboardSensor
from ai_hub_agent.app.perception.sensors.mouse import MouseSensor
from ai_hub_agent.app.perception.sensors.process import ProcessSensor
from ai_hub_agent.app.perception.sensors.screenshot import ScreenshotService
from ai_hub_agent.app.perception.sensors.system import SystemSensor


@dataclass(slots=True)
class SequencedClipboardBackend:
    values: list[str]
    index: int = 0

    def read(self) -> str:
        if self.index >= len(self.values):
            return self.values[-1]
        value = self.values[self.index]
        self.index += 1
        return value


@dataclass(slots=True)
class StaticWindowBackend:
    value: WindowSnapshot | None

    def read(self) -> WindowSnapshot | None:
        return self.value


@dataclass(slots=True)
class StaticMouseBackend:
    value: MouseSnapshot

    def read(self) -> MouseSnapshot:
        return self.value


@dataclass(slots=True)
class StaticProcessBackend:
    value: ProcessSnapshot

    def read(self) -> ProcessSnapshot:
        return self.value


@dataclass(slots=True)
class StaticSystemBackend:
    value: SystemSnapshot

    def read(self) -> SystemSnapshot:
        return self.value


@dataclass(slots=True)
class StaticScreenshotBackend:
    full: ScreenshotMetadata
    region: ScreenshotMetadata

    def capture_full_screen(self) -> ScreenshotMetadata:
        return self.full

    def capture_region(self, region: ScreenRegion) -> ScreenshotMetadata:
        return self.region.model_copy(update={"region": region})


@dataclass(slots=True)
class FakePerceptionManager:
    started: bool = False
    stopped: bool = False

    def start_all(self) -> None:
        self.started = True

    def stop_all(self) -> None:
        self.stopped = True


@dataclass(slots=True)
class FakePerceptionEngine:
    window: WindowSnapshot | None
    clipboard: ClipboardSnapshot
    mouse: MouseSnapshot
    processes: ProcessSnapshot
    system: SystemSnapshot
    screenshot_backend: StaticScreenshotBackend

    def get_window(self) -> WindowSnapshot | None:
        return self.window

    def get_clipboard(self) -> ClipboardSnapshot:
        return self.clipboard

    def get_mouse(self) -> MouseSnapshot:
        return self.mouse

    def get_processes(self) -> ProcessSnapshot:
        return self.processes

    def get_system(self) -> SystemSnapshot:
        return self.system

    def capture_screenshot(self, *, region: ScreenRegion | None = None) -> ScreenshotMetadata:
        if region is None:
            return self.screenshot_backend.capture_full_screen()
        return self.screenshot_backend.capture_region(region)


class DummySensor:
    def __init__(self, name: str, value: Any) -> None:
        self.name = name
        self.value = value
        self.started = False
        self.stopped = False
        self.read_count = 0

    def start(self) -> None:
        self.started = True

    def stop(self) -> None:
        self.started = False
        self.stopped = True

    def health_check(self) -> SensorHealth:
        return SensorHealth(
            sensor_name=self.name,
            status=SensorStatus.RUNNING if self.started else SensorStatus.STOPPED,
        )

    def read(self) -> Any:
        self.read_count += 1
        return self.value


def test_clipboard_sensor_publishes_change_events() -> None:
    bus = EventBus()
    bus.register_event("CLIPBOARD_CHANGED")

    received: list[dict[str, Any]] = []
    bus.subscribe("CLIPBOARD_CHANGED", lambda event: received.append(event.payload))

    sensor = ClipboardSensor(
        event_bus=bus,
        backend=SequencedClipboardBackend(["first", "second"]),
    )

    first = sensor.read()
    second = sensor.read()

    assert first.text == "first"
    assert second.text == "second"
    assert first.last_updated_at is not None
    assert second.last_updated_at is not None
    assert first.last_updated_at != second.last_updated_at
    assert len(received) == 2
    assert received[0]["text"] == "first"
    assert received[1]["text"] == "second"


def test_active_window_mouse_process_and_system_sensors_return_typed_snapshots() -> None:
    bus = EventBus()
    for event_name in ("WINDOW_CHANGED", "MOUSE_MOVED", "PROCESS_UPDATED", "SYSTEM_UPDATED"):
        bus.register_event(event_name)

    window = WindowSnapshot(
        title="Editor",
        process_name="Code.exe",
        process_id=101,
        handle=5001,
        position=Point(x=10, y=20),
        size=Size(width=800, height=600),
        minimized=False,
        maximized=True,
    )
    mouse = MouseSnapshot(x=12, y=24)
    processes = ProcessSnapshot(
        processes=[ProcessInfo(name="python.exe", pid=42, cpu_usage=12.5, memory_usage=33.3)]
    )
    system = SystemSnapshot(
        cpu_usage=21.0,
        memory_usage=52.0,
        disk_usage=48.0,
        network_connected=True,
    )

    active_window_sensor = ActiveWindowSensor(
        event_bus=bus,
        backend=StaticWindowBackend(window),
    )
    mouse_sensor = MouseSensor(event_bus=bus, backend=StaticMouseBackend(mouse))
    process_sensor = ProcessSensor(event_bus=bus, backend=StaticProcessBackend(processes))
    system_sensor = SystemSensor(event_bus=bus, backend=StaticSystemBackend(system))

    assert active_window_sensor.read() == window
    assert mouse_sensor.read() == mouse
    assert process_sensor.read() == processes
    assert system_sensor.read() == system


def test_screenshot_service_returns_metadata_and_publishes_events() -> None:
    bus = EventBus()
    bus.register_event("SCREEN_CAPTURED")

    received: list[dict[str, Any]] = []
    bus.subscribe("SCREEN_CAPTURED", lambda event: received.append(event.payload))

    full = ScreenshotMetadata(width=1920, height=1080, bytes_length=123456)
    region_result = ScreenshotMetadata(width=320, height=200, bytes_length=2048)
    service = ScreenshotService(
        event_bus=bus,
        backend=StaticScreenshotBackend(full=full, region=region_result),
    )

    full_result = service.capture_full_screen()
    region = service.capture_region(ScreenRegion(left=1, top=2, width=3, height=4))

    assert full_result == full
    assert region.region == ScreenRegion(left=1, top=2, width=3, height=4)
    assert region.width == 320
    assert len(received) == 2


def test_sensor_manager_registration_health_and_reading() -> None:
    bus = EventBus()
    manager = SensorManager(event_bus=bus)
    sensor = DummySensor("dummy", {"value": 1})

    manager.register_sensor(sensor)
    manager.start_sensor("dummy")

    assert manager.health_check("dummy").status == SensorStatus.RUNNING
    assert manager.read_current("dummy") == {"value": 1}
    assert manager.read_all()["dummy"] == {"value": 1}

    manager.stop_all()
    assert manager.health_check("dummy").status == SensorStatus.STOPPED


def test_perception_rest_endpoints_return_current_sensor_values() -> None:
    app = create_app()

    fake_manager = FakePerceptionManager()
    fake_engine = FakePerceptionEngine(
        window=WindowSnapshot(
            title="Docs",
            process_name="Code.exe",
            process_id=200,
            handle=77,
            position=Point(x=5, y=6),
            size=Size(width=640, height=480),
        ),
        clipboard=ClipboardSnapshot(
            text="clipboard text",
            last_updated_at=datetime(2026, 7, 3, 10, 15, tzinfo=timezone.utc),
        ),
        mouse=MouseSnapshot(x=44, y=55),
        processes=ProcessSnapshot(
            processes=[ProcessInfo(name="python.exe", pid=123, cpu_usage=1.0, memory_usage=2.0)]
        ),
        system=SystemSnapshot(cpu_usage=10.0, memory_usage=20.0, disk_usage=30.0),
        screenshot_backend=StaticScreenshotBackend(
            full=ScreenshotMetadata(width=1920, height=1080, bytes_length=1000),
            region=ScreenshotMetadata(width=3, height=4, bytes_length=20),
        ),
    )

    app.state.container.perception_manager = fake_manager
    app.state.container.perception_engine = fake_engine

    with TestClient(app) as client:
        mouse_response = client.get("/mouse")
        mouse_json = mouse_response.json()
        assert client.get("/system").json()["cpu_usage"] == 10.0
        assert client.get("/window").json()["title"] == "Docs"
        assert client.get("/clipboard").json()["text"] == "clipboard text"
        assert mouse_json["x"] == 44
        assert mouse_json["y"] == 55
        assert client.get("/processes").json()["processes"][0]["pid"] == 123
        screenshot_response = client.get(
            "/screenshot",
            params={"left": 1, "top": 2, "width": 3, "height": 4},
        )

    assert fake_manager.started is True
    assert fake_manager.stopped is True
    assert screenshot_response.json()["width"] == 3
    assert screenshot_response.json()["region"] == {"left": 1, "top": 2, "width": 3, "height": 4}
