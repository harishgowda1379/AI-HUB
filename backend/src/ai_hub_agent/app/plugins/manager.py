from __future__ import annotations

import asyncio
import inspect
from dataclasses import dataclass
from enum import Enum
from threading import RLock

from ai_hub_agent.app.core.logging import logger
from ai_hub_agent.app.plugins.base import PluginBase
from ai_hub_agent.app.plugins.loader import PluginLoader
from ai_hub_agent.app.plugins.metadata import PluginMetadata
from ai_hub_agent.app.plugins.registry import PluginDefinition, PluginRegistry


class PluginStatus(str, Enum):
    REGISTERED = "registered"
    LOADED = "loaded"
    INITIALIZED = "initialized"
    STARTED = "started"
    STOPPED = "stopped"
    SHUTDOWN = "shutdown"
    FAILED = "failed"


@dataclass(slots=True)
class PluginRuntime:
    definition: PluginDefinition
    instance: PluginBase | None = None
    status: PluginStatus = PluginStatus.REGISTERED


class PluginManager:
    def __init__(
        self,
        registry: PluginRegistry | None = None,
        loader: PluginLoader | None = None,
    ) -> None:
        self.registry = registry or PluginRegistry()
        self.loader = loader or PluginLoader()
        self._lock = RLock()
        self._runtimes: dict[str, PluginRuntime] = {}

    def register(self, metadata: PluginMetadata, factory) -> None:
        self.registry.register(metadata, factory)
        with self._lock:
            self._runtimes[metadata.plugin_id] = PluginRuntime(
                definition=self.registry.get(metadata.plugin_id)
            )

    def load(self, plugin_id: str) -> PluginBase:
        definition = self.registry.get(plugin_id)
        instance = self.loader.load(definition.metadata, definition.factory)
        with self._lock:
            self._runtimes[plugin_id] = PluginRuntime(
                definition=definition,
                instance=instance,
                status=PluginStatus.LOADED,
            )
        logger.bind(plugin_id=plugin_id, entrypoint=definition.metadata.entrypoint).info(
            "Plugin loaded"
        )
        return instance

    def load_from_entrypoint(self, metadata: PluginMetadata) -> PluginBase:
        instance = self.loader.load_from_entrypoint(metadata)
        with self._lock:
            self._runtimes[metadata.plugin_id] = PluginRuntime(
                definition=PluginDefinition(metadata=metadata, factory=lambda _: instance),
                instance=instance,
                status=PluginStatus.LOADED,
            )
        logger.bind(plugin_id=metadata.plugin_id, entrypoint=metadata.entrypoint).info(
            "Plugin loaded from entrypoint"
        )
        return instance

    def initialize(self, plugin_id: str) -> None:
        self._call_lifecycle(plugin_id, "initialize", PluginStatus.INITIALIZED)

    def start(self, plugin_id: str) -> None:
        self._call_lifecycle(plugin_id, "start", PluginStatus.STARTED)

    def stop(self, plugin_id: str) -> None:
        self._call_lifecycle(plugin_id, "stop", PluginStatus.STOPPED)

    def shutdown(self, plugin_id: str) -> None:
        self._call_lifecycle(plugin_id, "shutdown", PluginStatus.SHUTDOWN)

    def health_check(self, plugin_id: str) -> bool:
        runtime = self._runtime(plugin_id)
        if runtime.instance is None:
            return False
        return bool(self._resolve_result(runtime.instance.health_check()))

    def unregister(self, plugin_id: str) -> bool:
        removed = self.registry.unregister(plugin_id)
        with self._lock:
            self._runtimes.pop(plugin_id, None)
        return removed

    def list_statuses(self) -> dict[str, PluginStatus]:
        with self._lock:
            return {plugin_id: runtime.status for plugin_id, runtime in self._runtimes.items()}

    def _runtime(self, plugin_id: str) -> PluginRuntime:
        with self._lock:
            try:
                return self._runtimes[plugin_id]
            except KeyError as exc:
                raise KeyError(f"Plugin '{plugin_id}' is not loaded") from exc

    def _call_lifecycle(
        self,
        plugin_id: str,
        method_name: str,
        status: PluginStatus,
    ) -> None:
        runtime = self._runtime(plugin_id)
        if runtime.instance is None:
            raise KeyError(f"Plugin '{plugin_id}' has no active instance")

        method = getattr(runtime.instance, method_name)
        self._resolve_result(method())

        with self._lock:
            runtime.status = status

        logger.bind(plugin_id=plugin_id, status=status).info("Plugin lifecycle updated")

    def _resolve_result(self, result):
        if inspect.isawaitable(result):
            try:
                asyncio.get_running_loop()
            except RuntimeError:
                return asyncio.run(result)
            raise RuntimeError(
                "Async plugin lifecycle methods cannot be awaited from sync context"
            )
        return result
