# Intelligence Provider Framework

The Intelligence Provider Framework (IPF) defines a provider-agnostic contract
for connecting AI Hub Agent to external intelligence systems.

It does not implement any real provider. Instead, it standardizes lifecycle,
session, messaging, capability lookup, health reporting, and event publishing
so future providers can be added without changing the core architecture.

## Framework Overview

```mermaid
flowchart TD
    WR["Workflow Runtime"] --> PM["Provider Manager"]
    PM --> PR["Provider Registry"]
    PM --> PS["Provider Session Manager"]
    PM --> P["Provider"]
    P --> S["Provider Session"]
    S --> EIS["External Intelligence System"]
```

## Provider Lifecycle

```mermaid
stateDiagram-v2
    [*] --> REGISTERED
    REGISTERED --> LOADED
    LOADED --> CONNECTED
    CONNECTED --> DISCONNECTED
    DISCONNECTED --> CONNECTED
    LOADED --> UNLOADED
    CONNECTED --> UNLOADED
    UNLOADED --> UNREGISTERED
    REGISTERED --> UNREGISTERED
    LOADED --> ERROR
    CONNECTED --> ERROR
```

Provider state is metadata-only. Providers remain stateless with respect to
conversation and execution history.

## Session Lifecycle

```mermaid
stateDiagram-v2
    [*] --> CREATED
    CREATED --> ACTIVE
    ACTIVE --> SUSPENDED
    SUSPENDED --> ACTIVE
    ACTIVE --> CLOSED
    SUSPENDED --> CLOSED
    ACTIVE --> ERROR
    SUSPENDED --> ERROR
```

Sessions hold mutable state such as context, history, variables, metadata, and
usage statistics.

## Capability Model

Capabilities are generic and provider-neutral. The Workflow Runtime should ask
for a capability, not a specific provider.

Example capabilities:

- `generate_text`
- `review_code`
- `write_code`
- `summarize`
- `translate`
- `reason`
- `search`
- `vision`
- `speech`
- `image_generation`
- `function_calling`
- `streaming`

## Capability Lookup Flow

```mermaid
sequenceDiagram
    participant W as Workflow Runtime
    participant M as Provider Manager
    participant R as Provider Registry
    participant P as Provider

    W->>M: request capability "summarize"
    M->>R: list providers
    loop each provider
        M->>P: read metadata capabilities
    end
    M-->>W: matching provider metadata
```

## Event Flow

The framework publishes lifecycle and message events through the shared event
bus.

- `PROVIDER_REGISTERED`
- `PROVIDER_UNREGISTERED`
- `PROVIDER_CONNECTED`
- `PROVIDER_DISCONNECTED`
- `PROVIDER_HEALTH_CHANGED`
- `SESSION_CREATED`
- `SESSION_CLOSED`
- `SESSION_UPDATED`
- `MESSAGE_SENT`
- `MESSAGE_RECEIVED`
- `STREAM_STARTED`
- `STREAM_COMPLETED`
- `STREAM_CANCELLED`

## Message Models

The framework uses strongly typed Pydantic models for provider traffic:

- `ProviderMetadata`
- `ProviderCapability`
- `ProviderSession`
- `ProviderRequest`
- `ProviderResponse`
- `ProviderMessage`
- `ProviderStreamChunk`
- `ProviderError`
- `ProviderUsage`

## Extension Guide

To add a new provider later:

1. Implement the `Provider` protocol.
2. Define the provider metadata and capability list.
3. Register the provider through `ProviderManager`.
4. Create sessions through `ProviderManager.create_session()`.
5. Send messages through `ProviderManager.send()` or `ProviderManager.stream()`.
6. Subscribe to provider events from the shared event bus.

## Example Provider Skeleton

```python
from __future__ import annotations

from uuid import UUID

from ai_hub_agent.app.providers.models import (
    Provider,
    ProviderCapability,
    ProviderHealth,
    ProviderMessage,
    ProviderRequest,
    ProviderResponse,
    ProviderSession,
    ProviderStreamChunk,
)


class ExampleProvider(Provider):
    provider_id = "example-provider"

    def initialize(self) -> None:
        pass

    def connect(self, session: ProviderSession | None = None) -> None:
        pass

    def disconnect(self) -> None:
        pass

    def authenticate(self, session: ProviderSession | None = None) -> None:
        pass

    def send(self, request: ProviderRequest) -> ProviderResponse:
        return ProviderResponse(
            provider_id=self.provider_id,
            request_id=request.request_id,
            session_id=request.session_id,
        )

    def receive(self, session: ProviderSession | UUID) -> ProviderResponse | None:
        return None

    def stream(self, request: ProviderRequest):
        yield ProviderStreamChunk(
            provider_id=self.provider_id,
            request_id=request.request_id,
            session_id=request.session_id,
            content="",
            done=True,
        )

    def cancel(self, request_id: UUID) -> bool:
        return False

    def health_check(self) -> ProviderHealth:
        return ProviderHealth.UNKNOWN

    def capabilities(self) -> list[ProviderCapability]:
        return [ProviderCapability(name="generate_text")]

    def shutdown(self) -> None:
        pass
```

## Summary

The IPF gives AI Hub Agent a stable, provider-agnostic way to talk to future
intelligence systems. It cleanly separates provider metadata, provider
instances, and provider sessions so the Workflow Runtime can request
capabilities without coupling to any specific vendor.
