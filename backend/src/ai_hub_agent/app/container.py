from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from ai_hub_agent.app.database.session import (
    create_engine_from_settings,
    create_session_factory,
)
from ai_hub_agent.app.events.bus import EventBus
from ai_hub_agent.app.memory.manager import MemoryManager
from ai_hub_agent.app.desktop.adapters.windows import WindowsDesktopAdapter
from ai_hub_agent.app.desktop.engine import DesktopCommandEngine
from ai_hub_agent.app.perception.backends import (
    DefaultClipboardBackend,
    DefaultMouseBackend,
    DefaultProcessBackend,
    DefaultScreenshotBackend,
    DefaultSystemBackend,
    DefaultWindowBackend,
)
from ai_hub_agent.app.perception.engine import PerceptionEngine
from ai_hub_agent.app.perception.manager import SensorManager
from ai_hub_agent.app.perception.sensors.active_window import ActiveWindowSensor
from ai_hub_agent.app.perception.sensors.clipboard import ClipboardSensor
from ai_hub_agent.app.perception.sensors.mouse import MouseSensor
from ai_hub_agent.app.perception.sensors.process import ProcessSensor
from ai_hub_agent.app.perception.sensors.screenshot import ScreenshotService
from ai_hub_agent.app.perception.sensors.system import SystemSensor
from ai_hub_agent.app.plugins.manager import PluginManager
from ai_hub_agent.app.plugins.registry import PluginRegistry
from ai_hub_agent.app.providers.manager import ProviderManager
from ai_hub_agent.app.providers.registry import ProviderRegistry
from ai_hub_agent.app.providers.sessions import ProviderSessionManager
from ai_hub_agent.app.tasks.manager import TaskManager
from ai_hub_agent.app.tasks.queue import TaskQueue
from ai_hub_agent.app.tasks.repository import InMemoryTaskRepository
from ai_hub_agent.app.services.registry import ServiceRegistry
from ai_hub_agent.app.state.manager import StateManager
from ai_hub_agent.app.workflow.repository import (
    InMemoryWorkflowInstanceRepository,
    InMemoryWorkflowRepository,
)
from ai_hub_agent.app.workflow.runtime import WorkflowRuntime
from ai_hub_agent.app.core.settings import Settings


@dataclass(slots=True)
class ApplicationContainer:
    settings: Settings
    engine: Engine
    session_factory: sessionmaker[Session]
    event_bus: EventBus
    state_manager: StateManager
    service_registry: ServiceRegistry
    plugin_registry: PluginRegistry
    plugin_manager: PluginManager
    memory_manager: MemoryManager
    task_repository: InMemoryTaskRepository
    task_queue: TaskQueue
    task_manager: TaskManager
    desktop_adapter: WindowsDesktopAdapter
    desktop_engine: DesktopCommandEngine
    perception_manager: SensorManager
    perception_engine: PerceptionEngine
    perception_screenshot_service: ScreenshotService
    workflow_repository: InMemoryWorkflowRepository
    workflow_instance_repository: InMemoryWorkflowInstanceRepository
    workflow_runtime: WorkflowRuntime
    provider_registry: ProviderRegistry
    provider_session_manager: ProviderSessionManager
    provider_manager: ProviderManager


def build_container(settings: Settings) -> ApplicationContainer:
    engine = create_engine_from_settings(settings)
    session_factory = create_session_factory(engine)
    event_bus = EventBus()
    state_manager = StateManager()
    service_registry = ServiceRegistry()
    plugin_registry = PluginRegistry()
    plugin_manager = PluginManager(registry=plugin_registry)
    memory_manager = MemoryManager()
    task_repository = InMemoryTaskRepository()
    task_queue = TaskQueue()
    task_manager = TaskManager(
        repository=task_repository,
        queue=task_queue,
        event_bus=event_bus,
    )
    desktop_adapter = WindowsDesktopAdapter()
    desktop_engine = DesktopCommandEngine(adapter=desktop_adapter, event_bus=event_bus)
    perception_manager = SensorManager(event_bus=event_bus)

    active_window_sensor = ActiveWindowSensor(
        event_bus=event_bus,
        backend=DefaultWindowBackend(),
    )
    clipboard_sensor = ClipboardSensor(
        event_bus=event_bus,
        backend=DefaultClipboardBackend(),
    )
    mouse_sensor = MouseSensor(
        event_bus=event_bus,
        backend=DefaultMouseBackend(),
    )
    process_sensor = ProcessSensor(
        event_bus=event_bus,
        backend=DefaultProcessBackend(),
    )
    system_sensor = SystemSensor(
        event_bus=event_bus,
        backend=DefaultSystemBackend(),
    )
    screenshot_service = ScreenshotService(
        event_bus=event_bus,
        backend=DefaultScreenshotBackend(),
    )
    perception_engine = PerceptionEngine(
        sensor_manager=perception_manager,
        screenshot_service=screenshot_service,
    )
    workflow_repository = InMemoryWorkflowRepository()
    workflow_instance_repository = InMemoryWorkflowInstanceRepository()
    provider_registry = ProviderRegistry()
    provider_session_manager = ProviderSessionManager()
    provider_manager = ProviderManager(
        event_bus=event_bus,
        registry=provider_registry,
        session_manager=provider_session_manager,
    )
    workflow_runtime = WorkflowRuntime(
        event_bus=event_bus,
        task_manager=task_manager,
        desktop_engine=desktop_engine,
        perception_engine=perception_engine,
        provider_manager=provider_manager,
        state_manager=state_manager,
        service_registry=service_registry,
        workflow_repository=workflow_repository,
        instance_repository=workflow_instance_repository,
    )

    for sensor in (
        active_window_sensor,
        clipboard_sensor,
        mouse_sensor,
        process_sensor,
        system_sensor,
    ):
        perception_manager.register_sensor(sensor)

    service_registry.register_instance("settings", settings)
    service_registry.register_instance("event_bus", event_bus)
    service_registry.register_instance("state_manager", state_manager)
    service_registry.register_instance("service_registry", service_registry)
    service_registry.register_instance("plugin_registry", plugin_registry)
    service_registry.register_instance("plugin_manager", plugin_manager)
    service_registry.register_instance("memory_manager", memory_manager)
    service_registry.register_instance("task_repository", task_repository)
    service_registry.register_instance("task_queue", task_queue)
    service_registry.register_instance("task_manager", task_manager)
    service_registry.register_instance("desktop_adapter", desktop_adapter)
    service_registry.register_instance("desktop_engine", desktop_engine)
    service_registry.register_instance("perception_manager", perception_manager)
    service_registry.register_instance("perception_engine", perception_engine)
    service_registry.register_instance(
        "perception_screenshot_service", screenshot_service
    )
    service_registry.register_instance("workflow_repository", workflow_repository)
    service_registry.register_instance(
        "workflow_instance_repository", workflow_instance_repository
    )
    service_registry.register_instance("provider_registry", provider_registry)
    service_registry.register_instance(
        "provider_session_manager", provider_session_manager
    )
    service_registry.register_instance("provider_manager", provider_manager)
    service_registry.register_instance("workflow_runtime", workflow_runtime)
    service_registry.register_instance(
        "perception_active_window_sensor", active_window_sensor
    )
    service_registry.register_instance("perception_clipboard_sensor", clipboard_sensor)
    service_registry.register_instance("perception_mouse_sensor", mouse_sensor)
    service_registry.register_instance("perception_process_sensor", process_sensor)
    service_registry.register_instance("perception_system_sensor", system_sensor)
    service_registry.register_instance("desktop_mouse_controller", desktop_engine.mouse_controller)
    service_registry.register_instance("desktop_keyboard_controller", desktop_engine.keyboard_controller)
    service_registry.register_instance("desktop_clipboard_controller", desktop_engine.clipboard_controller)
    service_registry.register_instance("desktop_window_controller", desktop_engine.window_controller)
    service_registry.register_instance("desktop_screenshot_controller", desktop_engine.screenshot_controller)

    return ApplicationContainer(
        settings=settings,
        engine=engine,
        session_factory=session_factory,
        event_bus=event_bus,
        state_manager=state_manager,
        service_registry=service_registry,
        plugin_registry=plugin_registry,
        plugin_manager=plugin_manager,
        memory_manager=memory_manager,
        task_repository=task_repository,
        task_queue=task_queue,
        task_manager=task_manager,
        desktop_adapter=desktop_adapter,
        desktop_engine=desktop_engine,
        perception_manager=perception_manager,
        perception_engine=perception_engine,
        perception_screenshot_service=screenshot_service,
        workflow_repository=workflow_repository,
        workflow_instance_repository=workflow_instance_repository,
        workflow_runtime=workflow_runtime,
        provider_registry=provider_registry,
        provider_session_manager=provider_session_manager,
        provider_manager=provider_manager,
    )
