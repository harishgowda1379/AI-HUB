from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from threading import RLock
from types import ModuleType
from typing import Any

from ai_hub_agent.app.core.logging import logger
from ai_hub_agent.app.services.models import ServiceDefinition

ServiceFactory = Callable[..., Any]


def service(
    service_name: str,
    *,
    description: str | None = None,
    dependencies: list[str] | None = None,
    singleton: bool = True,
) -> Callable[[ServiceFactory], ServiceFactory]:
    def decorator(factory: ServiceFactory) -> ServiceFactory:
        setattr(
            factory,
            "__service_definition__",
            ServiceDefinition(
                service_name=service_name,
                description=description,
                dependencies=dependencies or [],
                singleton=singleton,
            ),
        )
        return factory

    return decorator


@dataclass(slots=True)
class ServiceRegistration:
    definition: ServiceDefinition
    factory: ServiceFactory
    instance: Any | None = None
    loading: bool = False


class ServiceRegistry:
    def __init__(self) -> None:
        self._lock = RLock()
        self._registrations: dict[str, ServiceRegistration] = {}

    def register_factory(self, definition: ServiceDefinition, factory: ServiceFactory) -> None:
        with self._lock:
            if definition.service_name in self._registrations:
                raise ValueError(
                    f"Service '{definition.service_name}' is already registered"
                )
            self._registrations[definition.service_name] = ServiceRegistration(
                definition=definition,
                factory=factory,
            )

        logger.bind(service_name=definition.service_name).info("Service registered")

    def register_instance(self, service_name: str, instance: Any) -> None:
        definition = ServiceDefinition(service_name=service_name, singleton=True)
        with self._lock:
            self._registrations[service_name] = ServiceRegistration(
                definition=definition,
                factory=lambda: instance,
                instance=instance,
            )
        logger.bind(service_name=service_name).info("Service instance registered")

    def discover(self, module: ModuleType) -> None:
        for value in module.__dict__.values():
            definition = getattr(value, "__service_definition__", None)
            if isinstance(definition, ServiceDefinition):
                self.register_factory(definition, value)

    def resolve(self, service_name: str) -> Any:
        registration = self._registration(service_name)
        with self._lock:
            if registration.definition.singleton and registration.instance is not None:
                return registration.instance
            if registration.loading:
                raise RuntimeError(f"Circular service dependency detected for '{service_name}'")
            registration.loading = True

        try:
            dependencies = [self.resolve(name) for name in registration.definition.dependencies]
            instance = registration.factory(*dependencies)
        finally:
            with self._lock:
                registration.loading = False

        if registration.definition.singleton:
            with self._lock:
                registration.instance = instance

        logger.bind(service_name=service_name).info("Service resolved")
        return instance

    def unregister(self, service_name: str) -> bool:
        with self._lock:
            removed = self._registrations.pop(service_name, None) is not None
        if removed:
            logger.bind(service_name=service_name).info("Service unregistered")
        return removed

    def list(self) -> list[ServiceDefinition]:
        with self._lock:
            return [registration.definition for registration in self._registrations.values()]

    def _registration(self, service_name: str) -> ServiceRegistration:
        with self._lock:
            try:
                return self._registrations[service_name]
            except KeyError as exc:
                raise KeyError(f"Service '{service_name}' is not registered") from exc

