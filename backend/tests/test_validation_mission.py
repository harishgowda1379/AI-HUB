from __future__ import annotations

import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from uuid import UUID

from fastapi.testclient import TestClient

from ai_hub_agent.app.api.validation import ValidationMonitor
from ai_hub_agent.app.core.settings import Settings
from ai_hub_agent.app.desktop.adapters.base import DesktopAdapter
from ai_hub_agent.app.desktop.engine import DesktopCommandEngine
from ai_hub_agent.app.desktop.models import ScreenshotMetadata, WindowInfo
from ai_hub_agent.app.events.bus import EventBus
from ai_hub_agent.app.factory import create_app
from ai_hub_agent.app.perception.models import ClipboardSnapshot, MouseSnapshot, ProcessSnapshot, SystemSnapshot, WindowSnapshot
from ai_hub_agent.app.services.registry import ServiceRegistry
from ai_hub_agent.app.state.manager import StateManager
from ai_hub_agent.app.tasks.manager import TaskManager
from ai_hub_agent.app.tasks.queue import TaskQueue
from ai_hub_agent.app.tasks.repository import InMemoryTaskRepository
from ai_hub_agent.app.workflow.models import WorkflowStatus
from ai_hub_agent.app.workflow.runtime import WorkflowRuntime


@dataclass(slots=True)
class MissionDesktopState:
    window_title: str | None = None
    run_buffer: str = ""
    document_text: str = ""
    save_path: Path | None = None
    clipboard: str = ""
    calls: list[str] = field(default_factory=list)


@dataclass(slots=True)
class MissionDesktopAdapter(DesktopAdapter):
    state: MissionDesktopState
    target_path: Path

    def move_mouse(self, x: int, y: int, duration: float = 0.0, relative: bool = False) -> None:
        self.state.calls.append("move_mouse")

    def click_mouse(
        self,
        *,
        button: str = "left",
        clicks: int = 1,
        interval: float = 0.0,
        x: int | None = None,
        y: int | None = None,
    ) -> None:
        self.state.calls.append("click_mouse")

    def double_click(
        self,
        *,
        button: str = "left",
        interval: float = 0.0,
        x: int | None = None,
        y: int | None = None,
    ) -> None:
        self.state.calls.append("double_click")

    def right_click(self, *, x: int | None = None, y: int | None = None) -> None:
        self.state.calls.append("right_click")

    def scroll(
        self,
        *,
        amount: int = 0,
        dx: int = 0,
        dy: int = 0,
        x: int | None = None,
        y: int | None = None,
    ) -> None:
        self.state.calls.append("scroll")

    def type_text(self, text: str, interval: float = 0.0) -> None:
        self.state.calls.append(f"type_text:{text}")
        if self.state.window_title == "Run":
            self.state.run_buffer += text
            return
        if self.state.window_title == "Save As":
            self.state.save_path = Path(text)
            return
        if self.state.window_title == "Notepad":
            self.state.document_text += text
            return
        self.state.document_text += text

    def press_key(self, key: str) -> None:
        self.state.calls.append(f"press_key:{key}")
        if key == "enter" and self.state.window_title == "Run":
            if self.state.run_buffer.lower().strip() == "notepad":
                self.state.window_title = "Notepad"
            return
        if key == "enter" and self.state.window_title == "Save As":
            self._save_document()
            self.state.window_title = "Notepad"

    def hotkey(self, keys):
        normalized = [key.lower() for key in keys]
        self.state.calls.append(f"hotkey:{'+'.join(normalized)}")
        if normalized == ["winleft", "r"]:
            self.state.window_title = "Run"
            self.state.run_buffer = ""
        elif normalized == ["ctrl", "s"]:
            self.state.window_title = "Save As"
        elif normalized == ["alt", "f4"]:
            self.state.window_title = None

    def read_clipboard(self) -> str:
        return self.state.clipboard

    def write_clipboard(self, text: str) -> None:
        self.state.clipboard = text

    def clear_clipboard(self) -> None:
        self.state.clipboard = ""

    def get_active_window(self) -> WindowInfo | None:
        if self.state.window_title is None:
            return None
        return WindowInfo(
            handle=1,
            title=self.state.window_title,
            process_name="notepad.exe",
            is_active=True,
        )

    def list_windows(self) -> list[WindowInfo]:
        window = self.get_active_window()
        return [] if window is None else [window]

    def find_windows_by_title(self, title: str) -> list[WindowInfo]:
        return [window for window in self.list_windows() if title.lower() in window.title.lower()]

    def focus_window(self, *, title: str | None = None, handle: int | None = None) -> WindowInfo | None:
        if title is not None:
            self.state.window_title = title
        return self.get_active_window()

    def minimize_window(self, *, title: str | None = None, handle: int | None = None) -> WindowInfo | None:
        return self.get_active_window()

    def maximize_window(self, *, title: str | None = None, handle: int | None = None) -> WindowInfo | None:
        return self.get_active_window()

    def restore_window(self, *, title: str | None = None, handle: int | None = None) -> WindowInfo | None:
        return self.get_active_window()

    def capture_screenshot(
        self,
        *,
        full_screen: bool = True,
        region=None,
        save_path: str | None = None,
    ) -> ScreenshotMetadata:
        if save_path is not None:
            Path(save_path).write_bytes(b"fake-screenshot")
        return ScreenshotMetadata(width=800, height=600, mode="RGB", bytes_length=16, path=save_path)

    def _save_document(self) -> None:
        target = self.state.save_path or self.target_path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(self.state.document_text, encoding="utf-8")
        self.state.save_path = target


@dataclass(slots=True)
class MissionPerceptionEngine:
    state: MissionDesktopState

    def get_window(self) -> WindowSnapshot | None:
        if self.state.window_title is None:
            return None
        return WindowSnapshot(title=self.state.window_title, process_name="notepad.exe", handle=1)

    def get_clipboard(self) -> ClipboardSnapshot:
        return ClipboardSnapshot(text=self.state.clipboard, last_updated_at=datetime.now(timezone.utc))

    def get_mouse(self) -> MouseSnapshot:
        return MouseSnapshot(x=0, y=0)

    def get_processes(self) -> ProcessSnapshot:
        return ProcessSnapshot(processes=[])

    def get_system(self) -> SystemSnapshot:
        return SystemSnapshot(cpu_usage=0.0, memory_usage=0.0, disk_usage=0.0, network_connected=True)


def build_mission_runtime(target_path: Path) -> tuple[WorkflowRuntime, EventBus, MissionDesktopState]:
    event_bus = EventBus()
    task_manager = TaskManager(
        repository=InMemoryTaskRepository(),
        queue=TaskQueue(),
        event_bus=event_bus,
    )
    desktop_state = MissionDesktopState()
    desktop_engine = DesktopCommandEngine(
        adapter=MissionDesktopAdapter(state=desktop_state, target_path=target_path),
        event_bus=event_bus,
    )
    runtime = WorkflowRuntime(
        event_bus=event_bus,
        task_manager=task_manager,
        desktop_engine=desktop_engine,
        perception_engine=MissionPerceptionEngine(state=desktop_state),
        state_manager=StateManager(),
        service_registry=ServiceRegistry(),
    )
    return runtime, event_bus, desktop_state


def wait_for_status(runtime: WorkflowRuntime, instance_id, status: WorkflowStatus, timeout: float = 5.0) -> None:
    deadline = time.time() + timeout
    while time.time() < deadline:
        if runtime.get_instance(instance_id).status == status:
            return
        time.sleep(0.05)
    raise AssertionError(f"workflow never reached {status}")


def test_notepad_demo_runs_through_existing_architecture(tmp_path, monkeypatch) -> None:
    target_path = tmp_path / "AIHubDemo.txt"
    runtime, event_bus, desktop_state = build_mission_runtime(target_path)
    events: list[str] = []
    for event_name in (
        "TASK_CREATED",
        "COMMAND_STARTED",
        "COMMAND_COMPLETED",
        "KEYBOARD_INPUT",
        "WORKFLOW_STARTED",
        "WORKFLOW_COMPLETED",
    ):
        event_bus.subscribe(event_name, lambda event, name=event_name: events.append(name))

    app = create_app(Settings())
    app.state.container.workflow_runtime = runtime
    app.state.container.task_manager = runtime.task_manager
    app.state.container.state_manager = runtime.state_manager
    app.state.container.service_registry = runtime.service_registry
    app.state.container.event_bus = runtime.event_bus
    monkeypatch.setattr(
        "ai_hub_agent.app.api.validation._validation_file_path",
        lambda: target_path,
    )

    with TestClient(app) as client:
        start_response = client.post("/validation/notepad-demo/start")
        assert start_response.status_code == 200
        instance_id = start_response.json()["instance_id"]

        wait_for_status(runtime, UUID(instance_id), WorkflowStatus.COMPLETED)

        summary = client.get("/validation/summary")
        assert summary.status_code == 200
        summary_json = summary.json()

    assert target_path.exists()
    assert "Hello from AI Hub Agent" in target_path.read_text(encoding="utf-8")
    assert desktop_state.window_title is None
    assert "TASK_CREATED" in events
    assert "COMMAND_STARTED" in events
    assert "WORKFLOW_COMPLETED" in events
    assert summary_json["current_status"] == "COMPLETED"
    assert summary_json["events_published"] > 0
    assert summary_json["mission_result"]["status"] == "COMPLETED"
    assert summary_json["current_task"]["name"] == "Notepad Demo Mission"
    assert summary_json["current_workflow"]["workflow_name"] == "Notepad Demo"


def test_validation_summary_endpoint_exposes_current_state(tmp_path, monkeypatch) -> None:
    target_path = tmp_path / "AIHubDemo.txt"
    runtime, _, _ = build_mission_runtime(target_path)
    app = create_app(Settings())
    app.state.container.workflow_runtime = runtime
    monitor = ValidationMonitor(event_bus=app.state.container.event_bus)
    monitor.active_instance_id = None
    app.state.validation_monitor = monitor

    monkeypatch.setattr(
        "ai_hub_agent.app.api.validation._validation_file_path",
        lambda: target_path,
    )

    with TestClient(app) as client:
        summary = client.get("/validation/summary")

    assert summary.status_code == 200
    payload = summary.json()
    assert payload["application_status"] in {"running", "starting", "stopped"}
    assert "events_published" in payload
