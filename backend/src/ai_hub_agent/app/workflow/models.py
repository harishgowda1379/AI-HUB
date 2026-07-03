from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any
from uuid import UUID, uuid4

from pydantic import Field, field_validator, model_validator

from ai_hub_agent.app.models.base import AppModel


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class WorkflowStatus(str, Enum):
    CREATED = "CREATED"
    READY = "READY"
    RUNNING = "RUNNING"
    PAUSED = "PAUSED"
    WAITING = "WAITING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"
    TIMEOUT = "TIMEOUT"


class WorkflowVariableScope(str, Enum):
    WORKFLOW = "WORKFLOW"
    STEP = "STEP"
    GLOBAL = "GLOBAL"


class WorkflowStepType(str, Enum):
    EXECUTE_COMMAND = "EXECUTE_COMMAND"
    WAIT = "WAIT"
    CONDITION = "CONDITION"
    SET_VARIABLE = "SET_VARIABLE"
    GET_VARIABLE = "GET_VARIABLE"
    DELAY = "DELAY"
    PUBLISH_EVENT = "PUBLISH_EVENT"
    CALL_SERVICE = "CALL_SERVICE"
    CREATE_TASK = "CREATE_TASK"
    COMPLETE_TASK = "COMPLETE_TASK"
    FAIL_WORKFLOW = "FAIL_WORKFLOW"


class WorkflowConditionType(str, Enum):
    EVENT = "EVENT"
    WINDOW = "WINDOW"
    CLIPBOARD = "CLIPBOARD"
    TASK = "TASK"
    SYSTEM_STATE = "SYSTEM_STATE"
    CUSTOM = "CUSTOM"


class WorkflowTriggerType(str, Enum):
    MANUAL = "MANUAL"
    EVENT = "EVENT"
    CONDITION = "CONDITION"


class WorkflowVariable(AppModel):
    name: str
    value: Any = None
    scope: WorkflowVariableScope = WorkflowVariableScope.WORKFLOW
    metadata: dict[str, Any] = Field(default_factory=dict)


class WorkflowCondition(AppModel):
    condition_type: WorkflowConditionType
    event_name: str | None = None
    window_title: str | None = None
    clipboard_contains: str | None = None
    task_id: UUID | None = None
    task_status: str | None = None
    system_key: str | None = None
    expected_value: Any = None
    timeout: float | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class WorkflowTrigger(AppModel):
    trigger_type: WorkflowTriggerType = WorkflowTriggerType.MANUAL
    event_name: str | None = None
    condition: WorkflowCondition | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class WorkflowMetadata(AppModel):
    version: str = "1.0"
    description: str = ""
    tags: list[str] = Field(default_factory=list)
    owner: str = "system"
    source: str = "workflow-runtime"
    created_by: str = "system"
    metadata: dict[str, Any] = Field(default_factory=dict)


class WorkflowStep(AppModel):
    step_id: UUID = Field(default_factory=uuid4)
    name: str
    description: str = ""
    step_type: WorkflowStepType
    parameters: dict[str, Any] = Field(default_factory=dict)
    condition: WorkflowCondition | None = None
    timeout: float | None = None
    retry_limit: int = 0
    tags: list[str] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)

    @field_validator("retry_limit")
    @classmethod
    def validate_retry_limit(cls, value: int) -> int:
        if value < 0:
            raise ValueError("retry_limit cannot be negative")
        return value

    @field_validator("timeout")
    @classmethod
    def validate_timeout(cls, value: float | None) -> float | None:
        if value is not None and value < 0:
            raise ValueError("timeout cannot be negative")
        return value


class Workflow(AppModel):
    workflow_id: UUID = Field(default_factory=uuid4)
    name: str
    description: str = ""
    steps: list[WorkflowStep] = Field(default_factory=list)
    triggers: list[WorkflowTrigger] = Field(default_factory=list)
    variables: list[WorkflowVariable] = Field(default_factory=list)
    metadata: WorkflowMetadata = Field(default_factory=WorkflowMetadata)
    created_at: datetime = Field(default_factory=utcnow)
    updated_at: datetime = Field(default_factory=utcnow)

    @model_validator(mode="after")
    def validate_steps(self) -> "Workflow":
        identifiers = [step.step_id for step in self.steps]
        if len(identifiers) != len(set(identifiers)):
            raise ValueError("workflow step identifiers must be unique")
        return self


class WorkflowHistoryEntry(AppModel):
    step_id: UUID | None = None
    step_name: str | None = None
    step_type: WorkflowStepType | None = None
    status: WorkflowStatus
    started_at: datetime = Field(default_factory=utcnow)
    finished_at: datetime | None = None
    duration_ms: float = 0.0
    input: dict[str, Any] = Field(default_factory=dict)
    output: dict[str, Any] = Field(default_factory=dict)
    error: str | None = None
    retry_count: int = 0
    metadata: dict[str, Any] = Field(default_factory=dict)


class WorkflowHistory(AppModel):
    workflow_id: UUID
    instance_id: UUID
    entries: list[WorkflowHistoryEntry] = Field(default_factory=list)


class WorkflowStatistics(AppModel):
    steps_total: int = 0
    steps_completed: int = 0
    steps_failed: int = 0
    retries: int = 0
    waits: int = 0
    commands_executed: int = 0
    tasks_created: int = 0
    tasks_completed: int = 0
    started_at: datetime | None = None
    finished_at: datetime | None = None
    duration_ms: float = 0.0


class WorkflowContext(AppModel):
    input: dict[str, Any] = Field(default_factory=dict)
    output: dict[str, Any] = Field(default_factory=dict)
    runtime_variables: dict[str, Any] = Field(default_factory=dict)
    execution_history: list[WorkflowHistoryEntry] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)
    current_state: dict[str, Any] = Field(default_factory=dict)
    metadata: dict[str, Any] = Field(default_factory=dict)


class WorkflowInstance(AppModel):
    instance_id: UUID = Field(default_factory=uuid4)
    workflow_id: UUID
    workflow_name: str
    status: WorkflowStatus = WorkflowStatus.CREATED
    current_step_index: int = 0
    current_step_id: UUID | None = None
    progress: int = 0
    context: WorkflowContext = Field(default_factory=WorkflowContext)
    history: WorkflowHistory | None = None
    statistics: WorkflowStatistics = Field(default_factory=WorkflowStatistics)
    timeout: float | None = None
    error: str | None = None
    created_at: datetime = Field(default_factory=utcnow)
    started_at: datetime | None = None
    paused_at: datetime | None = None
    finished_at: datetime | None = None
    updated_at: datetime = Field(default_factory=utcnow)
    metadata: dict[str, Any] = Field(default_factory=dict)

    @field_validator("progress")
    @classmethod
    def validate_progress(cls, value: int) -> int:
        if not 0 <= value <= 100:
            raise ValueError("progress must be between 0 and 100")
        return value


class WorkflowResult(AppModel):
    instance_id: UUID
    workflow_id: UUID
    workflow_name: str
    status: WorkflowStatus
    context: WorkflowContext
    history: WorkflowHistory
    statistics: WorkflowStatistics
    started_at: datetime | None = None
    finished_at: datetime | None = None
    duration_ms: float = 0.0
    error: str | None = None


class WorkflowStepResult(AppModel):
    workflow_id: UUID
    instance_id: UUID
    step_id: UUID
    step_name: str
    step_type: WorkflowStepType
    status: WorkflowStatus
    output: dict[str, Any] = Field(default_factory=dict)
    error: str | None = None
