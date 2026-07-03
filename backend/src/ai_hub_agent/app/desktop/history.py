from __future__ import annotations

from datetime import datetime, timezone
from typing import Protocol
from dataclasses import dataclass, field
from threading import RLock
from uuid import UUID

from ai_hub_agent.app.desktop.models import (
    CommandHistoryEntry,
    CommandResult,
    CommandStatus,
)


class CommandHistoryStore(Protocol):
    def save(self, entry: CommandHistoryEntry) -> None:
        """Persist or update a command history entry."""

    def get(self, command_id: UUID) -> CommandHistoryEntry | None:
        """Get a command history entry."""

    def list(self) -> list[CommandHistoryEntry]:
        """Return all history entries."""

    def update_result(self, command_id: UUID, result: CommandResult) -> None:
        """Update the stored execution result."""


@dataclass(slots=True)
class InMemoryCommandHistoryStore:
    entries: dict[UUID, CommandHistoryEntry] = field(default_factory=dict)
    _lock: RLock = field(default_factory=RLock, init=False, repr=False)

    def save(self, entry: CommandHistoryEntry) -> None:
        with self._lock:
            existing = self.entries.get(entry.command.command_id)
            if existing is None:
                self.entries[entry.command.command_id] = entry
                return

            existing.attempts += 1
            existing.status = CommandStatus.CREATED
            existing.result = None
            existing.error = None
            existing.updated_at = datetime.now(timezone.utc)

    def get(self, command_id: UUID) -> CommandHistoryEntry | None:
        with self._lock:
            return self.entries.get(command_id)

    def list(self) -> list[CommandHistoryEntry]:
        with self._lock:
            return list(self.entries.values())

    def update_result(self, command_id: UUID, result: CommandResult) -> None:
        with self._lock:
            entry = self.entries.get(command_id)
            if entry is None:
                raise KeyError(f"Command '{command_id}' is not registered")
            entry.status = result.status
            entry.result = result
            entry.error = result.error
            entry.updated_at = result.finished_at
