from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from ai_hub_agent.app.state.models import ApplicationState


class StateStore(Protocol):
    def load(self) -> ApplicationState | None:
        """Load the persisted state, if any."""

    def save(self, state: ApplicationState) -> None:
        """Persist the provided state."""


@dataclass(slots=True)
class InMemoryStateStore:
    state: ApplicationState | None = None

    def load(self) -> ApplicationState | None:
        return self.state

    def save(self, state: ApplicationState) -> None:
        self.state = state
