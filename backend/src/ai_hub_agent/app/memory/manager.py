from __future__ import annotations

from ai_hub_agent.app.core.logging import logger
from ai_hub_agent.app.memory.models import MemoryQuery, MemoryRecord
from ai_hub_agent.app.memory.store import InMemoryMemoryStore, MemoryStore


class MemoryManager:
    def __init__(self, store: MemoryStore | None = None) -> None:
        self._store = store or InMemoryMemoryStore()

    def upsert(self, record: MemoryRecord) -> MemoryRecord:
        stored = self._store.upsert(record)
        logger.bind(memory_id=str(stored.memory_id), scope=stored.scope).info(
            "Memory upserted"
        )
        return stored

    def get(self, memory_id: str) -> MemoryRecord | None:
        return self._store.get(memory_id)

    def delete(self, memory_id: str) -> bool:
        deleted = self._store.delete(memory_id)
        if deleted:
            logger.bind(memory_id=memory_id).info("Memory deleted")
        return deleted

    def list(self, query: MemoryQuery | None = None) -> list[MemoryRecord]:
        return self._store.list(query)

