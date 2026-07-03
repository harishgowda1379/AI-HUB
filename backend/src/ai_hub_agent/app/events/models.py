from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Literal
from uuid import UUID, uuid4

from pydantic import Field

from ai_hub_agent.app.models.base import AppModel


class BaseEvent(AppModel):
    event_id: UUID = Field(default_factory=uuid4)
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    source: str
    event_type: str
    payload: dict[str, Any] = Field(default_factory=dict)
    metadata: dict[str, Any] = Field(default_factory=dict)
    correlation_id: str | None = None


class WorkflowEvent(BaseEvent):
    event_type: Literal["WORKFLOW_EVENT"] = "WORKFLOW_EVENT"
    workflow_id: str | None = None


class PluginEvent(BaseEvent):
    event_type: Literal["PLUGIN_EVENT"] = "PLUGIN_EVENT"
    plugin_id: str | None = None


class WindowEvent(BaseEvent):
    event_type: Literal["WINDOW_EVENT"] = "WINDOW_EVENT"
    window_id: str | None = None


class ApprovalEvent(BaseEvent):
    event_type: Literal["APPROVAL_EVENT"] = "APPROVAL_EVENT"
    approval_id: str | None = None


class SystemEvent(BaseEvent):
    event_type: Literal["SYSTEM_EVENT"] = "SYSTEM_EVENT"


class TaskEvent(BaseEvent):
    event_type: Literal["TASK_EVENT"] = "TASK_EVENT"
    task_id: str | None = None


class TaskCreatedEvent(TaskEvent):
    event_type: Literal["TASK_CREATED"] = "TASK_CREATED"


class TaskUpdatedEvent(TaskEvent):
    event_type: Literal["TASK_UPDATED"] = "TASK_UPDATED"


class TaskStartedEvent(TaskEvent):
    event_type: Literal["TASK_STARTED"] = "TASK_STARTED"


class TaskPausedEvent(TaskEvent):
    event_type: Literal["TASK_PAUSED"] = "TASK_PAUSED"


class TaskResumedEvent(TaskEvent):
    event_type: Literal["TASK_RESUMED"] = "TASK_RESUMED"


class TaskCompletedEvent(TaskEvent):
    event_type: Literal["TASK_COMPLETED"] = "TASK_COMPLETED"


class TaskFailedEvent(TaskEvent):
    event_type: Literal["TASK_FAILED"] = "TASK_FAILED"


class TaskCancelledEvent(TaskEvent):
    event_type: Literal["TASK_CANCELLED"] = "TASK_CANCELLED"


class TaskProgressUpdatedEvent(TaskEvent):
    event_type: Literal["TASK_PROGRESS_UPDATED"] = "TASK_PROGRESS_UPDATED"


class TaskTimeoutEvent(TaskEvent):
    event_type: Literal["TASK_TIMEOUT"] = "TASK_TIMEOUT"


class TaskRetryEvent(TaskEvent):
    event_type: Literal["TASK_RETRY"] = "TASK_RETRY"


class TaskRemovedEvent(TaskEvent):
    event_type: Literal["TASK_REMOVED"] = "TASK_REMOVED"


class DesktopEvent(BaseEvent):
    event_type: str = "DESKTOP_EVENT"


class PerceptionEvent(BaseEvent):
    event_type: str = "PERCEPTION_EVENT"


class DesktopCommandEvent(DesktopEvent):
    command_id: str | None = None
    command_name: str | None = None


class CommandCreatedEvent(DesktopCommandEvent):
    event_type: Literal["COMMAND_CREATED"] = "COMMAND_CREATED"


class CommandStartedEvent(DesktopCommandEvent):
    event_type: Literal["COMMAND_STARTED"] = "COMMAND_STARTED"


class CommandCompletedEvent(DesktopCommandEvent):
    event_type: Literal["COMMAND_COMPLETED"] = "COMMAND_COMPLETED"


class CommandFailedEvent(DesktopCommandEvent):
    event_type: Literal["COMMAND_FAILED"] = "COMMAND_FAILED"


class MouseMovedEvent(DesktopEvent):
    event_type: Literal["MOUSE_MOVED"] = "MOUSE_MOVED"
    command_id: str | None = None


class KeyboardInputEvent(DesktopEvent):
    event_type: Literal["KEYBOARD_INPUT"] = "KEYBOARD_INPUT"
    command_id: str | None = None


class ClipboardUpdatedEvent(DesktopEvent):
    event_type: Literal["CLIPBOARD_UPDATED"] = "CLIPBOARD_UPDATED"
    command_id: str | None = None


class ScreenshotCapturedEvent(DesktopEvent):
    event_type: Literal["SCREENSHOT_CAPTURED"] = "SCREENSHOT_CAPTURED"
    command_id: str | None = None


class WindowChangedEvent(DesktopEvent):
    event_type: Literal["WINDOW_CHANGED"] = "WINDOW_CHANGED"
    command_id: str | None = None


class ClipboardChangedEvent(PerceptionEvent):
    event_type: Literal["CLIPBOARD_CHANGED"] = "CLIPBOARD_CHANGED"


class SystemUpdatedEvent(PerceptionEvent):
    event_type: Literal["SYSTEM_UPDATED"] = "SYSTEM_UPDATED"


class ProcessUpdatedEvent(PerceptionEvent):
    event_type: Literal["PROCESS_UPDATED"] = "PROCESS_UPDATED"


class ScreenCapturedEvent(PerceptionEvent):
    event_type: Literal["SCREEN_CAPTURED"] = "SCREEN_CAPTURED"


class WorkflowRuntimeEvent(BaseEvent):
    event_type: str = "WORKFLOW_RUNTIME_EVENT"
    workflow_id: str | None = None
    instance_id: str | None = None
    step_id: str | None = None


class WorkflowCreatedEvent(WorkflowRuntimeEvent):
    event_type: Literal["WORKFLOW_CREATED"] = "WORKFLOW_CREATED"


class WorkflowStartedEvent(WorkflowRuntimeEvent):
    event_type: Literal["WORKFLOW_STARTED"] = "WORKFLOW_STARTED"


class WorkflowPausedEvent(WorkflowRuntimeEvent):
    event_type: Literal["WORKFLOW_PAUSED"] = "WORKFLOW_PAUSED"


class WorkflowResumedEvent(WorkflowRuntimeEvent):
    event_type: Literal["WORKFLOW_RESUMED"] = "WORKFLOW_RESUMED"


class WorkflowCompletedEvent(WorkflowRuntimeEvent):
    event_type: Literal["WORKFLOW_COMPLETED"] = "WORKFLOW_COMPLETED"


class WorkflowFailedEvent(WorkflowRuntimeEvent):
    event_type: Literal["WORKFLOW_FAILED"] = "WORKFLOW_FAILED"


class WorkflowCancelledEvent(WorkflowRuntimeEvent):
    event_type: Literal["WORKFLOW_CANCELLED"] = "WORKFLOW_CANCELLED"


class WorkflowTimeoutEvent(WorkflowRuntimeEvent):
    event_type: Literal["WORKFLOW_TIMEOUT"] = "WORKFLOW_TIMEOUT"


class WorkflowStepStartedEvent(WorkflowRuntimeEvent):
    event_type: Literal["WORKFLOW_STEP_STARTED"] = "WORKFLOW_STEP_STARTED"


class WorkflowStepCompletedEvent(WorkflowRuntimeEvent):
    event_type: Literal["WORKFLOW_STEP_COMPLETED"] = "WORKFLOW_STEP_COMPLETED"


class WorkflowStepFailedEvent(WorkflowRuntimeEvent):
    event_type: Literal["WORKFLOW_STEP_FAILED"] = "WORKFLOW_STEP_FAILED"


class WorkflowWaitingEvent(WorkflowRuntimeEvent):
    event_type: Literal["WORKFLOW_WAITING"] = "WORKFLOW_WAITING"


class WorkflowProgressEvent(WorkflowRuntimeEvent):
    event_type: Literal["WORKFLOW_PROGRESS"] = "WORKFLOW_PROGRESS"
    progress: int = 0


class ProviderEvent(BaseEvent):
    event_type: str = "PROVIDER_EVENT"
    provider_id: str | None = None


class ProviderSessionEvent(ProviderEvent):
    session_id: str | None = None


class ProviderRegisteredEvent(ProviderEvent):
    event_type: Literal["PROVIDER_REGISTERED"] = "PROVIDER_REGISTERED"


class ProviderUnregisteredEvent(ProviderEvent):
    event_type: Literal["PROVIDER_UNREGISTERED"] = "PROVIDER_UNREGISTERED"


class ProviderConnectedEvent(ProviderEvent):
    event_type: Literal["PROVIDER_CONNECTED"] = "PROVIDER_CONNECTED"


class ProviderDisconnectedEvent(ProviderEvent):
    event_type: Literal["PROVIDER_DISCONNECTED"] = "PROVIDER_DISCONNECTED"


class ProviderHealthChangedEvent(ProviderEvent):
    event_type: Literal["PROVIDER_HEALTH_CHANGED"] = "PROVIDER_HEALTH_CHANGED"
    health: str | None = None


class SessionCreatedEvent(ProviderSessionEvent):
    event_type: Literal["SESSION_CREATED"] = "SESSION_CREATED"


class SessionClosedEvent(ProviderSessionEvent):
    event_type: Literal["SESSION_CLOSED"] = "SESSION_CLOSED"


class SessionUpdatedEvent(ProviderSessionEvent):
    event_type: Literal["SESSION_UPDATED"] = "SESSION_UPDATED"


class MessageSentEvent(ProviderSessionEvent):
    event_type: Literal["MESSAGE_SENT"] = "MESSAGE_SENT"


class MessageReceivedEvent(ProviderSessionEvent):
    event_type: Literal["MESSAGE_RECEIVED"] = "MESSAGE_RECEIVED"


class StreamStartedEvent(ProviderSessionEvent):
    event_type: Literal["STREAM_STARTED"] = "STREAM_STARTED"


class StreamCompletedEvent(ProviderSessionEvent):
    event_type: Literal["STREAM_COMPLETED"] = "STREAM_COMPLETED"


class StreamCancelledEvent(ProviderSessionEvent):
    event_type: Literal["STREAM_CANCELLED"] = "STREAM_CANCELLED"
