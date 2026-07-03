from __future__ import annotations

from dataclasses import dataclass, field
from threading import RLock
from uuid import UUID

from ai_hub_agent.app.core.logging import logger
from ai_hub_agent.app.providers.models import (
    ProviderError,
    ProviderMessage,
    ProviderSession,
    ProviderSessionStatus,
    ProviderUsage,
    utcnow,
)


@dataclass(slots=True)
class ProviderSessionManager:
    _lock: RLock = field(default_factory=RLock, init=False, repr=False)
    _sessions: dict[UUID, ProviderSession] = field(default_factory=dict, init=False, repr=False)

    def create_session(
        self,
        *,
        provider_id: str,
        context: dict[str, object] | None = None,
        variables: dict[str, object] | None = None,
        metadata: dict[str, object] | None = None,
    ) -> ProviderSession:
        session = ProviderSession(
            provider_id=provider_id,
            context=context or {},
            variables=variables or {},
            metadata=metadata or {},
        )
        session.status = ProviderSessionStatus.ACTIVE
        with self._lock:
            self._sessions[session.session_id] = session.model_copy(deep=True)
        logger.bind(provider_id=provider_id, session_id=str(session.session_id)).info(
            "Provider session created"
        )
        return self.get_session(session.session_id)

    def destroy_session(self, session_id: UUID) -> bool:
        with self._lock:
            removed = self._sessions.pop(session_id, None) is not None
        if removed:
            logger.bind(session_id=str(session_id)).info("Provider session destroyed")
        return removed

    def suspend_session(self, session_id: UUID) -> ProviderSession:
        session = self._require(session_id)
        session.status = ProviderSessionStatus.SUSPENDED
        session.updated_at = utcnow()
        return self._store(session)

    def resume_session(self, session_id: UUID) -> ProviderSession:
        session = self._require(session_id)
        session.status = ProviderSessionStatus.ACTIVE
        session.updated_at = utcnow()
        return self._store(session)

    def close_session(self, session_id: UUID, *, error: ProviderError | None = None) -> ProviderSession:
        session = self._require(session_id)
        session.status = ProviderSessionStatus.CLOSED
        session.updated_at = utcnow()
        session.last_error = error
        return self._store(session)

    def update_context(self, session_id: UUID, changes: dict[str, object]) -> ProviderSession:
        session = self._require(session_id)
        session.context.update(changes)
        session.updated_at = utcnow()
        return self._store(session)

    def append_message(self, session_id: UUID, message: ProviderMessage) -> ProviderSession:
        session = self._require(session_id)
        session.conversation_history.append(message)
        session.updated_at = utcnow()
        session.usage_statistics.request_count += 1
        return self._store(session)

    def set_variable(self, session_id: UUID, name: str, value: object) -> ProviderSession:
        session = self._require(session_id)
        session.variables[name] = value
        session.updated_at = utcnow()
        return self._store(session)

    def get_variable(self, session_id: UUID, name: str) -> object | None:
        return self._require(session_id).variables.get(name)

    def record_usage(self, session_id: UUID, usage: ProviderUsage) -> ProviderSession:
        session = self._require(session_id)
        session.usage_statistics = usage
        session.updated_at = utcnow()
        return self._store(session)

    def get_session(self, session_id: UUID) -> ProviderSession:
        return self._require(session_id)

    def list_sessions(self, provider_id: str | None = None) -> list[ProviderSession]:
        with self._lock:
            sessions = list(self._sessions.values())
        if provider_id is not None:
            sessions = [session for session in sessions if session.provider_id == provider_id]
        return [session.model_copy(deep=True) for session in sessions]

    def _require(self, session_id: UUID) -> ProviderSession:
        with self._lock:
            try:
                return self._sessions[session_id].model_copy(deep=True)
            except KeyError as exc:
                raise KeyError(f"Provider session '{session_id}' is not registered") from exc

    def _store(self, session: ProviderSession) -> ProviderSession:
        session.updated_at = utcnow()
        with self._lock:
            self._sessions[session.session_id] = session.model_copy(deep=True)
        return self.get_session(session.session_id)
