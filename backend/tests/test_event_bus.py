from __future__ import annotations

import asyncio

from ai_hub_agent.app.events.bus import EventBus
from ai_hub_agent.app.events.models import BaseEvent


def test_event_bus_handles_sync_and_async_handlers() -> None:
    bus = EventBus()
    bus.register_event("WORKFLOW_STARTED")

    received: list[tuple[str, str]] = []

    def sync_handler(event: BaseEvent) -> None:
        received.append(("sync", event.payload["value"]))

    async def async_handler(event: BaseEvent) -> None:
        received.append(("async", event.payload["value"]))

    bus.subscribe("WORKFLOW_STARTED", sync_handler)
    bus.subscribe("WORKFLOW_STARTED", async_handler)

    asyncio.run(
        bus.publish(
            BaseEvent(
                source="test-suite",
                event_type="WORKFLOW_STARTED",
                payload={"value": "payload"},
            )
        )
    )

    assert received == [("sync", "payload"), ("async", "payload")]


def test_event_bus_unsubscribes_and_isolates_errors() -> None:
    bus = EventBus()
    bus.register_event("TASK_COMPLETED")

    received: list[str] = []

    def failing_handler(_: BaseEvent) -> None:
        raise RuntimeError("boom")

    def good_handler(event: BaseEvent) -> None:
        received.append(event.event_type)

    subscription_id = bus.subscribe("TASK_COMPLETED", failing_handler)
    bus.subscribe("TASK_COMPLETED", good_handler)

    asyncio.run(
        bus.publish(
            BaseEvent(
                source="test-suite",
                event_type="TASK_COMPLETED",
            )
        )
    )

    assert received == ["TASK_COMPLETED"]
    assert bus.unsubscribe("TASK_COMPLETED", subscription_id) is True

