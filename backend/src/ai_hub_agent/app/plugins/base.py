from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Awaitable
from typing import Protocol

from ai_hub_agent.app.plugins.metadata import PluginMetadata


class PluginLifecycle(Protocol):
    def initialize(self) -> Awaitable[None] | None:
        """Prepare the plugin for execution."""

    def start(self) -> Awaitable[None] | None:
        """Start the plugin."""

    def stop(self) -> Awaitable[None] | None:
        """Stop the plugin."""

    def health_check(self) -> Awaitable[bool] | bool:
        """Return the plugin health status."""

    def shutdown(self) -> Awaitable[None] | None:
        """Release plugin resources."""


class PluginBase(ABC):
    def __init__(self, metadata: PluginMetadata) -> None:
        self.metadata = metadata

    @abstractmethod
    def initialize(self) -> Awaitable[None] | None:
        raise NotImplementedError

    @abstractmethod
    def start(self) -> Awaitable[None] | None:
        raise NotImplementedError

    @abstractmethod
    def stop(self) -> Awaitable[None] | None:
        raise NotImplementedError

    @abstractmethod
    def health_check(self) -> Awaitable[bool] | bool:
        raise NotImplementedError

    @abstractmethod
    def shutdown(self) -> Awaitable[None] | None:
        raise NotImplementedError
