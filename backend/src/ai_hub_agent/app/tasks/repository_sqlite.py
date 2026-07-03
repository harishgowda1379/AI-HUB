from __future__ import annotations

from ai_hub_agent.app.tasks.repository import TaskRepository


class SQLiteTaskRepository(TaskRepository):
    def add(self, task):
        raise NotImplementedError("SQLite persistence is not implemented yet")

    def get(self, task_id):
        raise NotImplementedError("SQLite persistence is not implemented yet")

    def update(self, task):
        raise NotImplementedError("SQLite persistence is not implemented yet")

    def delete(self, task_id):
        raise NotImplementedError("SQLite persistence is not implemented yet")

    def list(self):
        raise NotImplementedError("SQLite persistence is not implemented yet")

