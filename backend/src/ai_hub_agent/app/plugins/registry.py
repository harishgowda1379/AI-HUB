from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from threading import RLock

from ai_hub_agent.app.core.logging import logger
from ai_hub_agent.app.plugins.base import PluginBase
from ai_hub_agent.app.plugins.metadata import PluginMetadata

PluginFactory = Callable[[PluginMetadata], PluginBase]


@dataclass(slots=True)
class PluginDefinition:
    metadata: PluginMetadata
    factory: PluginFactory


class PluginRegistry:
    def __init__(self) -> None:
        self._lock = RLock()
        self._definitions: dict[str, PluginDefinition] = {}

    def register(self, metadata: PluginMetadata, factory: PluginFactory) -> None:
        with self._lock:
            if metadata.plugin_id in self._definitions:
                raise ValueError(f"Plugin '{metadata.plugin_id}' is already registered")
            self._definitions[metadata.plugin_id] = PluginDefinition(
                metadata=metadata,
                factory=factory,
            )

        logger.bind(plugin_id=metadata.plugin_id, entrypoint=metadata.entrypoint).info(
            "Plugin registered"
        )

    def unregister(self, plugin_id: str) -> bool:
        with self._lock:
            removed = self._definitions.pop(plugin_id, None) is not None
        if removed:
            logger.bind(plugin_id=plugin_id).info("Plugin unregistered")
        return removed

    def get(self, plugin_id: str) -> PluginDefinition:
        with self._lock:
            try:
                return self._definitions[plugin_id]
            except KeyError as exc:
                raise KeyError(f"Plugin '{plugin_id}' is not registered") from exc

    def list(self) -> list[PluginDefinition]:
        with self._lock:
            return list(self._definitions.values())

