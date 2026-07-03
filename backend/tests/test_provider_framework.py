from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from uuid import UUID

from fastapi.testclient import TestClient

from ai_hub_agent.app.api.providers import SessionCreateRequest
from ai_hub_agent.app.core.settings import Settings
from ai_hub_agent.app.events.bus import EventBus
from ai_hub_agent.app.events.models import BaseEvent
from ai_hub_agent.app.factory import create_app
from ai_hub_agent.app.providers.manager import ProviderManager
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
    ProviderSessionStatus,
    ProviderStreamChunk,
    ProviderUsage,
)
from ai_hub_agent.app.providers.registry import ProviderRegistry
from ai_hub_agent.app.providers.sessions import ProviderSessionManager


@dataclass(slots=True)
class FakeProvider(Provider):
    provider_id: str
    capabilities_list: list[ProviderCapability] = field(
        default_factory=lambda: [
            ProviderCapability(name="generate_text"),
            ProviderCapability(name="summarize"),
        ]
    )
    initialized: bool = False
    connected: bool = False
    authenticated: bool = False
    disconnected: bool = False
    shutdown_called: bool = False
    sent_requests: list[ProviderRequest] = field(default_factory=list)

    def initialize(self) -> None:
        self.initialized = True

    def connect(self, session: ProviderSession | None = None) -> None:
        self.connected = True

    def disconnect(self) -> None:
        self.disconnected = True
        self.connected = False

    def authenticate(self, session: ProviderSession | None = None) -> None:
        self.authenticated = True

    def send(self, request: ProviderRequest) -> ProviderResponse:
        self.sent_requests.append(request)
        return ProviderResponse(
            request_id=request.request_id,
            provider_id=self.provider_id,
            session_id=request.session_id,
            message=ProviderMessage(
                role=ProviderMessageRole.ASSISTANT,
                content="provider response",
            ),
            output={"message": "provider response"},
            usage=ProviderUsage(request_count=1, total_tokens=10, input_tokens=4, output_tokens=6),
        )

    def receive(self, session: ProviderSession | UUID) -> ProviderResponse | None:
        session_id = session.session_id if isinstance(session, ProviderSession) else session
        return ProviderResponse(
            provider_id=self.provider_id,
            session_id=session_id,
            message=ProviderMessage(role=ProviderMessageRole.ASSISTANT, content="received"),
        )

    def stream(self, request: ProviderRequest):
        yield ProviderStreamChunk(
            request_id=request.request_id,
            provider_id=self.provider_id,
            session_id=request.session_id,
            content="chunk-1",
        )
        yield ProviderStreamChunk(
            request_id=request.request_id,
            provider_id=self.provider_id,
            session_id=request.session_id,
            content="chunk-2",
            done=True,
        )

    def cancel(self, request_id: UUID) -> bool:
        return True

    def health_check(self) -> ProviderHealth:
        return ProviderHealth.HEALTHY

    def capabilities(self) -> list[ProviderCapability]:
        return list(self.capabilities_list)

    def shutdown(self) -> None:
        self.shutdown_called = True


def build_provider_manager() -> tuple[ProviderManager, EventBus, FakeProvider]:
    event_bus = EventBus()
    provider = FakeProvider(provider_id="fake-provider")
    manager = ProviderManager(event_bus=event_bus)
    metadata = ProviderMetadata(
        provider_id="fake-provider",
        name="Fake Provider",
        description="test provider",
        capabilities=provider.capabilities(),
        configuration={"mode": "test"},
        priority=1,
    )
    manager.register_provider(provider, metadata)
    return manager, event_bus, provider


def test_provider_registration_publishes_event() -> None:
    event_bus = EventBus()
    seen: list[str] = []
    event_bus.subscribe("PROVIDER_REGISTERED", lambda event: seen.append(event.event_type))

    manager = ProviderManager(event_bus=event_bus)
    provider = FakeProvider(provider_id="registered-provider")
    metadata = ProviderMetadata(
        provider_id="registered-provider",
        name="Registered Provider",
        capabilities=provider.capabilities(),
    )

    manager.register_provider(provider, metadata)

    assert seen == ["PROVIDER_REGISTERED"]


def test_message_models_are_strongly_typed() -> None:
    capability = ProviderCapability(name="generate_text")
    message = ProviderMessage(role=ProviderMessageRole.USER, content="hello")
    request = ProviderRequest(provider_id="provider-x", messages=[message], capabilities=[capability.name])
    response = ProviderResponse(provider_id="provider-x", request_id=request.request_id, message=message)
    chunk = ProviderStreamChunk(provider_id="provider-x", content="partial")
    error = ProviderError(code="ERR", message="boom", retryable=True)
    usage = ProviderUsage(request_count=1, input_tokens=2, output_tokens=3, total_tokens=5)

    assert message.role == ProviderMessageRole.USER
    assert request.provider_id == "provider-x"
    assert response.message is not None
    assert chunk.done is False
    assert error.retryable is True
    assert usage.total_tokens == 5
    assert capability.name == "generate_text"


def test_provider_registry_tracks_metadata_and_state() -> None:
    registry = ProviderRegistry()
    metadata = ProviderMetadata(
        provider_id="fake-provider",
        name="Fake Provider",
        capabilities=[ProviderCapability(name="reason")],
        configuration={"region": "local"},
    )
    provider = FakeProvider(provider_id="fake-provider")

    registry.register(metadata, provider=provider)
    registration = registry.get("fake-provider")

    assert registration is not None
    assert registration.metadata.provider_id == "fake-provider"
    assert registry.list()[0].metadata.name == "Fake Provider"

    registry.mark_loaded("fake-provider", provider)
    registry.mark_connected("fake-provider", ProviderHealth.HEALTHY)
    updated = registry.get("fake-provider")

    assert updated is not None
    assert updated.metadata.status.value == "CONNECTED"
    assert updated.metadata.health == ProviderHealth.HEALTHY


def test_session_manager_handles_session_lifecycle() -> None:
    manager = ProviderSessionManager()
    session = manager.create_session(
        provider_id="fake-provider",
        context={"mode": "test"},
        variables={"step": 1},
        metadata={"owner": "tester"},
    )

    assert session.status == ProviderSessionStatus.ACTIVE
    assert manager.get_variable(session.session_id, "step") == 1

    manager.update_context(session.session_id, {"mode": "updated"})
    manager.set_variable(session.session_id, "iteration", 2)
    manager.append_message(
        session.session_id,
        ProviderMessage(role=ProviderMessageRole.USER, content="hello"),
    )
    manager.suspend_session(session.session_id)
    manager.resume_session(session.session_id)
    closed = manager.close_session(session.session_id)

    assert closed.status == ProviderSessionStatus.CLOSED
    assert len(manager.list_sessions()) == 1
    assert manager.destroy_session(session.session_id) is True
    assert len(manager.list_sessions()) == 0


def test_provider_manager_lifecycle_and_event_publishing() -> None:
    manager, event_bus, provider = build_provider_manager()
    events: list[str] = []
    for event_name in (
        "PROVIDER_REGISTERED",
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
        event_bus.subscribe(event_name, lambda event, name=event_name: events.append(name))

    loaded = manager.load_provider("fake-provider")
    assert loaded.initialized is True
    assert manager.connect_provider("fake-provider") is provider
    assert manager.health_check("fake-provider") == ProviderHealth.HEALTHY
    assert manager.capability_lookup("generate_text")[0].provider_id == "fake-provider"

    session = manager.create_session("fake-provider", context={"topic": "demo"})
    response = manager.send(
        session.session_id,
        ProviderRequest(
            provider_id="fake-provider",
            session_id=session.session_id,
            messages=[ProviderMessage(role=ProviderMessageRole.USER, content="hello")],
        ),
    )
    received = manager.receive(session.session_id)
    stream_chunks = list(
        manager.stream(
            session.session_id,
            ProviderRequest(
                provider_id="fake-provider",
                session_id=session.session_id,
                messages=[ProviderMessage(role=ProviderMessageRole.USER, content="stream")],
            ),
        )
    )
    assert response.output["message"] == "provider response"
    assert received is not None and received.provider_id == "fake-provider"
    assert len(stream_chunks) == 2

    manager.update_session_context(session.session_id, {"topic": "updated"})
    manager.suspend_session(session.session_id)
    manager.resume_session(session.session_id)
    manager.close_session(session.session_id, error=ProviderError(code="END", message="closed"))
    assert manager.disconnect_provider("fake-provider") is True
    assert manager.unload_provider("fake-provider") is True
    assert manager.unregister_provider("fake-provider") is True

    assert "SESSION_CREATED" in events
    assert "MESSAGE_SENT" in events
    assert "STREAM_COMPLETED" in events
    assert provider.shutdown_called is True


def test_provider_endpoints_support_verification_flows() -> None:
    app = create_app(Settings())
    provider_manager = app.state.container.provider_manager
    provider = FakeProvider(provider_id="api-provider")
    metadata = ProviderMetadata(
        provider_id="api-provider",
        name="API Provider",
        capabilities=provider.capabilities(),
    )
    provider_manager.register_provider(provider, metadata)

    with TestClient(app) as client:
        provider_list = client.get("/providers")
        assert provider_list.status_code == 200
        assert provider_list.json()[0]["provider_id"] == "api-provider"

        capabilities = client.get("/providers/api-provider/capabilities")
        assert capabilities.status_code == 200
        assert capabilities.json()[0]["name"] == "generate_text"

        health = client.post("/providers/api-provider/connect")
        assert health.status_code == 200

        session_create = client.post(
            "/providers/api-provider/sessions",
            json=SessionCreateRequest(
                provider_id="api-provider",
                context={"source": "api"},
            ).model_dump(mode="json"),
        )
        assert session_create.status_code == 200
        session_id = session_create.json()["session_id"]

        session_fetch = client.get(f"/providers/sessions/{session_id}")
        assert session_fetch.status_code == 200

        suspend = client.post(f"/providers/sessions/{session_id}/suspend")
        resume = client.post(f"/providers/sessions/{session_id}/resume")
        close = client.post(f"/providers/sessions/{session_id}/close")

        assert suspend.status_code == 200
        assert resume.status_code == 200
        assert close.status_code == 200
