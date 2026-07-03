from __future__ import annotations

from dataclasses import dataclass, field
from threading import RLock
from uuid import UUID
from typing import Protocol

from ai_hub_agent.app.tasks.models import Task


class TaskRepository(Protocol):
    def add(self, task: Task) -> Task:
        """Store a new task."""

    def get(self, task_id: UUID) -> Task | None:
        """Retrieve a task by identifier."""

    def update(self, task: Task) -> Task:
        """Update an existing task."""

    def delete(self, task_id: UUID) -> bool:
        """Delete a task by identifier."""

    def list(self) -> list[Task]:
        """List all tasks."""


@dataclass(slots=True)
class InMemoryTaskRepository:
    tasks: dict[UUID, Task] = field(default_factory=dict)
    _lock: RLock = field(default_factory=RLock, init=False, repr=False)

    def add(self, task: Task) -> Task:
        with self._lock:
            if task.task_id in self.tasks:
                raise ValueError(f"Task '{task.task_id}' is already registered")
            self.tasks[task.task_id] = task.model_copy(deep=True)
            return self.tasks[task.task_id].model_copy(deep=True)

    def get(self, task_id: UUID) -> Task | None:
        with self._lock:
            task = self.tasks.get(task_id)
            return task.model_copy(deep=True) if task is not None else None

    def update(self, task: Task) -> Task:
        with self._lock:
            if task.task_id not in self.tasks:
                raise KeyError(f"Task '{task.task_id}' is not registered")
            self.tasks[task.task_id] = task.model_copy(deep=True)
            return self.tasks[task.task_id].model_copy(deep=True)

    def delete(self, task_id: UUID) -> bool:
        with self._lock:
            return self.tasks.pop(task_id, None) is not None

    def list(self) -> list[Task]:
        with self._lock:
            return [task.model_copy(deep=True) for task in self.tasks.values()]
