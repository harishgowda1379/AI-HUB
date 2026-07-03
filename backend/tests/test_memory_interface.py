from __future__ import annotations

from ai_hub_agent.app.memory.manager import MemoryManager
from ai_hub_agent.app.memory.models import MemoryQuery, MemoryRecord, MemoryScope


def test_memory_manager_stores_and_filters_records() -> None:
    manager = MemoryManager()
    record = MemoryRecord(
        scope=MemoryScope.PROJECT,
        content={"title": "Architecture"},
        metadata={"kind": "note"},
        correlation_id="corr-1",
    )

    stored = manager.upsert(record)

    assert stored.content["title"] == "Architecture"
    assert manager.get(str(stored.memory_id)) is not None
    assert (
        manager.list(
            MemoryQuery(scope=MemoryScope.PROJECT, metadata_filter={"kind": "note"})
        )[0].content["title"]
        == "Architecture"
    )
    assert manager.delete(str(stored.memory_id)) is True

