from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Protocol, runtime_checkable
from uuid import UUID, uuid4

from pydantic import Field, field_validator

from ai_hub_agent.app.models.base import AppModel


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class ProviderHealth(str, Enum):
    UNKNOWN = "UNKNOWN"
    HEALTHY = "HEALTHY"
    DEGRADED = "DEGRADED"
    UNHEALTHY = "UNHEALTHY"


class ProviderStatus(str, Enum):
    REGISTERED = "REGISTERED"
    LOADED = "LOADED"
    CONNECTED = "CONNECTED"
    DISCONNECTED = "DISCONNECTED"
    UNLOADED = "UNLOADED"
    UNREGISTERED = "UNREGISTERED"
    ERROR = "ERROR"


class ProviderSessionStatus(str, Enum):
    CREATED = "CREATED"
    ACTIVE = "ACTIVE"
    SUSPENDED = "SUSPENDED"
    CLOSED = "CLOSED"
    ERROR = "ERROR"


class ProviderMessageRole(str, Enum):
    SYSTEM = "SYSTEM"
    USER = "USER"
    ASSISTANT = "ASSISTANT"
    TOOL = "TOOL"
    EVENT = "EVENT"
    CUSTOM = "CUSTOM"


class ProviderCapability(AppModel):
    capability_id: UUID = Field(default_factory=uuid4)
    name: str
    description: str = ""
    enabled: bool = True
    tags: list[str] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)


class ProviderUsage(AppModel):
    request_count: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    total_tokens: int = 0
    stream_chunks: int = 0
    duration_ms: float = 0.0

    @field_validator("request_count", "input_tokens", "output_tokens", "total_tokens", "stream_chunks")
    @classmethod
    def validate_non_negative(cls, value: int) -> int:
        if value < 0:
            raise ValueError("usage counters cannot be negative")
        return value

    @field_validator("duration_ms")
    @classmethod
    def validate_duration(cls, value: float) -> float:
        if value < 0:
            raise ValueError("duration_ms cannot be negative")
        return value


class ProviderMessage(AppModel):
    message_id: UUID = Field(default_factory=uuid4)
    role: ProviderMessageRole
    content: str = ""
    name: str | None = None
    timestamp: datetime = Field(default_factory=utcnow)
    metadata: dict[str, Any] = Field(default_factory=dict)


class ProviderRequest(AppModel):
    request_id: UUID = Field(default_factory=uuid4)
    provider_id: str
    session_id: UUID | None = None
    messages: list[ProviderMessage] = Field(default_factory=list)
    context: dict[str, Any] = Field(default_factory=dict)
    variables: dict[str, Any] = Field(default_factory=dict)
    capabilities: list[str] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)


class ProviderResponse(AppModel):
    response_id: UUID = Field(default_factory=uuid4)
    request_id: UUID | None = None
    provider_id: str
    session_id: UUID | None = None
    message: ProviderMessage | None = None
    messages: list[ProviderMessage] = Field(default_factory=list)
    output: dict[str, Any] = Field(default_factory=dict)
    usage: ProviderUsage = Field(default_factory=ProviderUsage)
    metadata: dict[str, Any] = Field(default_factory=dict)


class ProviderStreamChunk(AppModel):
    chunk_id: UUID = Field(default_factory=uuid4)
    request_id: UUID | None = None
    provider_id: str
    session_id: UUID | None = None
    content: str = ""
    done: bool = False
    metadata: dict[str, Any] = Field(default_factory=dict)


class ProviderError(AppModel):
    code: str
    message: str
    details: dict[str, Any] = Field(default_factory=dict)
    retryable: bool = False
    metadata: dict[str, Any] = Field(default_factory=dict)


class ProviderMetadata(AppModel):
    provider_id: str
    name: str
    version: str = "1.0.0"
    description: str = ""
    capabilities: list[ProviderCapability] = Field(default_factory=list)
    health: ProviderHealth = ProviderHealth.UNKNOWN
    status: ProviderStatus = ProviderStatus.REGISTERED
    configuration: dict[str, Any] = Field(default_factory=dict)
    priority: int = 0
    created_at: datetime = Field(default_factory=utcnow)
    updated_at: datetime = Field(default_factory=utcnow)

    @field_validator("priority")
    @classmethod
    def validate_priority(cls, value: int) -> int:
        if value < 0:
            raise ValueError("priority cannot be negative")
        return value


class ProviderSession(AppModel):
    session_id: UUID = Field(default_factory=uuid4)
    provider_id: str
    status: ProviderSessionStatus = ProviderSessionStatus.CREATED
    context: dict[str, Any] = Field(default_factory=dict)
    conversation_history: list[ProviderMessage] = Field(default_factory=list)
    variables: dict[str, Any] = Field(default_factory=dict)
    metadata: dict[str, Any] = Field(default_factory=dict)
    usage_statistics: ProviderUsage = Field(default_factory=ProviderUsage)
    created_at: datetime = Field(default_factory=utcnow)
    updated_at: datetime = Field(default_factory=utcnow)
    last_error: ProviderError | None = None


@runtime_checkable
class Provider(Protocol):
    provider_id: str

    def initialize(self) -> None: ...

    def connect(self, session: ProviderSession | None = None) -> None: ...

    def disconnect(self) -> None: ...

    def authenticate(self, session: ProviderSession | None = None) -> None: ...

    def send(self, request: ProviderRequest) -> ProviderResponse: ...

    def receive(self, session: ProviderSession | UUID) -> ProviderResponse | None: ...

    def stream(self, request: ProviderRequest): ...

    def cancel(self, request_id: UUID) -> bool: ...

    def health_check(self) -> ProviderHealth: ...

    def capabilities(self) -> list[ProviderCapability]: ...

    def shutdown(self) -> None: ...
