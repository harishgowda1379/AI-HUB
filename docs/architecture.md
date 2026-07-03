# Architecture Overview

This document explains the Module 1.1 core architecture upgrade for AI Hub Agent.

## Event Flow

```mermaid
flowchart LR
    A["Producer"] --> B["Event Bus"]
    B --> C["Subscriber A"]
    B --> D["Subscriber B"]
    B --> E["Subscriber N"]
```

Events are published into the internal bus and delivered to each subscriber independently. Failures in one subscriber do not stop delivery to the others.

## Plugin Lifecycle

```mermaid
stateDiagram-v2
    [*] --> Registered
    Registered --> Loaded
    Loaded --> Initialized
    Initialized --> Started
    Started --> Stopped
    Stopped --> Shutdown
    Loaded --> Shutdown
    Initialized --> Shutdown
    Started --> Shutdown
```

Plugins are isolated instances managed by the plugin manager. The registry stores definitions, the loader resolves implementations, and the manager drives lifecycle transitions.

## Service Dependency Graph

```mermaid
flowchart TD
    SR["Service Registry"] --> EB["Event Bus"]
    SR --> SM["State Manager"]
    SR --> PM["Plugin Manager"]
    SR --> MM["Memory Manager"]
    PM --> PR["Plugin Registry"]
    PM --> PL["Plugin Loader"]
    SM --> SS["State Store"]
    MM --> MS["Memory Store"]
```

Services are registered in a central registry and resolved through declared dependencies instead of hardcoded imports.

## Application Layers

```mermaid
flowchart TB
    UI["Frontend Shell"] --> API["FastAPI API"]
    API --> APP["Application Container"]
    APP --> EVT["Event Bus"]
    APP --> STATE["State Manager"]
    APP --> PLUG["Plugin Manager"]
    APP --> MEM["Memory Manager"]
    APP --> DB["SQLite / SQLAlchemy"]
```

## Dependency Relationships

- `app.factory` creates the FastAPI app and application container.
- `app.container` assembles infrastructure services.
- `app.events` owns event contracts and publish/subscribe behavior.
- `app.state` owns application state snapshots and persistence hooks.
- `app.plugins` owns plugin metadata, discovery, and lifecycle management.
- `app.memory` owns future collaboration memory interfaces.
- `app.services` owns dependency registration and service discovery.
- `app.api` and `app.websocket` expose transport boundaries only.

## Future Module Integration

Future modules can plug into this foundation by:

1. Registering a service in the service registry.
2. Publishing and subscribing to event bus events.
3. Updating shared application state through the state manager.
4. Registering plugin implementations through the plugin SDK.
5. Using the memory interface for context persistence.

This keeps the core independent from desktop automation, workflow execution, and AI provider specifics.

