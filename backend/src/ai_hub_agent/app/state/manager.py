from __future__ import annotations

from datetime import datetime, timezone
from threading import RLock
from typing import Any

from ai_hub_agent.app.core.logging import logger
from ai_hub_agent.app.state.models import ApplicationState
from ai_hub_agent.app.state.store import InMemoryStateStore, StateStore


class StateManager:
    def __init__(self, store: StateStore | None = None) -> None:
        self._store = store or InMemoryStateStore()
        self._lock = RLock()
        self._state = self._store.load() or ApplicationState()

    def snapshot(self) -> ApplicationState:
        with self._lock:
            return self._state.model_copy(deep=True)

    def replace(self, state: ApplicationState) -> ApplicationState:
        with self._lock:
            self._state = state.model_copy(deep=True)
            self._state.updated_at = datetime.now(timezone.utc)
            self._store.save(self._state.model_copy(deep=True))
        logger.bind(application_status=self._state.application_status).info(
            "Application state replaced"
        )
        return self.snapshot()

    def update(self, **changes: Any) -> ApplicationState:
        with self._lock:
            payload = self._state.model_dump()
            payload.update(changes)
            payload["updated_at"] = datetime.now(timezone.utc)
            self._state = ApplicationState(**payload)
            self._store.save(self._state.model_copy(deep=True))

        logger.bind(changes=changes, application_status=self._state.application_status).info(
            "Application state updated"
        )
        return self.snapshot()

    @property
    def current(self) -> ApplicationState:
        return self.snapshot()
