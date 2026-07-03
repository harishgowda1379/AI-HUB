# Desktop Command Engine

The Desktop Command Engine is the operating-system layer of AI Hub Agent.

It is responsible for executing desktop commands through controllers and a
platform adapter. It does not contain workflow logic, AI provider logic, or
autonomous behavior.

## Desktop Architecture

```mermaid
flowchart TD
    CMD["Desktop Command"] --> EXE["Command Executor"]
    EXE --> MSC["Mouse Controller"]
    EXE --> KBC["Keyboard Controller"]
    EXE --> CBC["Clipboard Controller"]
    EXE --> WNC["Window Controller"]
    EXE --> SSC["Screenshot Controller"]
    MSC --> ADA["Desktop Adapter"]
    KBC --> ADA
    CBC --> ADA
    WNC --> ADA
    SSC --> ADA
    ADA --> OS["Operating System"]
```

## Controller Diagram

```mermaid
flowchart LR
    MSC["Mouse Controller"]
    KBC["Keyboard Controller"]
    CBC["Clipboard Controller"]
    WNC["Window Controller"]
    SSC["Screenshot Controller"]
```

Controllers are independent and communicate only with the adapter and event bus.

## Adapter Diagram

```mermaid
flowchart LR
    C["Controllers"] --> A["Desktop Adapter"]
    A --> W["Windows Adapter"]
    W --> P["Platform APIs"]
```

The current implementation ships with a Windows adapter. Future adapters can be
added without changing controller interfaces.

## Command Execution Flow

```mermaid
sequenceDiagram
    participant F as Future Module
    participant E as Command Executor
    participant C as Controller
    participant A as Adapter
    participant O as Operating System

    F->>E: submit command
    E->>E: create history record
    E->>C: dispatch command
    C->>A: call platform method
    A->>O: perform desktop action
    O-->>A: OS result
    A-->>C: adapter result
    C-->>E: controller result
    E->>E: store history/result
```

## Event Flow

```mermaid
flowchart LR
    E["Command Executor"] --> CE["COMMAND_CREATED"]
    E --> CS["COMMAND_STARTED"]
    E --> CC["COMMAND_COMPLETED"]
    E --> CF["COMMAND_FAILED"]
    MSC["Mouse Controller"] --> MM["MOUSE_MOVED"]
    KBC["Keyboard Controller"] --> KI["KEYBOARD_INPUT"]
    CBC["Clipboard Controller"] --> CU["CLIPBOARD_UPDATED"]
    WNC["Window Controller"] --> WC["WINDOW_CHANGED"]
    SSC["Screenshot Controller"] --> SC["SCREENSHOT_CAPTURED"]
```

## Dependency Diagram

```mermaid
flowchart TD
    ENG["DesktopCommandEngine"] --> EXE["DesktopCommandExecutor"]
    ENG --> ADA["DesktopAdapter"]
    EXE --> MSC["MouseController"]
    EXE --> KBC["KeyboardController"]
    EXE --> CBC["ClipboardController"]
    EXE --> WNC["WindowController"]
    EXE --> SSC["ScreenshotController"]
    MSC --> ADA
    KBC --> ADA
    CBC --> ADA
    WNC --> ADA
    SSC --> ADA
    EXE --> EB["EventBus"]
    MSC --> EB
    KBC --> EB
    CBC --> EB
    WNC --> EB
    SSC --> EB
```

## Notes

- Commands are immutable request objects.
- The executor owns history, timeout handling, retry orchestration, and result
  tracking.
- Controllers remain thin and testable.
- The adapter is the only layer that knows about platform-specific libraries.

