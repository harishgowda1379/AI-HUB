from __future__ import annotations

from dataclasses import dataclass, field
from threading import RLock
from typing import Protocol
from uuid import UUID

from ai_hub_agent.app.workflow.models import Workflow, WorkflowInstance


class WorkflowRepository(Protocol):
    def add(self, workflow: Workflow) -> Workflow:
        ...

    def get(self, workflow_id: UUID) -> Workflow | None:
        ...

    def update(self, workflow: Workflow) -> Workflow:
        ...

    def delete(self, workflow_id: UUID) -> bool:
        ...

    def list(self) -> list[Workflow]:
        ...


class WorkflowInstanceRepository(Protocol):
    def add(self, instance: WorkflowInstance) -> WorkflowInstance:
        ...

    def get(self, instance_id: UUID) -> WorkflowInstance | None:
        ...

    def update(self, instance: WorkflowInstance) -> WorkflowInstance:
        ...

    def delete(self, instance_id: UUID) -> bool:
        ...

    def list(self) -> list[WorkflowInstance]:
        ...


@dataclass(slots=True)
class InMemoryWorkflowRepository:
    workflows: dict[UUID, Workflow] = field(default_factory=dict)
    _lock: RLock = field(default_factory=RLock, init=False, repr=False)

    def add(self, workflow: Workflow) -> Workflow:
        with self._lock:
            self.workflows[workflow.workflow_id] = workflow.model_copy(deep=True)
            return self.workflows[workflow.workflow_id].model_copy(deep=True)

    def get(self, workflow_id: UUID) -> Workflow | None:
        with self._lock:
            workflow = self.workflows.get(workflow_id)
            return workflow.model_copy(deep=True) if workflow is not None else None

    def update(self, workflow: Workflow) -> Workflow:
        with self._lock:
            self.workflows[workflow.workflow_id] = workflow.model_copy(deep=True)
            return self.workflows[workflow.workflow_id].model_copy(deep=True)

    def delete(self, workflow_id: UUID) -> bool:
        with self._lock:
            return self.workflows.pop(workflow_id, None) is not None

    def list(self) -> list[Workflow]:
        with self._lock:
            return [workflow.model_copy(deep=True) for workflow in self.workflows.values()]


@dataclass(slots=True)
class InMemoryWorkflowInstanceRepository:
    instances: dict[UUID, WorkflowInstance] = field(default_factory=dict)
    _lock: RLock = field(default_factory=RLock, init=False, repr=False)

    def add(self, instance: WorkflowInstance) -> WorkflowInstance:
        with self._lock:
            self.instances[instance.instance_id] = instance.model_copy(deep=True)
            return self.instances[instance.instance_id].model_copy(deep=True)

    def get(self, instance_id: UUID) -> WorkflowInstance | None:
        with self._lock:
            instance = self.instances.get(instance_id)
            return instance.model_copy(deep=True) if instance is not None else None

    def update(self, instance: WorkflowInstance) -> WorkflowInstance:
        with self._lock:
            self.instances[instance.instance_id] = instance.model_copy(deep=True)
            return self.instances[instance.instance_id].model_copy(deep=True)

    def delete(self, instance_id: UUID) -> bool:
        with self._lock:
            return self.instances.pop(instance_id, None) is not None

    def list(self) -> list[WorkflowInstance]:
        with self._lock:
            return [instance.model_copy(deep=True) for instance in self.instances.values()]
