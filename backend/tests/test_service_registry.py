from __future__ import annotations

from types import ModuleType

from ai_hub_agent.app.services.models import ServiceDefinition
from ai_hub_agent.app.services.registry import ServiceRegistry, service


def test_service_registry_resolves_dependencies() -> None:
    registry = ServiceRegistry()

    registry.register_factory(
        ServiceDefinition(service_name="config", singleton=True),
        lambda: "config-value",
    )
    registry.register_factory(
        ServiceDefinition(
            service_name="worker",
            dependencies=["config"],
            singleton=True,
        ),
        lambda config: f"worker:{config}",
    )

    assert registry.resolve("worker") == "worker:config-value"


def test_service_registry_discovers_decorated_factories() -> None:
    registry = ServiceRegistry()
    module = ModuleType("service_module")

    @service("alpha")
    def alpha() -> str:
        return "alpha-service"

    module.alpha = alpha
    registry.discover(module)

    assert registry.resolve("alpha") == "alpha-service"

