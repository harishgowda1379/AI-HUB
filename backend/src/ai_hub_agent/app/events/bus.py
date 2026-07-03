from __future__ import annotations

import asyncio
import inspect
from collections import defaultdict
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from threading import RLock
from uuid import uuid4

from ai_hub_agent.app.core.logging import logger
from ai_hub_agent.app.events.models import BaseEvent

EventHandler = Callable[[BaseEvent], Awaitable[None] | None]


@dataclass(slots=True)
class Subscription:
    subscription_id: str
    handler: EventHandler


class EventBus:
    def __init__(self) -> None:
        self._lock = RLock()
        self._subscriptions: dict[str, list[Subscription]] = defaultdict(list)

    def register_event(self, event_name: str) -> None:
        with self._lock:
            self._subscriptions.setdefault(event_name, [])
        logger.bind(event_name=event_name).info("Event registered")

    def subscribe(self, event_name: str, handler: EventHandler) -> str:
        subscription_id = str(uuid4())
        with self._lock:
            self._subscriptions[event_name].append(
                Subscription(subscription_id=subscription_id, handler=handler)
            )
        logger.bind(event_name=event_name, subscription_id=subscription_id).info(
            "Event subscriber added"
        )
        return subscription_id

    def unsubscribe(self, event_name: str, subscription_id: str) -> bool:
        with self._lock:
            subscribers = self._subscriptions.get(event_name, [])
            before = len(subscribers)
            self._subscriptions[event_name] = [
                subscription
                for subscription in subscribers
                if subscription.subscription_id != subscription_id
            ]
            removed = len(self._subscriptions[event_name]) != before

        if removed:
            logger.bind(event_name=event_name, subscription_id=subscription_id).info(
                "Event subscriber removed"
            )
        return removed

    def list_events(self) -> list[str]:
        with self._lock:
            return sorted(self._subscriptions.keys())

    async def publish(self, event: BaseEvent) -> None:
        with self._lock:
            subscriptions = list(self._subscriptions.get(event.event_type, []))

        logger.bind(
            event_id=str(event.event_id),
            event_type=event.event_type,
            source=event.source,
            correlation_id=event.correlation_id,
            subscriber_count=len(subscriptions),
        ).info("Event published")

        for subscription in subscriptions:
            await self._deliver(subscription, event)

    def publish_sync(self, event: BaseEvent) -> None:
        try:
            asyncio.get_running_loop()
        except RuntimeError:
            asyncio.run(self.publish(event))
            return

        raise RuntimeError("publish_sync cannot be used from a running event loop")

    async def _deliver(self, subscription: Subscription, event: BaseEvent) -> None:
        try:
            result = subscription.handler(event)
            if inspect.isawaitable(result):
                await result
        except Exception:
            logger.bind(
                event_id=str(event.event_id),
                event_type=event.event_type,
                subscription_id=subscription.subscription_id,
            ).exception("Event subscriber failed")

