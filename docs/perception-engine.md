# Perception Engine

The Perception Engine is the observation layer of AI Hub Agent.

It reads desktop and system state, normalizes the results into typed snapshots,
and publishes events for other modules to consume. It does not automate,
decide, or execute actions.

## Sensor Architecture

```mermaid
flowchart TD
    PM["Perception Engine"] --> SM["Sensor Manager"]
    SM --> AW["Active Window Sensor"]
    SM --> CB["Clipboard Sensor"]
    SM --> MS["Mouse Sensor"]
    SM --> PS["Process Sensor"]
    SM --> SS["System Sensor"]
    PM --> SC["Screenshot Service"]
    AW --> EB["Event Bus"]
    CB --> EB
    MS --> EB
    PS --> EB
    SS --> EB
    SC --> EB
```

## Event Flow

```mermaid
sequenceDiagram
    participant U as Caller
    participant P as Perception Engine
    participant S as Sensor
    participant E as Event Bus

    U->>P: request current state
    P->>S: read sensor
    S-->>P: typed snapshot
    S->>E: publish change event
    P-->>U: snapshot response
```

## REST Endpoints

- `GET /system`
- `GET /window`
- `GET /clipboard`
- `GET /mouse`
- `GET /processes`
- `GET /screenshot`

`GET /screenshot` accepts optional `left`, `top`, `width`, and `height`
parameters for region capture. When omitted, the full screen is captured.

## Example Responses

```json
{
  "cpu_usage": 12.5,
  "memory_usage": 63.2,
  "disk_usage": 41.8,
  "battery": {
    "present": true,
    "percent": 84.0,
    "plugged_in": true,
    "seconds_left": null
  },
  "network_connected": true,
  "captured_at": "2026-07-03T10:15:00Z"
}
```

```json
{
  "title": "AI Hub Agent",
  "process_name": "Code.exe",
  "process_id": 1234,
  "handle": 1001,
  "position": { "x": 120, "y": 80 },
  "size": { "width": 1440, "height": 900 },
  "minimized": false,
  "maximized": false,
  "captured_at": "2026-07-03T10:15:00Z"
}
```

## Testing Instructions

Run the backend test suite:

```bash
pytest
```

The perception tests use fakes and dependency injection, so they do not depend
on OCR, AI providers, or workflow execution.
