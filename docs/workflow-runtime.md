# Workflow Runtime

The Workflow Runtime orchestrates reusable workflow steps using the existing
task, desktop, perception, provider, event, and state services.

It does not call platform APIs directly. All external effects go through the
Desktop Command Engine, Task Engine, Perception Engine, Provider Manager, or
Service Registry.

## Runtime Architecture

```mermaid
flowchart TD
    API["Workflow API"] --> RT["Workflow Runtime"]
    RT --> EB["Event Bus"]
    RT --> TM["Task Manager"]
    RT --> DE["Desktop Command Engine"]
    RT --> PE["Perception Engine"]
    RT --> PM["Provider Manager"]
    RT --> SM["State Manager"]
    RT --> SR["Service Registry"]
    RT --> WR["Workflow Repository"]
    RT --> WI["Workflow Instance Repository"]
```

## Execution Flow

```mermaid
sequenceDiagram
    participant C as Caller
    participant R as Workflow Runtime
    participant T as Task Manager
    participant D as Desktop Engine
    participant P as Perception Engine
    participant M as Provider Manager
    participant E as Event Bus

    C->>R: start workflow
    R->>E: WORKFLOW_STARTED
    loop each step
        R->>R: validate step
        alt execute command
            R->>D: execute command
        else create task
            R->>T: create task
        else wait or condition
            R->>P: read current state
            R->>E: subscribe to events
        else provider capability lookup
            R->>M: request matching providers
        end
        R->>E: step progress events
    end
    R->>E: WORKFLOW_COMPLETED
```

## Lifecycle

```mermaid
stateDiagram-v2
    [*] --> CREATED
    CREATED --> READY
    READY --> RUNNING
    RUNNING --> PAUSED
    PAUSED --> RUNNING
    RUNNING --> WAITING
    WAITING --> RUNNING
    RUNNING --> COMPLETED
    RUNNING --> FAILED
    RUNNING --> CANCELLED
    RUNNING --> TIMEOUT
    PAUSED --> CANCELLED
    WAITING --> CANCELLED
```

## Step Model

- `EXECUTE_COMMAND`
- `WAIT`
- `CONDITION`
- `SET_VARIABLE`
- `GET_VARIABLE`
- `DELAY`
- `PUBLISH_EVENT`
- `CALL_SERVICE`
- `CREATE_TASK`
- `COMPLETE_TASK`
- `FAIL_WORKFLOW`

Each step can define:

- `step_id`
- `name`
- `description`
- `step_type`
- `parameters`
- `condition`
- `timeout`
- `retry_limit`
- `tags`
- `metadata`

## Variable Model

Variables are stored in the workflow context and support these scopes:

- `WORKFLOW`
- `STEP`
- `GLOBAL`

Supported operations:

- `Set`
- `Get`
- `Update`
- `Delete`

## Condition Model

Supported condition types:

- `EVENT`
- `WINDOW`
- `CLIPBOARD`
- `TASK`
- `SYSTEM_STATE`
- `CUSTOM`

The runtime subscribes to the event bus when possible, especially for event,
window, clipboard, task, and system-state conditions.

## Example Workflow

```json
{
  "name": "Sample Workflow",
  "steps": [
    {
      "name": "Set variable",
      "step_type": "SET_VARIABLE",
      "parameters": { "name": "greeting", "value": "hello" }
    },
    {
      "name": "Execute command",
      "step_type": "EXECUTE_COMMAND",
      "parameters": {
        "command": {
          "command_name": "MoveMouseCommand",
          "parameters": { "x": 10, "y": 20, "duration": 0.0, "relative": false }
        }
      }
    }
  ]
}
```

## Example Execution

```json
{
  "workflow_name": "Sample Workflow",
  "status": "COMPLETED",
  "progress": 100,
  "statistics": {
    "steps_total": 2,
    "steps_completed": 2,
    "retries": 0,
    "commands_executed": 1,
    "tasks_created": 0
  }
}
```

## REST Endpoints

- `GET /workflow/status`
- `POST /workflow/start`
- `POST /workflow/pause`
- `POST /workflow/resume`
- `POST /workflow/cancel`

## Summary

The Workflow Runtime is a coordination layer only.

It orchestrates reusable steps, maintains workflow context and history,
publishes lifecycle events, and delegates all side effects to the existing
services.
