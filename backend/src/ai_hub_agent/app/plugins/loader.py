from __future__ import annotations

import importlib
from collections.abc import Callable

from ai_hub_agent.app.plugins.base import PluginBase
from ai_hub_agent.app.plugins.metadata import PluginMetadata


class PluginLoader:
    def load(self, metadata: PluginMetadata, factory: Callable[[PluginMetadata], PluginBase]) -> PluginBase:
        if isinstance(factory, type) and issubclass(factory, PluginBase):
            return factory(metadata)
        return factory(metadata)

    def load_from_entrypoint(self, metadata: PluginMetadata) -> PluginBase:
        module_name, _, attribute_name = metadata.entrypoint.partition(":")
        module = importlib.import_module(module_name)
        target = getattr(module, attribute_name) if attribute_name else module

        if isinstance(target, type) and issubclass(target, PluginBase):
            return target(metadata)

        if callable(target):
            return target(metadata)

        raise TypeError(f"Entrypoint '{metadata.entrypoint}' is not loadable as a plugin")

