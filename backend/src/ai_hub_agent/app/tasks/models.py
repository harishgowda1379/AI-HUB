from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any
from uuid import UUID, uuid4

from pydantic import Field, field_validator, model_validator

from ai_hub_agent.app.models.base import AppModel


class TaskStatus(str, Enum):
    CREATED = "CREATED"
    QUEUED = "QUEUED"
    WAITING = "WAITING"
    READY = "READY"
    RUNNING = "RUNNING"
    PAUSED = "PAUSED"
    BLOCKED = "BLOCKED"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"
    TIMEOUT = "TIMEOUT"


class TaskPriority(str, Enum):
    LOW = "LOW"
    NORMAL = "NORMAL"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class Task(AppModel):
    task_id: UUID = Field(default_factory=uuid4)
    name: str
    description: str = ""
    status: TaskStatus = TaskStatus.CREATED
    priority: TaskPriority = TaskPriority.NORMAL
    category: str = "general"
    source: str = "system"
    owner: str = "system"
    assigned_component: str | None = None
    parent_task: UUID | None = None
    child_tasks: list[UUID] = Field(default_factory=list)
    dependency_list: list[UUID] = Field(default_factory=list)
    retry_count: int = 0
    retry_limit: int = 3
    timeout: int | None = None
    tags: list[str] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)
    input: dict[str, Any] = Field(default_factory=dict)
    output: dict[str, Any] = Field(default_factory=dict)
    result: dict[str, Any] | None = None
    error: str | None = None
    progress: int = 0
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    started_at: datetime | None = None
    finished_at: datetime | None = None
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    @field_validator("progress")
    @classmethod
    def validate_progress(cls, value: int) -> int:
        if not 0 <= value <= 100:
            raise ValueError("progress must be between 0 and 100")
        return value

    @field_validator("retry_count", "retry_limit")
    @classmethod
    def validate_retries(cls, value: int) -> int:
        if value < 0:
            raise ValueError("retry values cannot be negative")
        return value

    @model_validator(mode="after")
    def validate_relationships(self) -> "Task":
        if self.parent_task is not None and self.parent_task == self.task_id:
            raise ValueError("task cannot be its own parent")
        if self.task_id in self.dependency_list:
            raise ValueError("task cannot depend on itself")
        return self


class TaskCreate(AppModel):
    name: str
    description: str = ""
    priority: TaskPriority = TaskPriority.NORMAL
    category: str = "general"
    source: str = "system"
    owner: str = "system"
    assigned_component: str | None = None
    parent_task: UUID | None = None
    dependency_list: list[UUID] = Field(default_factory=list)
    retry_limit: int = 3
    timeout: int | None = None
    tags: list[str] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)
    input: dict[str, Any] = Field(default_factory=dict)


class TaskUpdate(AppModel):
    name: str | None = None
    description: str | None = None
    status: TaskStatus | None = None
    priority: TaskPriority | None = None
    category: str | None = None
    source: str | None = None
    owner: str | None = None
    assigned_component: str | None = None
    parent_task: UUID | None = None
    child_tasks: list[UUID] | None = None
    dependency_list: list[UUID] | None = None
    retry_count: int | None = None
    retry_limit: int | None = None
    timeout: int | None = None
    tags: list[str] | None = None
    metadata: dict[str, Any] | None = None
    input: dict[str, Any] | None = None
    output: dict[str, Any] | None = None
    result: dict[str, Any] | None = None
    error: str | None = None
    progress: int | None = None

