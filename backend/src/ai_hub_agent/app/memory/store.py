from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Protocol

from ai_hub_agent.app.memory.models import MemoryQuery, MemoryRecord


class MemoryStore(Protocol):
    def upsert(self, record: MemoryRecord) -> MemoryRecord:
        """Store or update a memory record."""

    def get(self, memory_id: str) -> MemoryRecord | None:
        """Get a single memory record by identifier."""

    def delete(self, memory_id: str) -> bool:
        """Delete a memory record by identifier."""

    def list(self, query: MemoryQuery | None = None) -> list[MemoryRecord]:
        """List memory records matching the query."""


@dataclass(slots=True)
class InMemoryMemoryStore:
    records: dict[str, MemoryRecord] = field(default_factory=dict)

    def upsert(self, record: MemoryRecord) -> MemoryRecord:
        updated = record.model_copy(deep=True)
        updated.updated_at = datetime.now(timezone.utc)
        self.records[str(updated.memory_id)] = updated
        return updated.model_copy(deep=True)

    def get(self, memory_id: str) -> MemoryRecord | None:
        record = self.records.get(memory_id)
        return record.model_copy(deep=True) if record is not None else None

    def delete(self, memory_id: str) -> bool:
        return self.records.pop(memory_id, None) is not None

    def list(self, query: MemoryQuery | None = None) -> list[MemoryRecord]:
        records = list(self.records.values())
        if query is None:
            return [record.model_copy(deep=True) for record in records[:]]

        def matches(record: MemoryRecord) -> bool:
            if query.scope is not None and record.scope != query.scope:
                return False
            if query.correlation_id is not None and record.correlation_id != query.correlation_id:
                return False
            for key, value in query.metadata_filter.items():
                if record.metadata.get(key) != value:
                    return False
            return True

        return [record.model_copy(deep=True) for record in records if matches(record)][
            : query.limit
        ]
