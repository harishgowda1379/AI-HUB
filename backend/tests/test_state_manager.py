from __future__ import annotations

from ai_hub_agent.app.state.manager import StateManager
from ai_hub_agent.app.state.store import InMemoryStateStore


def test_state_manager_updates_and_snapshots_state() -> None:
    store = InMemoryStateStore()
    manager = StateManager(store=store)

    updated = manager.update(
        application_status="running",
        connected_ai_providers={"provider-a": {"status": "connected"}},
    )

    snapshot = manager.snapshot()

    assert updated.application_status == "running"
    assert snapshot.connected_ai_providers["provider-a"]["status"] == "connected"
    assert store.load() is not None
    assert store.load().application_status == "running"


def test_state_manager_returns_copies() -> None:
    manager = StateManager()

    snapshot = manager.snapshot()
    snapshot.application_status = "mutated"

    assert manager.snapshot().application_status != "mutated"

