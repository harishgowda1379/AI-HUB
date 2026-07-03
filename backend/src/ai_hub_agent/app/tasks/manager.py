from __future__ import annotations

from datetime import datetime, timezone
from uuid import UUID

from ai_hub_agent.app.core.logging import logger
from ai_hub_agent.app.events.bus import EventBus
from ai_hub_agent.app.events.models import (
    TaskCancelledEvent,
    TaskCompletedEvent,
    TaskCreatedEvent,
    TaskFailedEvent,
    TaskPausedEvent,
    TaskProgressUpdatedEvent,
    TaskRemovedEvent,
    TaskResumedEvent,
    TaskRetryEvent,
    TaskStartedEvent,
    TaskTimeoutEvent,
    TaskUpdatedEvent,
)
from ai_hub_agent.app.tasks.models import Task, TaskCreate, TaskStatus, TaskUpdate
from ai_hub_agent.app.tasks.queue import TaskQueue, TaskQueueItem
from ai_hub_agent.app.tasks.repository import InMemoryTaskRepository, TaskRepository


class TaskManager:
    def __init__(
        self,
        repository: TaskRepository | None = None,
        queue: TaskQueue | None = None,
        event_bus: EventBus | None = None,
    ) -> None:
        self._repository = repository or InMemoryTaskRepository()
        self._queue = queue or TaskQueue()
        self._event_bus = event_bus
        self._register_task_events()

    def create_task(self, task_data: TaskCreate) -> Task:
        task = Task(
            name=task_data.name,
            description=task_data.description,
            priority=task_data.priority,
            category=task_data.category,
            source=task_data.source,
            owner=task_data.owner,
            assigned_component=task_data.assigned_component,
            parent_task=task_data.parent_task,
            dependency_list=task_data.dependency_list,
            retry_limit=task_data.retry_limit,
            timeout=task_data.timeout,
            tags=task_data.tags,
            metadata=task_data.metadata,
            input=task_data.input,
        )
        self._validate_task(task)
        stored = self._repository.add(task)
        self._sync_parent_relationships(previous=None, current=stored)
        logger.bind(task_id=str(stored.task_id), task_name=stored.name).info("Task created")
        self._publish(
            TaskCreatedEvent(
                source=stored.source,
                task_id=str(stored.task_id),
                payload=stored.model_dump(mode="json"),
            )
        )
        return stored

    def register_task(self, task: Task) -> Task:
        self._validate_task(task)
        stored = self._repository.add(task)
        self._sync_parent_relationships(previous=None, current=stored)
        logger.bind(task_id=str(stored.task_id), task_name=stored.name).info("Task registered")
        self._publish(
            TaskCreatedEvent(
                source=stored.source,
                task_id=str(stored.task_id),
                payload=stored.model_dump(mode="json"),
            )
        )
        return stored

    def get_task(self, task_id: UUID) -> Task | None:
        return self._repository.get(task_id)

    def list_tasks(self) -> list[Task]:
        return self._repository.list()

    def update_task(self, task_id: UUID, update: TaskUpdate) -> Task:
        task = self._require_task(task_id)
        payload = task.model_dump()
        update_data = update.model_dump(exclude_none=True)
        if "status" in update_data:
            self._validate_transition(task.status, update_data["status"])
        for field_name, value in update_data.items():
            payload[field_name] = value
        payload["updated_at"] = datetime.now(timezone.utc)
        updated = Task(**payload)
        self._validate_task(updated, existing_task_id=task_id)
        self._sync_parent_relationships(previous=task, current=updated)
        stored = self._repository.update(updated)
        logger.bind(task_id=str(task_id)).info("Task updated")
        self._publish(
            TaskUpdatedEvent(
                source=stored.source,
                task_id=str(stored.task_id),
                payload=stored.model_dump(mode="json"),
            )
        )
        return stored

    def cancel_task(self, task_id: UUID, reason: str | None = None) -> Task:
        task = self._transition_task(task_id, TaskStatus.CANCELLED)
        task.error = reason
        task.finished_at = datetime.now(timezone.utc)
        stored = self._repository.update(task)
        logger.bind(task_id=str(task_id), reason=reason).info("Task cancelled")
        self._publish(
            TaskCancelledEvent(
                source=stored.source,
                task_id=str(stored.task_id),
                payload={"reason": reason},
            )
        )
        return stored

    def queue_task(self, task_id: UUID) -> Task:
        task = self._require_task(task_id)
        self._validate_ready(task)
        task.status = TaskStatus.QUEUED
        task.updated_at = datetime.now(timezone.utc)
        stored = self._repository.update(task)
        self._queue.remove(stored.task_id)
        self._queue.enqueue(stored.task_id, stored.priority)
        logger.bind(task_id=str(task_id), priority=stored.priority.value).info("Task queued")
        self._publish(
            TaskUpdatedEvent(
                source=stored.source,
                task_id=str(stored.task_id),
                payload=stored.model_dump(mode="json"),
            )
        )
        return stored

    def dequeue_task(self) -> Task | None:
        item = self._queue.dequeue()
        if item is None:
            return None
        task = self._require_task(item.task_id)
        return task

    def start_task(self, task_id: UUID) -> Task:
        task = self._transition_task(task_id, TaskStatus.RUNNING)
        task.started_at = task.started_at or datetime.now(timezone.utc)
        task.updated_at = datetime.now(timezone.utc)
        stored = self._repository.update(task)
        logger.bind(task_id=str(task_id)).info("Task started")
        self._publish(
            TaskStartedEvent(
                source=stored.source,
                task_id=str(stored.task_id),
                payload=stored.model_dump(mode="json"),
            )
        )
        return stored

    def pause_task(self, task_id: UUID) -> Task:
        task = self._transition_task(task_id, TaskStatus.PAUSED)
        stored = self._repository.update(task)
        logger.bind(task_id=str(task_id)).info("Task paused")
        self._publish(
            TaskPausedEvent(
                source=stored.source,
                task_id=str(stored.task_id),
                payload=stored.model_dump(mode="json"),
            )
        )
        return stored

    def resume_task(self, task_id: UUID) -> Task:
        task = self._transition_task(task_id, TaskStatus.RUNNING)
        stored = self._repository.update(task)
        logger.bind(task_id=str(task_id)).info("Task resumed")
        self._publish(
            TaskResumedEvent(
                source=stored.source,
                task_id=str(stored.task_id),
                payload=stored.model_dump(mode="json"),
            )
        )
        return stored

    def complete_task(self, task_id: UUID, result: dict[str, object] | None = None) -> Task:
        task = self._transition_task(task_id, TaskStatus.COMPLETED)
        task.result = result or {}
        task.finished_at = datetime.now(timezone.utc)
        task.progress = 100
        stored = self._repository.update(task)
        logger.bind(task_id=str(task_id)).info("Task completed")
        self._publish(
            TaskCompletedEvent(
                source=stored.source,
                task_id=str(stored.task_id),
                payload=stored.model_dump(mode="json"),
            )
        )
        return stored

    def fail_task(self, task_id: UUID, error: str) -> Task:
        task = self._transition_task(task_id, TaskStatus.FAILED)
        task.error = error
        task.finished_at = datetime.now(timezone.utc)
        stored = self._repository.update(task)
        logger.bind(task_id=str(task_id), error=error).info("Task failed")
        self._publish(
            TaskFailedEvent(
                source=stored.source,
                task_id=str(stored.task_id),
                payload={"error": error},
            )
        )
        return stored

    def timeout_task(self, task_id: UUID, error: str | None = None) -> Task:
        task = self._transition_task(task_id, TaskStatus.TIMEOUT)
        task.error = error
        task.finished_at = datetime.now(timezone.utc)
        stored = self._repository.update(task)
        logger.bind(task_id=str(task_id), error=error).info("Task timed out")
        self._publish(
            TaskTimeoutEvent(
                source=stored.source,
                task_id=str(stored.task_id),
                payload={"error": error},
            )
        )
        return stored

    def retry_task(self, task_id: UUID) -> Task:
        task = self._require_task(task_id)
        if task.status not in {TaskStatus.FAILED, TaskStatus.TIMEOUT}:
            raise ValueError("only failed or timed-out tasks can be retried")
        if task.retry_count >= task.retry_limit:
            raise ValueError("retry limit reached")
        task.retry_count += 1
        task.status = TaskStatus.QUEUED
        task.error = None
        task.started_at = None
        task.finished_at = None
        task.updated_at = datetime.now(timezone.utc)
        stored = self._repository.update(task)
        self._queue.remove(stored.task_id)
        self._queue.enqueue(stored.task_id, stored.priority)
        logger.bind(task_id=str(task_id), retry_count=stored.retry_count).info("Task retry scheduled")
        self._publish(
            TaskRetryEvent(
                source=stored.source,
                task_id=str(stored.task_id),
                payload={"retry_count": stored.retry_count},
            )
        )
        return stored

    def update_progress(self, task_id: UUID, progress: int) -> Task:
        task = self._require_task(task_id)
        if not 0 <= progress <= 100:
            raise ValueError("progress must be between 0 and 100")
        task.progress = progress
        task.updated_at = datetime.now(timezone.utc)
        stored = self._repository.update(task)
        logger.bind(task_id=str(task_id), progress=progress).info("Task progress updated")
        self._publish(
            TaskProgressUpdatedEvent(
                source=stored.source,
                task_id=str(stored.task_id),
                payload={"progress": progress},
            )
        )
        return stored

    def remove_task(self, task_id: UUID) -> bool:
        self._queue.remove(task_id)
        removed = self._repository.delete(task_id)
        if removed:
            logger.bind(task_id=str(task_id)).info("Task removed")
            self._publish(
                TaskRemovedEvent(source="task-engine", task_id=str(task_id), payload={})
            )
        return removed

    def can_be_ready(self, task_id: UUID) -> bool:
        task = self._require_task(task_id)
        return self._dependencies_completed(task)

    def assign_queue(self, task_id: UUID) -> Task:
        task = self._require_task(task_id)
        if not self._dependencies_completed(task):
            task.status = TaskStatus.WAITING
            task.updated_at = datetime.now(timezone.utc)
            stored = self._repository.update(task)
            self._publish(
                TaskUpdatedEvent(
                    source=stored.source,
                    task_id=str(stored.task_id),
                    payload=stored.model_dump(mode="json"),
                )
            )
            return stored
        return self.queue_task(task_id)

    def get_queue_count(self) -> int:
        return self._queue.count()

    def list_queue(self) -> list[TaskQueueItem]:
        return self._queue.list()

    def _require_task(self, task_id: UUID) -> Task:
        task = self._repository.get(task_id)
        if task is None:
            raise KeyError(f"Task '{task_id}' is not registered")
        return task

    def _validate_task(self, task: Task, *, existing_task_id: UUID | None = None) -> None:
        if task.retry_count > task.retry_limit:
            raise ValueError("retry_count cannot exceed retry_limit")
        if existing_task_id is not None and task.task_id != existing_task_id:
            raise ValueError("task identifier cannot be changed")
        if len(set(task.dependency_list)) != len(task.dependency_list):
            raise ValueError("dependency list cannot contain duplicates")
        if task.parent_task is not None:
            self._require_task(task.parent_task)
        for dependency_id in task.dependency_list:
            self._require_task(dependency_id)
        if task.parent_task is not None and task.task_id == task.parent_task:
            raise ValueError("task cannot be its own parent")
        if task.task_id in task.dependency_list:
            raise ValueError("task cannot depend on itself")
        self._validate_dependency_cycle(task.task_id, task.dependency_list)

    def _validate_dependency_cycle(self, task_id: UUID, dependencies: list[UUID]) -> None:
        visited: set[UUID] = set()

        def visit(current_id: UUID) -> None:
            if current_id in visited:
                raise ValueError("dependency cycle detected")
            visited.add(current_id)
            current = self._repository.get(current_id)
            if current is None:
                return
            for dependency_id in current.dependency_list:
                if dependency_id == task_id:
                    raise ValueError("dependency cycle detected")
                visit(dependency_id)

        for dependency_id in dependencies:
            visit(dependency_id)

    def _dependencies_completed(self, task: Task) -> bool:
        for dependency_id in task.dependency_list:
            dependency = self._repository.get(dependency_id)
            if dependency is None or dependency.status != TaskStatus.COMPLETED:
                return False
        return True

    def _validate_ready(self, task: Task) -> None:
        if not self._dependencies_completed(task):
            raise ValueError("task dependencies are not completed")
        if task.status in {TaskStatus.CANCELLED, TaskStatus.COMPLETED, TaskStatus.FAILED, TaskStatus.TIMEOUT}:
            raise ValueError("task cannot be queued from a terminal state")

    def _transition_task(self, task_id: UUID, target_status: TaskStatus) -> Task:
        task = self._require_task(task_id)
        allowed = {
            TaskStatus.CREATED: {
                TaskStatus.QUEUED,
                TaskStatus.WAITING,
                TaskStatus.READY,
                TaskStatus.CANCELLED,
                TaskStatus.FAILED,
                TaskStatus.TIMEOUT,
            },
            TaskStatus.QUEUED: {
                TaskStatus.WAITING,
                TaskStatus.READY,
                TaskStatus.RUNNING,
                TaskStatus.PAUSED,
                TaskStatus.BLOCKED,
                TaskStatus.CANCELLED,
                TaskStatus.FAILED,
                TaskStatus.TIMEOUT,
            },
            TaskStatus.WAITING: {
                TaskStatus.READY,
                TaskStatus.QUEUED,
                TaskStatus.BLOCKED,
                TaskStatus.CANCELLED,
            },
            TaskStatus.READY: {
                TaskStatus.RUNNING,
                TaskStatus.BLOCKED,
                TaskStatus.CANCELLED,
            },
            TaskStatus.RUNNING: {
                TaskStatus.PAUSED,
                TaskStatus.COMPLETED,
                TaskStatus.FAILED,
                TaskStatus.TIMEOUT,
                TaskStatus.BLOCKED,
                TaskStatus.CANCELLED,
            },
            TaskStatus.PAUSED: {
                TaskStatus.RUNNING,
                TaskStatus.BLOCKED,
                TaskStatus.CANCELLED,
            },
            TaskStatus.BLOCKED: {
                TaskStatus.WAITING,
                TaskStatus.READY,
                TaskStatus.CANCELLED,
            },
            TaskStatus.FAILED: {TaskStatus.QUEUED, TaskStatus.CANCELLED},
            TaskStatus.TIMEOUT: {TaskStatus.QUEUED, TaskStatus.CANCELLED},
            TaskStatus.COMPLETED: set(),
            TaskStatus.CANCELLED: set(),
        }
        if target_status not in allowed[task.status]:
            raise ValueError(f"invalid task transition: {task.status} -> {target_status}")
        task.status = target_status
        task.updated_at = datetime.now(timezone.utc)
        return task

    def _validate_transition(self, current_status: TaskStatus, target_status: TaskStatus) -> None:
        allowed = {
            TaskStatus.CREATED: {
                TaskStatus.CREATED,
                TaskStatus.QUEUED,
                TaskStatus.WAITING,
                TaskStatus.READY,
                TaskStatus.RUNNING,
                TaskStatus.PAUSED,
                TaskStatus.BLOCKED,
                TaskStatus.COMPLETED,
                TaskStatus.FAILED,
                TaskStatus.CANCELLED,
                TaskStatus.TIMEOUT,
            },
            TaskStatus.QUEUED: {
                TaskStatus.QUEUED,
                TaskStatus.WAITING,
                TaskStatus.READY,
                TaskStatus.RUNNING,
                TaskStatus.PAUSED,
                TaskStatus.BLOCKED,
                TaskStatus.COMPLETED,
                TaskStatus.FAILED,
                TaskStatus.CANCELLED,
                TaskStatus.TIMEOUT,
            },
            TaskStatus.WAITING: {
                TaskStatus.WAITING,
                TaskStatus.READY,
                TaskStatus.QUEUED,
                TaskStatus.BLOCKED,
                TaskStatus.CANCELLED,
            },
            TaskStatus.READY: {
                TaskStatus.READY,
                TaskStatus.RUNNING,
                TaskStatus.BLOCKED,
                TaskStatus.CANCELLED,
            },
            TaskStatus.RUNNING: {
                TaskStatus.RUNNING,
                TaskStatus.PAUSED,
                TaskStatus.COMPLETED,
                TaskStatus.FAILED,
                TaskStatus.TIMEOUT,
                TaskStatus.BLOCKED,
                TaskStatus.CANCELLED,
            },
            TaskStatus.PAUSED: {
                TaskStatus.PAUSED,
                TaskStatus.RUNNING,
                TaskStatus.BLOCKED,
                TaskStatus.CANCELLED,
            },
            TaskStatus.BLOCKED: {
                TaskStatus.BLOCKED,
                TaskStatus.WAITING,
                TaskStatus.READY,
                TaskStatus.CANCELLED,
            },
            TaskStatus.FAILED: {
                TaskStatus.FAILED,
                TaskStatus.QUEUED,
                TaskStatus.CANCELLED,
            },
            TaskStatus.TIMEOUT: {
                TaskStatus.TIMEOUT,
                TaskStatus.QUEUED,
                TaskStatus.CANCELLED,
            },
            TaskStatus.COMPLETED: {TaskStatus.COMPLETED},
            TaskStatus.CANCELLED: {TaskStatus.CANCELLED},
        }
        if target_status not in allowed[current_status]:
            raise ValueError(f"invalid task transition: {current_status} -> {target_status}")

    def _sync_parent_relationships(self, previous: Task | None, current: Task) -> None:
        if previous is not None and previous.parent_task == current.parent_task:
            return

        if current.parent_task is None:
            if previous is not None and previous.parent_task is not None:
                old_parent = self._repository.get(previous.parent_task)
                if old_parent is not None and current.task_id in old_parent.child_tasks:
                    old_parent.child_tasks = [
                        child_id
                        for child_id in old_parent.child_tasks
                        if child_id != current.task_id
                    ]
                    old_parent.updated_at = datetime.now(timezone.utc)
                    self._repository.update(old_parent)
            return

        parent = self._repository.get(current.parent_task)
        if parent is None:
            raise KeyError(f"Parent task '{current.parent_task}' is not registered")

        if previous is not None and previous.parent_task is not None and previous.parent_task != current.parent_task:
            old_parent = self._repository.get(previous.parent_task)
            if old_parent is not None and current.task_id in old_parent.child_tasks:
                old_parent.child_tasks = [
                    child_id for child_id in old_parent.child_tasks if child_id != current.task_id
                ]
                old_parent.updated_at = datetime.now(timezone.utc)
                self._repository.update(old_parent)

        if current.task_id not in parent.child_tasks:
            parent.child_tasks.append(current.task_id)
            parent.updated_at = datetime.now(timezone.utc)
            self._repository.update(parent)

    def _register_task_events(self) -> None:
        if self._event_bus is None:
            return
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
        ):
            self._event_bus.register_event(event_name)

    def _publish(self, event) -> None:
        if self._event_bus is None:
            return
        self._event_bus.publish_sync(event)
