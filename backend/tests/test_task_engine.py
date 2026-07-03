from __future__ import annotations

from uuid import uuid4

import pytest

from ai_hub_agent.app.events.bus import EventBus
from ai_hub_agent.app.tasks.manager import TaskManager
from ai_hub_agent.app.tasks.models import TaskPriority, TaskStatus, TaskCreate, TaskUpdate
from ai_hub_agent.app.tasks.queue import TaskQueue
from ai_hub_agent.app.tasks.repository import InMemoryTaskRepository


def build_manager() -> TaskManager:
    return TaskManager(
        repository=InMemoryTaskRepository(),
        queue=TaskQueue(),
        event_bus=EventBus(),
    )


def create_task(manager: TaskManager, name: str, **overrides):
    task = TaskCreate(name=name, **overrides)
    return manager.create_task(task)


def test_task_creation_and_event_publishing() -> None:
    event_bus = EventBus()
    manager = TaskManager(
        repository=InMemoryTaskRepository(),
        queue=TaskQueue(),
        event_bus=event_bus,
    )

    events: list[str] = []
    event_bus.subscribe("TASK_CREATED", lambda event: events.append(event.event_type))

    task = create_task(manager, "Draft module spec")

    assert task.status == TaskStatus.CREATED
    assert manager.get_task(task.task_id) is not None
    assert events == ["TASK_CREATED"]


def test_queue_operations() -> None:
    queue = TaskQueue()
    low = uuid4()
    high = uuid4()
    critical = uuid4()

    queue.enqueue(low, TaskPriority.LOW)
    queue.enqueue(high, TaskPriority.HIGH)
    queue.enqueue(critical, TaskPriority.CRITICAL)

    assert queue.count() == 3
    assert queue.peek().task_id == critical
    assert queue.dequeue().task_id == critical
    assert queue.reorder(low, 0) is True
    assert queue.remove(high) is True
    assert queue.count() == 1
    queue.clear()
    assert queue.count() == 0


def test_dependency_validation_and_parent_child_links() -> None:
    manager = build_manager()
    parent = create_task(manager, "Parent")
    dependency_a = create_task(manager, "Dependency A")
    dependency_b = create_task(manager, "Dependency B")

    child = create_task(
        manager,
        "Child",
        parent_task=parent.task_id,
        dependency_list=[dependency_a.task_id, dependency_b.task_id],
    )

    refreshed_parent = manager.get_task(parent.task_id)
    assert refreshed_parent is not None
    assert child.task_id in refreshed_parent.child_tasks
    assert manager.can_be_ready(child.task_id) is False

    manager.queue_task(dependency_a.task_id)
    manager.start_task(dependency_a.task_id)
    manager.complete_task(dependency_a.task_id)

    manager.queue_task(dependency_b.task_id)
    manager.start_task(dependency_b.task_id)
    manager.complete_task(dependency_b.task_id)
    assert manager.can_be_ready(child.task_id) is True

    queued = manager.assign_queue(child.task_id)
    assert queued.status == TaskStatus.QUEUED


def test_status_transitions() -> None:
    manager = build_manager()
    task = create_task(manager, "Lifecycle")
    manager.queue_task(task.task_id)
    started = manager.start_task(task.task_id)
    assert started.status == TaskStatus.RUNNING

    paused = manager.pause_task(task.task_id)
    assert paused.status == TaskStatus.PAUSED

    resumed = manager.resume_task(task.task_id)
    assert resumed.status == TaskStatus.RUNNING

    completed = manager.complete_task(task.task_id, result={"ok": True})
    assert completed.status == TaskStatus.COMPLETED
    assert completed.progress == 100
    assert completed.finished_at is not None


def test_retry_logic_and_progress_updates() -> None:
    manager = build_manager()
    task = create_task(manager, "Retryable", retry_limit=1)

    manager.queue_task(task.task_id)
    manager.start_task(task.task_id)
    progress = manager.update_progress(task.task_id, 45)
    assert progress.progress == 45

    failed = manager.fail_task(task.task_id, "boom")
    assert failed.status == TaskStatus.FAILED

    retried = manager.retry_task(task.task_id)
    assert retried.retry_count == 1
    assert retried.status == TaskStatus.QUEUED

    with pytest.raises(ValueError):
        manager.retry_task(task.task_id)


def test_invalid_status_transition_rejected() -> None:
    manager = build_manager()
    task = create_task(manager, "Invalid transition")
    manager.queue_task(task.task_id)
    manager.start_task(task.task_id)
    manager.complete_task(task.task_id)

    with pytest.raises(ValueError):
        manager.update_task(task.task_id, TaskUpdate(status=TaskStatus.RUNNING))
