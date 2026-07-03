from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from threading import RLock
from typing import Protocol

from ai_hub_agent.app.core.logging import logger
from ai_hub_agent.app.providers.models import (
    Provider,
    ProviderHealth,
    ProviderMetadata,
    ProviderStatus,
    utcnow,
)


class ProviderFactory(Protocol):
    def __call__(self) -> Provider: ...


@dataclass(slots=True)
class ProviderRegistration:
    metadata: ProviderMetadata
    factory: ProviderFactory | None = None
    provider: Provider | None = None
    loaded: bool = False
    connected: bool = False


class ProviderRegistry:
    def __init__(self) -> None:
        self._lock = RLock()
        self._registrations: dict[str, ProviderRegistration] = {}

    def register(
        self,
        metadata: ProviderMetadata,
        *,
        factory: ProviderFactory | None = None,
        provider: Provider | None = None,
    ) -> ProviderMetadata:
        with self._lock:
            if metadata.provider_id in self._registrations:
                raise ValueError(f"Provider '{metadata.provider_id}' is already registered")
            self._registrations[metadata.provider_id] = ProviderRegistration(
                metadata=metadata.model_copy(deep=True),
                factory=factory,
                provider=provider,
                loaded=provider is not None,
            )
        logger.bind(provider_id=metadata.provider_id).info("Provider registered")
        return metadata.model_copy(deep=True)

    def unregister(self, provider_id: str) -> bool:
        with self._lock:
            removed = self._registrations.pop(provider_id, None) is not None
        if removed:
            logger.bind(provider_id=provider_id).info("Provider unregistered")
        return removed

    def get(self, provider_id: str) -> ProviderRegistration | None:
        with self._lock:
            registration = self._registrations.get(provider_id)
            return None if registration is None else self._copy_registration(registration)

    def list(self) -> list[ProviderRegistration]:
        with self._lock:
            return [self._copy_registration(registration) for registration in self._registrations.values()]

    def mark_loaded(self, provider_id: str, provider: Provider) -> ProviderRegistration:
        with self._lock:
            registration = self._registration(provider_id)
            registration.provider = provider
            registration.loaded = True
            registration.metadata.status = ProviderStatus.LOADED
            registration.metadata.updated_at = utcnow()
            return self._copy_registration(registration)

    def mark_unloaded(self, provider_id: str) -> ProviderRegistration:
        with self._lock:
            registration = self._registration(provider_id)
            registration.loaded = False
            registration.connected = False
            registration.metadata.status = ProviderStatus.UNLOADED
            registration.metadata.updated_at = utcnow()
            return self._copy_registration(registration)

    def mark_connected(self, provider_id: str, health: ProviderHealth | None = None) -> ProviderRegistration:
        with self._lock:
            registration = self._registration(provider_id)
            registration.connected = True
            registration.metadata.status = ProviderStatus.CONNECTED
            if health is not None:
                registration.metadata.health = health
            registration.metadata.updated_at = utcnow()
            return self._copy_registration(registration)

    def mark_disconnected(self, provider_id: str, health: ProviderHealth | None = None) -> ProviderRegistration:
        with self._lock:
            registration = self._registration(provider_id)
            registration.connected = False
            registration.metadata.status = ProviderStatus.DISCONNECTED
            if health is not None:
                registration.metadata.health = health
            registration.metadata.updated_at = utcnow()
            return self._copy_registration(registration)

    def update_health(self, provider_id: str, health: ProviderHealth) -> ProviderRegistration:
        with self._lock:
            registration = self._registration(provider_id)
            registration.metadata.health = health
            registration.metadata.updated_at = utcnow()
            return self._copy_registration(registration)

    def update_metadata(self, provider_id: str, metadata: ProviderMetadata) -> ProviderMetadata:
        with self._lock:
            registration = self._registration(provider_id)
            registration.metadata = metadata.model_copy(deep=True)
            registration.metadata.updated_at = utcnow()
            return registration.metadata.model_copy(deep=True)

    def _registration(self, provider_id: str) -> ProviderRegistration:
        try:
            return self._registrations[provider_id]
        except KeyError as exc:
            raise KeyError(f"Provider '{provider_id}' is not registered") from exc

    def _copy_registration(self, registration: ProviderRegistration) -> ProviderRegistration:
        return ProviderRegistration(
            metadata=registration.metadata.model_copy(deep=True),
            factory=registration.factory,
            provider=registration.provider,
            loaded=registration.loaded,
            connected=registration.connected,
        )
