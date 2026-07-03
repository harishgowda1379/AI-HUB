# Task Engine

The Task Engine is an internal, provider-agnostic task management layer used by
future AI, workflow, and automation modules.

It defines tasks, manages their lifecycle, tracks dependencies, and publishes
task lifecycle events through the existing event bus.

## Task Lifecycle

```mermaid
stateDiagram-v2
    [*] --> CREATED
    CREATED --> QUEUED
    CREATED --> WAITING
    WAITING --> READY
    QUEUED --> READY
    READY --> RUNNING
    RUNNING --> PAUSED
    PAUSED --> RUNNING
    RUNNING --> COMPLETED
    RUNNING --> FAILED
    RUNNING --> TIMEOUT
    RUNNING --> CANCELLED
    FAILED --> QUEUED
    TIMEOUT --> QUEUED
    QUEUED --> BLOCKED
    BLOCKED --> WAITING
```

## Queue Architecture

```mermaid
flowchart LR
    TM["Task Manager"] --> TQ["Task Queue"]
    TM --> TR["Task Repository"]
    TM --> EB["Event Bus"]
    TQ --> LI["Ordered Queue Items"]
```

The queue is priority-aware and thread-safe. It does not execute tasks. It only
tracks ordering, removal, and reordering.

## Dependency Model

```mermaid
flowchart TD
    A["Task A"] --> C["Task C"]
    B["Task B"] --> C["Task C"]
    P["Parent Task"] --> CH["Child Task"]
```

Task C becomes eligible for `READY` only when all dependency tasks are
`COMPLETED`.

Parent-child links are stored as metadata and maintained separately from
dependency validation.

## Event Flow

```mermaid
flowchart LR
    TM["Task Manager"] --> EB["Event Bus"]
    EB --> S1["Subscriber 1"]
    EB --> S2["Subscriber 2"]
    EB --> S3["Future Module"]
```

Task lifecycle changes emit typed events such as:

- `TASK_CREATED`
- `TASK_UPDATED`
- `TASK_STARTED`
- `TASK_PAUSED`
- `TASK_RESUMED`
- `TASK_COMPLETED`
- `TASK_FAILED`
- `TASK_CANCELLED`
- `TASK_PROGRESS_UPDATED`
- `TASK_TIMEOUT`
- `TASK_RETRY`
- `TASK_REMOVED`

## Retry Strategy

- A task can only be retried after `FAILED` or `TIMEOUT`.
- The retry counter increments on each retry.
- Once the retry limit is reached, retrying raises an error.
- Retried tasks are returned to the queue in `QUEUED` status.

## Extension Points

- `TaskRepository` can later be backed by SQLite or PostgreSQL.
- `TaskQueue` can later be replaced with a distributed queue or scheduler.
- `TaskManager` can later gain execution orchestration without changing the
  current task model.
- Event subscribers can react to task lifecycle changes without coupling to the
  manager internals.

