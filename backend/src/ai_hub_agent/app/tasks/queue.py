from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import IntEnum
from threading import RLock
from uuid import UUID

from ai_hub_agent.app.core.logging import logger
from ai_hub_agent.app.tasks.models import TaskPriority


class QueuePriority(IntEnum):
    LOW = 0
    NORMAL = 1
    HIGH = 2
    CRITICAL = 3

    @classmethod
    def from_task_priority(cls, priority: TaskPriority) -> "QueuePriority":
        return cls[priority.value]


@dataclass(slots=True)
class TaskQueueItem:
    task_id: UUID
    priority: QueuePriority
    enqueued_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    sequence: int = 0


class TaskQueue:
    def __init__(self) -> None:
        self._lock = RLock()
        self._items: list[TaskQueueItem] = []
        self._sequence = 0

    def enqueue(self, task_id: UUID, priority: TaskPriority) -> TaskQueueItem:
        with self._lock:
            item = TaskQueueItem(
                task_id=task_id,
                priority=QueuePriority.from_task_priority(priority),
                sequence=self._sequence,
            )
            self._sequence += 1
            self._items.append(item)
            self._sort_locked()

        logger.bind(task_id=str(task_id), priority=priority.value).info("Task enqueued")
        return self._clone(item)

    def dequeue(self) -> TaskQueueItem | None:
        with self._lock:
            if not self._items:
                return None
            item = self._items.pop(0)

        logger.bind(task_id=str(item.task_id), priority=item.priority.name).info(
            "Task dequeued"
        )
        return self._clone(item)

    def peek(self) -> TaskQueueItem | None:
        with self._lock:
            if not self._items:
                return None
            return self._clone(self._items[0])

    def remove(self, task_id: UUID) -> bool:
        with self._lock:
            before = len(self._items)
            self._items = [item for item in self._items if item.task_id != task_id]
            removed = len(self._items) != before

        if removed:
            logger.bind(task_id=str(task_id)).info("Task removed from queue")
        return removed

    def clear(self) -> None:
        with self._lock:
            self._items.clear()
        logger.info("Task queue cleared")

    def reorder(self, task_id: UUID, position: int) -> bool:
        with self._lock:
            for index, item in enumerate(self._items):
                if item.task_id == task_id:
                    moved_item = self._items.pop(index)
                    position = max(0, min(position, len(self._items)))
                    self._items.insert(position, moved_item)
                    logger.bind(task_id=str(task_id), position=position).info(
                        "Task queue reordered"
                    )
                    return True
        return False

    def list(self) -> list[TaskQueueItem]:
        with self._lock:
            return [self._clone(item) for item in self._items]

    def count(self) -> int:
        with self._lock:
            return len(self._items)

    def _sort_locked(self) -> None:
        self._items.sort(key=lambda item: (-int(item.priority), item.sequence))

    @staticmethod
    def _clone(item: TaskQueueItem) -> TaskQueueItem:
        return TaskQueueItem(
            task_id=item.task_id,
            priority=item.priority,
            enqueued_at=item.enqueued_at,
            sequence=item.sequence,
        )
