from __future__ import annotations

from ai_hub_agent.app.plugins.base import PluginBase
from ai_hub_agent.app.plugins.manager import PluginManager, PluginStatus
from ai_hub_agent.app.plugins.metadata import PluginMetadata


class DemoPlugin(PluginBase):
    def initialize(self):
        return None

    def start(self):
        return None

    def stop(self):
        return None

    def health_check(self):
        return True

    def shutdown(self):
        return None


def test_plugin_registry_and_manager_lifecycle() -> None:
    manager = PluginManager()
    metadata = PluginMetadata(
        plugin_id="demo",
        name="Demo Plugin",
        version="1.0.0",
        description="Test plugin",
        entrypoint="tests.demo:DemoPlugin",
    )

    manager.register(metadata, DemoPlugin)
    plugin = manager.load("demo")

    assert isinstance(plugin, DemoPlugin)

    manager.initialize("demo")
    manager.start("demo")

    assert manager.health_check("demo") is True
    assert manager.list_statuses()["demo"] == PluginStatus.STARTED

    manager.stop("demo")
    manager.shutdown("demo")
    assert manager.list_statuses()["demo"] == PluginStatus.SHUTDOWN

