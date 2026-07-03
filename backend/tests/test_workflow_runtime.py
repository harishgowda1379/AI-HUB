from __future__ import annotations

import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from uuid import UUID

from fastapi.testclient import TestClient

from ai_hub_agent.app.api.workflow import (
    WorkflowControlRequest,
    WorkflowMoveRequest,
    WorkflowStartRequest,
)
from ai_hub_agent.app.core.settings import Settings
from ai_hub_agent.app.events.bus import EventBus
from ai_hub_agent.app.events.models import BaseEvent
from ai_hub_agent.app.factory import create_app
from ai_hub_agent.app.desktop.commands import MoveMouseCommand, MoveMouseParameters
from ai_hub_agent.app.desktop.models import CommandResult, CommandStatus
from ai_hub_agent.app.perception.models import ClipboardSnapshot, SystemSnapshot, WindowSnapshot
from ai_hub_agent.app.services.registry import ServiceRegistry
from ai_hub_agent.app.state.manager import StateManager
from ai_hub_agent.app.tasks.manager import TaskManager
from ai_hub_agent.app.tasks.models import TaskCreate, TaskStatus
from ai_hub_agent.app.tasks.repository import InMemoryTaskRepository
from ai_hub_agent.app.tasks.queue import TaskQueue
from ai_hub_agent.app.workflow.models import (
    Workflow,
    WorkflowCondition,
    WorkflowConditionType,
    WorkflowContext,
    WorkflowHistory,
    WorkflowInstance,
    WorkflowMetadata,
    WorkflowResult,
    WorkflowStatus,
    WorkflowStep,
    WorkflowStepType,
    WorkflowVariable,
    WorkflowVariableScope,
)
from ai_hub_agent.app.workflow.runtime import WorkflowRuntime


@dataclass(slots=True)
class FakeDesktopEngine:
    calls: list[object] = field(default_factory=list)

    def execute(self, command):
        self.calls.append(command)
        return CommandResult(
            command_id=command.command_id,
            command_name=command.command_name,
            status=CommandStatus.COMPLETED,
            success=True,
            started_at=datetime.now(timezone.utc),
            finished_at=datetime.now(timezone.utc),
            duration_ms=1.0,
            output={"ok": True},
        )


@dataclass(slots=True)
class FakePerceptionEngine:
    window: WindowSnapshot | None = None
    clipboard: ClipboardSnapshot = field(
        default_factory=lambda: ClipboardSnapshot(text="", last_updated_at=datetime.now(timezone.utc))
    )
    system: SystemSnapshot = field(default_factory=SystemSnapshot)

    def get_window(self) -> WindowSnapshot | None:
        return self.window

    def get_clipboard(self) -> ClipboardSnapshot:
        return self.clipboard

    def get_mouse(self):  # pragma: no cover - not used in workflow tests
        return {"x": 0, "y": 0}

    def get_processes(self):  # pragma: no cover - not used in workflow tests
        return {"processes": []}

    def get_system(self) -> SystemSnapshot:
        return self.system


@dataclass(slots=True)
class FlakyService:
    attempts: int = 0

    def invoke(self) -> dict[str, str]:
        self.attempts += 1
        if self.attempts == 1:
            raise RuntimeError("transient")
        return {"status": "ok"}


@dataclass(slots=True)
class FakeWorkflowRuntimeForApi:
    instance: WorkflowInstance | None = None
    workflow: Workflow | None = None

    def start(self, workflow, *, input_data=None) -> WorkflowInstance:
        workflow_obj = workflow
        if isinstance(workflow, UUID):
            if self.workflow is None:
                raise KeyError("workflow not registered")
            workflow_obj = self.workflow
        self.instance = WorkflowInstance(
            workflow_id=workflow_obj.workflow_id,
            workflow_name=workflow_obj.name,
            status=WorkflowStatus.RUNNING,
            context=WorkflowContext(input=input_data or {}),
        )
        self.instance.history = WorkflowHistory(
            workflow_id=workflow_obj.workflow_id,
            instance_id=self.instance.instance_id,
        )
        return self.instance

    def get_instance(self, instance_id: UUID) -> WorkflowInstance:
        if self.instance is None:
            raise KeyError("workflow instance not found")
        return self.instance

    def pause(self, instance_id: UUID) -> WorkflowInstance:
        if self.instance is None:
            raise KeyError("workflow instance not found")
        self.instance.status = WorkflowStatus.PAUSED
        return self.instance

    def resume(self, instance_id: UUID) -> WorkflowInstance:
        if self.instance is None:
            raise KeyError("workflow instance not found")
        self.instance.status = WorkflowStatus.RUNNING
        return self.instance

    def cancel(self, instance_id: UUID) -> WorkflowInstance:
        if self.instance is None:
            raise KeyError("workflow instance not found")
        self.instance.status = WorkflowStatus.CANCELLED
        return self.instance

    def register_workflow(self, workflow) -> Workflow:
        self.workflow = workflow
        return workflow

    def shutdown(self, *, wait: bool = False) -> None:
        return None


def build_runtime() -> tuple[WorkflowRuntime, EventBus, TaskManager, FakeDesktopEngine, FakePerceptionEngine, ServiceRegistry]:
    event_bus = EventBus()
    task_manager = TaskManager(
        repository=InMemoryTaskRepository(),
        queue=TaskQueue(),
        event_bus=event_bus,
    )
    desktop_engine = FakeDesktopEngine()
    perception_engine = FakePerceptionEngine(
        window=WindowSnapshot(title="Editor", process_name="Code.exe", handle=11),
        clipboard=ClipboardSnapshot(text="ready", last_updated_at=datetime.now(timezone.utc)),
        system=SystemSnapshot(cpu_usage=10.0, memory_usage=20.0, disk_usage=30.0),
    )
    state_manager = StateManager()
    service_registry = ServiceRegistry()
    runtime = WorkflowRuntime(
        event_bus=event_bus,
        task_manager=task_manager,
        desktop_engine=desktop_engine,
        perception_engine=perception_engine,
        state_manager=state_manager,
        service_registry=service_registry,
    )
    return runtime, event_bus, task_manager, desktop_engine, perception_engine, service_registry


def wait_for_status(runtime: WorkflowRuntime, instance_id: UUID, status: WorkflowStatus, timeout: float = 5.0) -> WorkflowStatus:
    deadline = time.time() + timeout
    while time.time() < deadline:
        current = runtime.get_instance(instance_id)
        if current.status == status:
            return current.status
        time.sleep(0.05)
    raise AssertionError(f"workflow never reached {status}")


def wait_for_event(events: list[str], event_name: str, timeout: float = 2.0) -> None:
    deadline = time.time() + timeout
    while time.time() < deadline:
        if event_name in events:
            return
        time.sleep(0.05)
    raise AssertionError(f"event never published: {event_name}")


def build_workflow(*, timeout: float | None = None) -> Workflow:
    return Workflow(
        name="Sample Workflow",
        description="workflow runtime test",
        metadata=WorkflowMetadata(owner="test-suite", created_by="test-suite"),
        variables=[WorkflowVariable(name="seed", value="alpha", scope=WorkflowVariableScope.WORKFLOW)],
        steps=[
            WorkflowStep(
                name="Set variable",
                step_type=WorkflowStepType.SET_VARIABLE,
                parameters={"name": "greeting", "value": "hello"},
            ),
            WorkflowStep(
                name="Create task",
                step_type=WorkflowStepType.CREATE_TASK,
                parameters={"task": {"name": "generated-task", "source": "workflow-test"}},
            ),
            WorkflowStep(
                name="Execute command",
                step_type=WorkflowStepType.EXECUTE_COMMAND,
                parameters={
                    "command": MoveMouseCommand(
                        parameters=MoveMouseParameters(x=5, y=7, duration=0.0)
                    )
                },
            ),
            WorkflowStep(
                name="Publish event",
                step_type=WorkflowStepType.PUBLISH_EVENT,
                parameters={
                    "event_type": "WORKFLOW_TEST_EVENT",
                    "payload": {"value": "published"},
                },
            ),
        ],
    )


def test_workflow_lifecycle_variables_steps_history_and_progress() -> None:
    runtime, event_bus, task_manager, desktop_engine, _, _ = build_runtime()
    workflow = build_workflow()
    events: list[str] = []
    for event_name in (
        "WORKFLOW_CREATED",
        "WORKFLOW_STARTED",
        "WORKFLOW_STEP_STARTED",
        "WORKFLOW_STEP_COMPLETED",
        "WORKFLOW_COMPLETED",
        "WORKFLOW_PROGRESS",
        "WORKFLOW_TEST_EVENT",
    ):
        event_bus.register_event(event_name)
        event_bus.subscribe(event_name, lambda event, name=event_name: events.append(name))

    instance = runtime.start(workflow, input_data={"source": "test"})
    wait_for_status(runtime, instance.instance_id, WorkflowStatus.COMPLETED)
    final_instance = runtime.get_instance(instance.instance_id)

    assert final_instance.progress == 100
    assert final_instance.context.runtime_variables["greeting"] == "hello"
    assert len(final_instance.history.entries) >= 4
    assert desktop_engine.calls
    assert task_manager.list_tasks()
    assert "WORKFLOW_STARTED" in events
    wait_for_event(events, "WORKFLOW_COMPLETED")
    assert "WORKFLOW_COMPLETED" in events
    runtime.shutdown(wait=True)


def test_workflow_waits_for_event_condition_and_resumes() -> None:
    runtime, event_bus, _, _, _, _ = build_runtime()
    workflow = Workflow(
        name="Waiting Workflow",
        steps=[
            WorkflowStep(
                name="Wait for clipboard change",
                step_type=WorkflowStepType.CONDITION,
                condition=WorkflowCondition(
                    condition_type=WorkflowConditionType.EVENT,
                    event_name="CLIPBOARD_CHANGED",
                    timeout=2.0,
                ),
            ),
            WorkflowStep(
                name="Set after wait",
                step_type=WorkflowStepType.SET_VARIABLE,
                parameters={"name": "after_wait", "value": True},
            ),
        ],
    )

    instance = runtime.start(workflow)
    wait_for_status(runtime, instance.instance_id, WorkflowStatus.WAITING)
    event_bus.publish_sync(
        BaseEvent(
            source="test-suite",
            event_type="CLIPBOARD_CHANGED",
            payload={"text": "changed"},
        )
    )
    wait_for_status(runtime, instance.instance_id, WorkflowStatus.COMPLETED)
    assert runtime.get_variable(instance.instance_id, "after_wait") is True
    runtime.shutdown(wait=True)


def test_workflow_retry_logic_and_service_calls() -> None:
    runtime, _, _, _, _, service_registry = build_runtime()
    flaky = FlakyService()
    service_registry.register_instance("flaky", flaky)
    workflow = Workflow(
        name="Retry Workflow",
        steps=[
            WorkflowStep(
                name="Call service",
                step_type=WorkflowStepType.CALL_SERVICE,
                retry_limit=1,
                parameters={"service_name": "flaky", "method": "invoke"},
            )
        ],
    )

    instance = runtime.start(workflow)
    wait_for_status(runtime, instance.instance_id, WorkflowStatus.COMPLETED)
    final_instance = runtime.get_instance(instance.instance_id)

    assert flaky.attempts == 2
    assert final_instance.statistics.retries == 1
    assert final_instance.context.output["flaky"] == {"status": "ok"}
    runtime.shutdown(wait=True)


def test_workflow_pause_resume_cancel_and_timeout() -> None:
    runtime, _, _, _, _, _ = build_runtime()
    pause_workflow = Workflow(
        name="Pause Workflow",
        steps=[
            WorkflowStep(
                name="Delay",
                step_type=WorkflowStepType.DELAY,
                parameters={"seconds": 0.4},
            )
        ],
    )
    paused = runtime.start(pause_workflow)
    time.sleep(0.05)
    runtime.pause(paused.instance_id)
    wait_for_status(runtime, paused.instance_id, WorkflowStatus.PAUSED)
    runtime.resume(paused.instance_id)
    wait_for_status(runtime, paused.instance_id, WorkflowStatus.COMPLETED)

    cancel_workflow = Workflow(
        name="Cancel Workflow",
        steps=[
            WorkflowStep(
                name="Delay",
                step_type=WorkflowStepType.DELAY,
                parameters={"seconds": 0.4},
            )
        ],
    )
    cancelled = runtime.start(cancel_workflow)
    time.sleep(0.05)
    runtime.cancel(cancelled.instance_id, reason="stop")
    wait_for_status(runtime, cancelled.instance_id, WorkflowStatus.CANCELLED)

    timeout_workflow = Workflow(
        name="Timeout Workflow",
        steps=[
            WorkflowStep(
                name="Timed wait",
                step_type=WorkflowStepType.CONDITION,
                condition=WorkflowCondition(
                    condition_type=WorkflowConditionType.EVENT,
                    event_name="NEVER_HAPPENS",
                    timeout=0.1,
                ),
            )
        ],
    )
    timed = runtime.start(timeout_workflow)
    wait_for_status(runtime, timed.instance_id, WorkflowStatus.TIMEOUT)
    runtime.shutdown(wait=True)


def test_workflow_rest_endpoints_support_mvp_verification() -> None:
    app = create_app(Settings())
    fake_runtime = FakeWorkflowRuntimeForApi()
    app.state.container.workflow_runtime = fake_runtime

    workflow = build_workflow()

    with TestClient(app) as client:
        start_response = client.post(
            "/workflow/start",
            json=WorkflowStartRequest(workflow=workflow, input={"source": "api"}).model_dump(mode="json"),
        )
        assert start_response.status_code == 200
        instance_id = start_response.json()["instance_id"]
        status_response = client.get("/workflow/status", params={"instance_id": instance_id})
        assert status_response.status_code == 200
        pause_response = client.post(
            "/workflow/pause",
            json=WorkflowControlRequest(instance_id=UUID(instance_id)).model_dump(mode="json"),
        )
        assert pause_response.status_code == 200
        resume_response = client.post(
            "/workflow/resume",
            json=WorkflowControlRequest(instance_id=UUID(instance_id)).model_dump(mode="json"),
        )
        assert resume_response.status_code == 200
        cancel_response = client.post(
            "/workflow/cancel",
            json=WorkflowControlRequest(instance_id=UUID(instance_id)).model_dump(mode="json"),
        )
        assert cancel_response.status_code == 200
