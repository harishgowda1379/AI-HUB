from __future__ import annotations

from dataclasses import dataclass, field
from threading import RLock
from typing import Any
from uuid import UUID

from ai_hub_agent.app.core.logging import logger
from ai_hub_agent.app.events.bus import EventBus
from ai_hub_agent.app.events.models import (
    BaseEvent,
    MessageReceivedEvent,
    MessageSentEvent,
    ProviderConnectedEvent,
    ProviderDisconnectedEvent,
    ProviderHealthChangedEvent,
    ProviderRegisteredEvent,
    ProviderUnregisteredEvent,
    SessionClosedEvent,
    SessionCreatedEvent,
    SessionUpdatedEvent,
    StreamCancelledEvent,
    StreamCompletedEvent,
    StreamStartedEvent,
)
from ai_hub_agent.app.providers.models import (
    Provider,
    ProviderCapability,
    ProviderError,
    ProviderHealth,
    ProviderMessage,
    ProviderMessageRole,
    ProviderMetadata,
    ProviderRequest,
    ProviderResponse,
    ProviderSession,
)
from ai_hub_agent.app.providers.registry import ProviderRegistry
from ai_hub_agent.app.providers.sessions import ProviderSessionManager


@dataclass(slots=True)
class ProviderManager:
    event_bus: EventBus
    registry: ProviderRegistry = field(default_factory=ProviderRegistry)
    session_manager: ProviderSessionManager = field(default_factory=ProviderSessionManager)
    _lock: RLock = field(default_factory=RLock, init=False, repr=False)

    def __post_init__(self) -> None:
        self._register_events()

    def register_provider(
        self,
        provider: Provider,
        metadata: ProviderMetadata,
    ) -> ProviderMetadata:
        stored = self.registry.register(metadata, provider=provider)
        logger.bind(provider_id=stored.provider_id, provider_name=stored.name).info(
            "Provider registered"
        )
        self._publish(
            ProviderRegisteredEvent(
                source="provider-manager",
                provider_id=stored.provider_id,
                payload=stored.model_dump(mode="json"),
            )
        )
        return stored

    def unregister_provider(self, provider_id: str) -> bool:
        registration = self.registry.get(provider_id)
        if registration is not None and registration.provider is not None:
            try:
                registration.provider.shutdown()
            except Exception:
                logger.bind(provider_id=provider_id).exception("Provider shutdown failed")
        removed = self.registry.unregister(provider_id)
        if removed:
            logger.bind(provider_id=provider_id).info("Provider unregistered")
            self._publish(
                ProviderUnregisteredEvent(
                    source="provider-manager",
                    provider_id=provider_id,
                    payload={},
                )
            )
        return removed

    def load_provider(self, provider_id: str) -> Provider:
        registration = self._require_registration(provider_id)
        provider = registration.provider
        if provider is None:
            if registration.factory is None:
                raise ValueError(f"Provider '{provider_id}' cannot be loaded without a factory")
            provider = registration.factory()
            self.registry.mark_loaded(provider_id, provider)
        provider.initialize()
        self.registry.mark_loaded(provider_id, provider)
        logger.bind(provider_id=provider_id).info("Provider loaded")
        return provider

    def unload_provider(self, provider_id: str) -> bool:
        registration = self._require_registration(provider_id)
        provider = registration.provider
        if provider is not None:
            provider.shutdown()
        self.registry.mark_unloaded(provider_id)
        logger.bind(provider_id=provider_id).info("Provider unloaded")
        return True

    def connect_provider(self, provider_id: str, session: ProviderSession | None = None) -> Provider:
        provider = self.get_provider(provider_id)
        if provider is None:
            provider = self.load_provider(provider_id)
        provider.authenticate(session)
        provider.connect(session)
        health = provider.health_check()
        self.registry.mark_connected(provider_id, health=health)
        logger.bind(provider_id=provider_id).info("Provider connected")
        self._publish(
            ProviderConnectedEvent(
                source="provider-manager",
                provider_id=provider_id,
                payload={"health": health.value},
            )
        )
        return provider

    def disconnect_provider(self, provider_id: str) -> bool:
        registration = self._require_registration(provider_id)
        if registration.provider is None:
            return False
        registration.provider.disconnect()
        health = registration.provider.health_check()
        self.registry.mark_disconnected(provider_id, health=health)
        logger.bind(provider_id=provider_id).info("Provider disconnected")
        self._publish(
            ProviderDisconnectedEvent(
                source="provider-manager",
                provider_id=provider_id,
                payload={"health": health.value},
            )
        )
        return True

    def get_provider(self, provider_id: str) -> Provider | None:
        registration = self.registry.get(provider_id)
        return None if registration is None else registration.provider

    def list_providers(self) -> list[ProviderMetadata]:
        return [registration.metadata for registration in self.registry.list()]

    def health_check(self, provider_id: str) -> ProviderHealth:
        provider = self.get_provider(provider_id)
        if provider is None:
            raise KeyError(f"Provider '{provider_id}' is not registered")
        health = provider.health_check()
        self.registry.update_health(provider_id, health)
        logger.bind(provider_id=provider_id, health=health.value).info("Provider health checked")
        self._publish(
            ProviderHealthChangedEvent(
                source="provider-manager",
                provider_id=provider_id,
                health=health.value,
                payload={"health": health.value},
            )
        )
        return health

    def capability_lookup(self, capability_name: str) -> list[ProviderMetadata]:
        matches = []
        for registration in self.registry.list():
            names = [capability.name for capability in registration.metadata.capabilities]
            if capability_name in names:
                matches.append(registration.metadata)
        return matches

    def create_session(
        self,
        provider_id: str,
        *,
        context: dict[str, object] | None = None,
        variables: dict[str, object] | None = None,
        metadata: dict[str, object] | None = None,
    ) -> ProviderSession:
        self._require_registration(provider_id)
        session = self.session_manager.create_session(
            provider_id=provider_id,
            context=context,
            variables=variables,
            metadata=metadata,
        )
        logger.bind(provider_id=provider_id, session_id=str(session.session_id)).info(
            "Provider session created"
        )
        self._publish(
            SessionCreatedEvent(
                source="provider-manager",
                provider_id=provider_id,
                session_id=str(session.session_id),
                payload=session.model_dump(mode="json"),
            )
        )
        return session

    def close_session(
        self,
        session_id: UUID,
        *,
        error: ProviderError | None = None,
    ) -> ProviderSession:
        session = self.session_manager.close_session(session_id, error=error)
        logger.bind(
            provider_id=session.provider_id,
            session_id=str(session.session_id),
        ).info("Provider session closed")
        self._publish(
            SessionClosedEvent(
                source="provider-manager",
                provider_id=session.provider_id,
                session_id=str(session.session_id),
                payload=session.model_dump(mode="json"),
            )
        )
        return session

    def get_session(self, session_id: UUID) -> ProviderSession:
        return self.session_manager.get_session(session_id)

    def list_sessions(self, provider_id: str | None = None) -> list[ProviderSession]:
        return self.session_manager.list_sessions(provider_id)

    def update_session_context(self, session_id: UUID, changes: dict[str, object]) -> ProviderSession:
        session = self.session_manager.update_context(session_id, changes)
        self._publish(
            SessionUpdatedEvent(
                source="provider-manager",
                provider_id=session.provider_id,
                session_id=str(session.session_id),
                payload=session.model_dump(mode="json"),
            )
        )
        return session

    def suspend_session(self, session_id: UUID) -> ProviderSession:
        session = self.session_manager.suspend_session(session_id)
        self._publish(
            SessionUpdatedEvent(
                source="provider-manager",
                provider_id=session.provider_id,
                session_id=str(session.session_id),
                payload={"status": session.status.value},
            )
        )
        return session

    def resume_session(self, session_id: UUID) -> ProviderSession:
        session = self.session_manager.resume_session(session_id)
        self._publish(
            SessionUpdatedEvent(
                source="provider-manager",
                provider_id=session.provider_id,
                session_id=str(session.session_id),
                payload={"status": session.status.value},
            )
        )
        return session

    def send(self, session_id: UUID, request: ProviderRequest) -> ProviderResponse:
        session = self.get_session(session_id)
        provider = self.get_provider(session.provider_id)
        if provider is None:
            raise KeyError(f"Provider '{session.provider_id}' is not registered")
        message_to_record = (
            request.messages[-1]
            if request.messages
            else ProviderMessage(role=ProviderMessageRole.USER)
        )
        self.session_manager.append_message(session_id, message_to_record)
        self._publish(
            MessageSentEvent(
                source="provider-manager",
                provider_id=session.provider_id,
                session_id=str(session.session_id),
                payload=request.model_dump(mode="json"),
            )
        )
        logger.bind(provider_id=session.provider_id, session_id=str(session.session_id)).info(
            "Provider message sent"
        )
        response = provider.send(request)
        if response.message is not None:
            self.session_manager.append_message(session_id, response.message)
        self.session_manager.record_usage(session_id, response.usage)
        self._publish(
            MessageReceivedEvent(
                source="provider-manager",
                provider_id=session.provider_id,
                session_id=str(session.session_id),
                payload=response.model_dump(mode="json"),
            )
        )
        return response

    def receive(self, session_id: UUID) -> ProviderResponse | None:
        session = self.get_session(session_id)
        provider = self.get_provider(session.provider_id)
        if provider is None:
            raise KeyError(f"Provider '{session.provider_id}' is not registered")
        response = provider.receive(session)
        if response is None:
            return None
        self._publish(
            MessageReceivedEvent(
                source="provider-manager",
                provider_id=session.provider_id,
                session_id=str(session.session_id),
                payload=response.model_dump(mode="json"),
            )
        )
        return response

    def stream(self, session_id: UUID, request: ProviderRequest):
        session = self.get_session(session_id)
        provider = self.get_provider(session.provider_id)
        if provider is None:
            raise KeyError(f"Provider '{session.provider_id}' is not registered")
        self._publish(
            StreamStartedEvent(
                source="provider-manager",
                provider_id=session.provider_id,
                session_id=str(session.session_id),
                payload=request.model_dump(mode="json"),
            )
        )
        logger.bind(provider_id=session.provider_id, session_id=str(session.session_id)).info(
            "Provider stream started"
        )
        try:
            for chunk in provider.stream(request):
                session.usage_statistics.stream_chunks += 1
                self.session_manager.record_usage(session_id, session.usage_statistics)
                yield chunk
            self._publish(
                StreamCompletedEvent(
                    source="provider-manager",
                    provider_id=session.provider_id,
                    session_id=str(session.session_id),
                    payload={},
                )
            )
        except Exception:
            self._publish(
                StreamCancelledEvent(
                    source="provider-manager",
                    provider_id=session.provider_id,
                    session_id=str(session.session_id),
                    payload={},
                )
            )
            raise

    def cancel(self, session_id: UUID, request_id: UUID) -> bool:
        session = self.get_session(session_id)
        provider = self.get_provider(session.provider_id)
        if provider is None:
            return False
        cancelled = provider.cancel(request_id)
        if cancelled:
            self._publish(
                StreamCancelledEvent(
                    source="provider-manager",
                    provider_id=session.provider_id,
                    session_id=str(session.session_id),
                    payload={"request_id": str(request_id)},
                )
            )
        return cancelled

    def _require_registration(self, provider_id: str):
        registration = self.registry.get(provider_id)
        if registration is None:
            raise KeyError(f"Provider '{provider_id}' is not registered")
        return registration

    def _publish(self, event: BaseEvent) -> None:
        self.event_bus.publish_sync(event)

    def _register_events(self) -> None:
        for event_name in (
            "PROVIDER_REGISTERED",
            "PROVIDER_UNREGISTERED",
            "PROVIDER_CONNECTED",
            "PROVIDER_DISCONNECTED",
            "PROVIDER_HEALTH_CHANGED",
            "SESSION_CREATED",
            "SESSION_CLOSED",
            "SESSION_UPDATED",
            "MESSAGE_SENT",
            "MESSAGE_RECEIVED",
            "STREAM_STARTED",
            "STREAM_COMPLETED",
            "STREAM_CANCELLED",
        ):
            self.event_bus.register_event(event_name)
