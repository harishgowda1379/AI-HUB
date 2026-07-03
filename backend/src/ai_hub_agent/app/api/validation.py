from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from threading import RLock
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import Field

from ai_hub_agent.app.dependencies import get_container, get_provider_manager, get_workflow_runtime
from ai_hub_agent.app.events.bus import EventBus
from ai_hub_agent.app.events.models import BaseEvent
from ai_hub_agent.app.models.base import AppModel
from ai_hub_agent.app.providers.manager import ProviderManager
from ai_hub_agent.app.providers.models import ProviderMetadata, ProviderStatus
from ai_hub_agent.app.services.registry import ServiceRegistry
from ai_hub_agent.app.state.manager import StateManager
from ai_hub_agent.app.tasks.manager import TaskManager
from ai_hub_agent.app.workflow.models import (
    Workflow,
    WorkflowCondition,
    WorkflowConditionType,
    WorkflowMetadata,
    WorkflowStatus,
    WorkflowStep,
    WorkflowStepType,
    WorkflowVariable,
    WorkflowVariableScope,
)
from ai_hub_agent.app.workflow.runtime import WorkflowRuntime
from ai_hub_agent.app.desktop.commands import (
    HotkeyCommand,
    HotkeyParameters,
    KeyPressCommand,
    KeyPressParameters,
    TypeTextCommand,
    TypeTextParameters,
)


class ValidationFileSystemService:
    def assert_exists(self, path: str) -> dict[str, Any]:
        file_path = Path(path)
        if not file_path.exists():
            raise FileNotFoundError(f"file not found: {file_path}")
        return {
            "path": str(file_path),
            "exists": True,
            "size": file_path.stat().st_size,
        }


class ValidationMissionStartResponse(AppModel):
    workflow_id: UUID
    instance_id: UUID
    status: WorkflowStatus
    file_path: str


class ValidationEventRecord(AppModel):
    event_type: str
    source: str
    timestamp: datetime
    payload: dict[str, Any] = Field(default_factory=dict)


class ValidationSummaryResponse(AppModel):
    application_status: str
    current_workflow: dict[str, Any] | None = None
    current_task: dict[str, Any] | None = None
    current_step: dict[str, Any] | None = None
    current_status: str | None = None
    events_published: int = 0
    running_providers: list[ProviderMetadata] = Field(default_factory=list)
    execution_time_ms: float = 0.0
    mission_result: dict[str, Any] | None = None
    recent_events: list[ValidationEventRecord] = Field(default_factory=list)


@dataclass(slots=True)
class ValidationMonitor:
    event_bus: EventBus
    _lock: RLock = field(default_factory=RLock, init=False, repr=False)
    _counts: dict[str, int] = field(default_factory=dict, init=False, repr=False)
    _recent_events: deque[ValidationEventRecord] = field(
        default_factory=lambda: deque(maxlen=50), init=False, repr=False
    )
    active_instance_id: UUID | None = None
    active_workflow_id: UUID | None = None
    last_result: dict[str, Any] | None = None
    started_at: datetime | None = None
    finished_at: datetime | None = None

    def __post_init__(self) -> None:
        for event_name in (
            "TASK_CREATED",
            "TASK_UPDATED",
            "TASK_STARTED",
            "TASK_PAUSED",
            "TASK_RESUMED",
            "TASK_COMPLETED",
            "TASK_FAILED",
            "TASK_CANCELLED",
            "TASK_PROGRESS_UPDATED",
            "TASK_TIMEOUT",
            "TASK_RETRY",
            "TASK_REMOVED",
            "COMMAND_CREATED",
            "COMMAND_STARTED",
            "COMMAND_COMPLETED",
            "COMMAND_FAILED",
            "WINDOW_CHANGED",
            "CLIPBOARD_UPDATED",
            "SCREENSHOT_CAPTURED",
            "MOUSE_MOVED",
            "KEYBOARD_INPUT",
            "WORKFLOW_CREATED",
            "WORKFLOW_STARTED",
            "WORKFLOW_PAUSED",
            "WORKFLOW_RESUMED",
            "WORKFLOW_COMPLETED",
            "WORKFLOW_FAILED",
            "WORKFLOW_CANCELLED",
            "WORKFLOW_STEP_STARTED",
            "WORKFLOW_STEP_COMPLETED",
            "WORKFLOW_STEP_FAILED",
            "WORKFLOW_WAITING",
            "WORKFLOW_PROGRESS",
            "PROVIDER_REGISTERED",
            "PROVIDER_UNREGISTERED",
            "PROVIDER_CONNECTED",
            "PROVIDER_DISCONNECTED",
            "PROVIDER_HEALTH_CHANGED",
            "SESSION_CREATED",
            "SESSION_CLOSED",
            "SESSION_UPDATED",
            "MESSAGE_SENT",
            "MESSAGE_RECEIVED",
            "STREAM_STARTED",
            "STREAM_COMPLETED",
            "STREAM_CANCELLED",
            "CLIPBOARD_CHANGED",
            "SYSTEM_UPDATED",
            "PROCESS_UPDATED",
        ):
            self.event_bus.subscribe(event_name, self._record_event)

    def _record_event(self, event: BaseEvent) -> None:
        with self._lock:
            self._counts[event.event_type] = self._counts.get(event.event_type, 0) + 1
            self._recent_events.append(
                ValidationEventRecord(
                    event_type=event.event_type,
                    source=event.source,
                    timestamp=event.timestamp,
                    payload=event.payload,
                )
            )

    def set_active_mission(self, *, workflow_id: UUID, instance_id: UUID) -> None:
        with self._lock:
            self.active_workflow_id = workflow_id
            self.active_instance_id = instance_id
            self.started_at = datetime.now(timezone.utc)
            self.finished_at = None
            self.last_result = None

    def set_result(self, result: dict[str, Any]) -> None:
        with self._lock:
            self.last_result = result
            self.finished_at = datetime.now(timezone.utc)

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            return {
                "events_published": sum(self._counts.values()),
                "counts": dict(self._counts),
                "recent_events": list(self._recent_events),
                "active_instance_id": None
                if self.active_instance_id is None
                else str(self.active_instance_id),
                "active_workflow_id": None
                if self.active_workflow_id is None
                else str(self.active_workflow_id),
                "last_result": self.last_result,
                "started_at": self.started_at,
                "finished_at": self.finished_at,
            }


router = APIRouter(prefix="/validation", tags=["Validation"])


def _validation_monitor(request: Request, event_bus: EventBus | None = None) -> ValidationMonitor:
    monitor = getattr(request.app.state, "validation_monitor", None)
    if monitor is not None and (event_bus is None or monitor.event_bus is event_bus):
        return monitor
    container = get_container(request)
    monitor = ValidationMonitor(event_bus=event_bus or container.event_bus)
    request.app.state.validation_monitor = monitor
    return monitor


def _validation_file_path() -> Path:
    return Path(__file__).resolve().parents[5] / "data" / "AIHubDemo.txt"


def _ensure_validation_service(service_registry: ServiceRegistry) -> None:
    try:
        service_registry.resolve("validation_fs")
    except KeyError:
        service_registry.register_instance("validation_fs", ValidationFileSystemService())


def _build_notepad_demo_workflow(file_path: Path) -> Workflow:
    return Workflow(
        name="Notepad Demo",
        description="First autonomous mission for validation",
        metadata=WorkflowMetadata(
            owner="validation",
            created_by="validation",
            source="validation",
            tags=["demo", "notepad", "validation"],
        ),
        variables=[
            WorkflowVariable(
                name="mission_file_path",
                value=str(file_path),
                scope=WorkflowVariableScope.WORKFLOW,
            )
        ],
        steps=[
            WorkflowStep(
                name="Create mission task",
                step_type=WorkflowStepType.CREATE_TASK,
                parameters={
                    "task": {
                        "name": "Notepad Demo Mission",
                        "description": "Validation mission for the AI Hub Agent platform",
                        "source": "validation",
                        "owner": "validation",
                        "category": "demo",
                    }
                },
            ),
            WorkflowStep(
                name="Open Run dialog",
                step_type=WorkflowStepType.EXECUTE_COMMAND,
                parameters={
                    "command": HotkeyCommand(
                        parameters=HotkeyParameters(keys=["winleft", "r"])
                    )
                },
            ),
            WorkflowStep(
                name="Launch Notepad",
                step_type=WorkflowStepType.EXECUTE_COMMAND,
                parameters={
                    "command": TypeTextCommand(
                        parameters=TypeTextParameters(text="notepad", interval=0.0)
                    )
                },
            ),
            WorkflowStep(
                name="Confirm launch",
                step_type=WorkflowStepType.EXECUTE_COMMAND,
                parameters={
                    "command": KeyPressCommand(parameters=KeyPressParameters(key="enter"))
                },
            ),
            WorkflowStep(
                name="Wait for Notepad",
                step_type=WorkflowStepType.CONDITION,
                condition=WorkflowCondition(
                    condition_type=WorkflowConditionType.WINDOW,
                    window_title="Notepad",
                    timeout=15.0,
                ),
            ),
            WorkflowStep(
                name="Type mission text",
                step_type=WorkflowStepType.EXECUTE_COMMAND,
                parameters={
                    "command": TypeTextCommand(
                        parameters=TypeTextParameters(
                            text=(
                                "Hello from AI Hub Agent\n\n"
                                "This is the first autonomous mission."
                            ),
                            interval=0.0,
                        )
                    )
                },
            ),
            WorkflowStep(
                name="Open save dialog",
                step_type=WorkflowStepType.EXECUTE_COMMAND,
                parameters={
                    "command": HotkeyCommand(
                        parameters=HotkeyParameters(keys=["ctrl", "s"])
                    )
                },
            ),
            WorkflowStep(
                name="Wait for save dialog",
                step_type=WorkflowStepType.DELAY,
                parameters={"seconds": 0.75},
            ),
            WorkflowStep(
                name="Enter file path",
                step_type=WorkflowStepType.EXECUTE_COMMAND,
                parameters={
                    "command": TypeTextCommand(
                        parameters=TypeTextParameters(text=str(file_path), interval=0.0)
                    )
                },
            ),
            WorkflowStep(
                name="Save file",
                step_type=WorkflowStepType.EXECUTE_COMMAND,
                parameters={
                    "command": KeyPressCommand(parameters=KeyPressParameters(key="enter"))
                },
            ),
            WorkflowStep(
                name="Verify file exists",
                step_type=WorkflowStepType.CALL_SERVICE,
                parameters={
                    "service_name": "validation_fs",
                    "method": "assert_exists",
                    "arguments": [str(file_path)],
                },
            ),
            WorkflowStep(
                name="Close Notepad",
                step_type=WorkflowStepType.EXECUTE_COMMAND,
                parameters={
                    "command": HotkeyCommand(
                        parameters=HotkeyParameters(keys=["alt", "f4"])
                    )
                },
            ),
        ],
    )


@router.get("/summary", response_model=ValidationSummaryResponse)
def validation_summary(
    request: Request,
    runtime: WorkflowRuntime = Depends(get_workflow_runtime),
    provider_manager: ProviderManager = Depends(get_provider_manager),
) -> ValidationSummaryResponse:
    container = get_container(request)
    monitor = _validation_monitor(request, runtime.event_bus)
    snapshot = monitor.snapshot()
    state: StateManager = container.state_manager
    task_manager: TaskManager = container.task_manager
    app_state = state.current
    workflow_summary: dict[str, Any] | None = app_state.current_workflow
    current_step: dict[str, Any] | None = None
    mission_result: dict[str, Any] | None = snapshot["last_result"]
    execution_time_ms = 0.0
    current_status: str | None = None

    instance_id = snapshot["active_instance_id"]
    if instance_id is not None:
        try:
            instance = runtime.get_instance(UUID(instance_id))
        except KeyError:
            instance = None
        if instance is not None:
            current_step_model = runtime.current_step(instance.instance_id)
            current_step = None if current_step_model is None else current_step_model.model_dump(mode="json")
            workflow_summary = instance.model_dump(mode="json")
            execution_time_ms = instance.statistics.duration_ms
            current_status = instance.status.value
            if instance.status in {
                WorkflowStatus.COMPLETED,
                WorkflowStatus.FAILED,
                WorkflowStatus.CANCELLED,
                WorkflowStatus.TIMEOUT,
            }:
                result = runtime.result(instance.instance_id)
                mission_result = None if result is None else result.model_dump(mode="json")
                execution_time_ms = 0.0 if result is None else result.duration_ms
    current_task = None
    if app_state.running_tasks:
        current_task = next(iter(app_state.running_tasks.values()))
    else:
        tasks = task_manager.list_tasks()
        if tasks:
            current_task = tasks[-1].model_dump(mode="json")

    running_providers = [
        provider
        for provider in provider_manager.list_providers()
        if provider.status in {ProviderStatus.LOADED, ProviderStatus.CONNECTED}
    ]

    return ValidationSummaryResponse(
        application_status=app_state.application_status,
        current_workflow=workflow_summary,
        current_task=current_task,
        current_step=current_step,
        current_status=current_status,
        events_published=snapshot["events_published"],
        running_providers=running_providers,
        execution_time_ms=execution_time_ms,
        mission_result=mission_result,
        recent_events=snapshot["recent_events"],
    )


@router.post("/notepad-demo/start", response_model=ValidationMissionStartResponse)
def start_notepad_demo(
    request: Request,
    runtime: WorkflowRuntime = Depends(get_workflow_runtime),
) -> ValidationMissionStartResponse:
    container = get_container(request)
    monitor = _validation_monitor(request, runtime.event_bus)
    _ensure_validation_service(container.service_registry)
    _ensure_validation_service(runtime.service_registry)
    file_path = _validation_file_path()
    workflow = _build_notepad_demo_workflow(file_path)
    registered_workflow = runtime.register_workflow(workflow)
    instance = runtime.start(registered_workflow.workflow_id, input_data={"mission": "notepad-demo"})
    monitor.set_active_mission(
        workflow_id=registered_workflow.workflow_id,
        instance_id=instance.instance_id,
    )
    return ValidationMissionStartResponse(
        workflow_id=registered_workflow.workflow_id,
        instance_id=instance.instance_id,
        status=instance.status,
        file_path=str(file_path),
    )
