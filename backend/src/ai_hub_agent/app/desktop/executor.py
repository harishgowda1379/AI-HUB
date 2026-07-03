from __future__ import annotations

from concurrent.futures import CancelledError, Future, ThreadPoolExecutor, TimeoutError
from dataclasses import dataclass, field
from datetime import datetime, timezone
from threading import RLock, Event
from typing import Any
from uuid import UUID

from ai_hub_agent.app.core.logging import logger
from ai_hub_agent.app.desktop.adapters.base import DesktopAdapter
from ai_hub_agent.app.desktop.commands import (
    ClickMouseCommand,
    ClearClipboardCommand,
    CopyCommand,
    DesktopCommand,
    DoubleClickCommand,
    FindWindowCommand,
    FocusWindowCommand,
    GetActiveWindowCommand,
    HotkeyCommand,
    KeyPressCommand,
    ListWindowsCommand,
    MaximizeWindowCommand,
    MinimizeWindowCommand,
    MoveMouseCommand,
    PasteCommand,
    ReadClipboardCommand,
    RestoreWindowCommand,
    RightClickCommand,
    ScrollCommand,
    TakeScreenshotCommand,
    TypeTextCommand,
    WriteClipboardCommand,
)
from ai_hub_agent.app.desktop.controllers.clipboard import ClipboardController
from ai_hub_agent.app.desktop.controllers.keyboard import KeyboardController
from ai_hub_agent.app.desktop.controllers.mouse import MouseController
from ai_hub_agent.app.desktop.controllers.screenshot import ScreenshotController
from ai_hub_agent.app.desktop.controllers.window import WindowController
from ai_hub_agent.app.desktop.history import CommandHistoryStore, InMemoryCommandHistoryStore
from ai_hub_agent.app.desktop.models import CommandHistoryEntry, CommandResult, CommandStatus
from ai_hub_agent.app.events.bus import EventBus
from ai_hub_agent.app.events.models import (
    CommandCompletedEvent,
    CommandCreatedEvent,
    CommandFailedEvent,
    CommandStartedEvent,
)


@dataclass(slots=True)
class DesktopCommandExecutor:
    mouse_controller: MouseController
    keyboard_controller: KeyboardController
    clipboard_controller: ClipboardController
    window_controller: WindowController
    screenshot_controller: ScreenshotController
    event_bus: EventBus | None = None
    history_store: CommandHistoryStore = field(default_factory=InMemoryCommandHistoryStore)
    max_workers: int = 4
    _pool: ThreadPoolExecutor | None = field(default=None, init=False, repr=False)
    _lock: RLock = field(default_factory=RLock, init=False, repr=False)
    _futures: dict[UUID, Future[CommandResult]] = field(default_factory=dict, init=False, repr=False)
    _cancel_events: dict[UUID, Event] = field(default_factory=dict, init=False, repr=False)

    def __post_init__(self) -> None:
        self._pool = ThreadPoolExecutor(max_workers=self.max_workers)

    def submit(self, command: DesktopCommand) -> UUID:
        return self._submit(command, register=True)

    def execute(self, command: DesktopCommand) -> CommandResult:
        command_id = self._submit(command, register=True)
        return self.wait(command_id, timeout=command.timeout)

    def wait(self, command_id: UUID, timeout: float | None = None) -> CommandResult:
        future = self._future(command_id)
        command = self._command(command_id)
        effective_timeout = command.timeout if timeout is None else timeout

        try:
            result = future.result(timeout=effective_timeout)
        except CancelledError:
            return self._handle_cancelled(command_id)
        except TimeoutError:
            return self._handle_timeout(command_id)
        except Exception as exc:
            return self._handle_failure(command, exc)
        finally:
            with self._lock:
                self._futures.pop(command_id, None)
                self._cancel_events.pop(command_id, None)

        self._finalize_success(result)
        return result

    def cancel(self, command_id: UUID) -> CommandResult:
        future = self._future(command_id)
        command = self._command(command_id)
        if future.done():
            return self.get_result(command_id) or self._handle_cancelled(command_id)

        with self._lock:
            cancel_event = self._cancel_events.get(command_id)
            if cancel_event is not None:
                cancel_event.set()
        if not future.cancel():
            if future.running():
                raise RuntimeError("command is already running and cannot be cancelled safely")
            return self._handle_cancelled(command_id)
        now = datetime.now(timezone.utc)
        result = CommandResult(
            command_id=command.command_id,
            command_name=command.command_name,
            status=CommandStatus.CANCELLED,
            success=False,
            started_at=now,
            finished_at=now,
            duration_ms=0.0,
            error=None,
            retry_count=self._history_entry(command_id).attempts - 1,
            cancelled=True,
        )
        self._store_result(command_id, result)
        logger.bind(command_id=str(command_id), command_name=command.command_name).info(
            "Command cancelled"
        )
        return result

    def retry(self, command_id: UUID) -> CommandResult:
        entry = self._history_entry(command_id)
        command = entry.command
        if entry.attempts - 1 >= command.retry_limit:
            raise ValueError("retry limit reached")
        logger.bind(command_id=str(command_id), attempt=entry.attempts + 1).info(
            "Command retry requested"
        )
        command_id = self._submit(command, register=True)
        return self.wait(command_id, timeout=command.timeout)

    def history(self) -> list[CommandHistoryEntry]:
        if hasattr(self.history_store, "list"):
            return self.history_store.list()
        return []

    def get_result(self, command_id: UUID) -> CommandResult | None:
        entry = self.history_store.get(command_id)
        return None if entry is None else entry.result

    def _register_command(self, command: DesktopCommand) -> None:
        entry = CommandHistoryEntry(
            command=command.model_copy(deep=True),
            command_name=command.command_name,
            attempts=1,
        )
        self.history_store.save(entry)
        logger.bind(command_id=str(command.command_id), command_name=command.command_name).info(
            "Command created"
        )
        self._publish(
            CommandCreatedEvent(
                source="desktop-command-executor",
                command_id=str(command.command_id),
                command_name=command.command_name,
                payload=command.model_dump(mode="json"),
            )
        )

    def _submit(self, command: DesktopCommand, *, register: bool) -> UUID:
        if register:
            self._register_command(command)
        cancel_event = Event()
        future = self._pool.submit(self._execute_in_worker, command, cancel_event)
        with self._lock:
            self._futures[command.command_id] = future
            self._cancel_events[command.command_id] = cancel_event
        return command.command_id

    def _execute_in_worker(self, command: DesktopCommand, cancel_event: Event) -> CommandResult:
        started_at = datetime.now(timezone.utc)
        self._publish(
            CommandStartedEvent(
                source="desktop-command-executor",
                command_id=str(command.command_id),
                command_name=command.command_name,
                payload=command.model_dump(mode="json"),
            )
        )
        logger.bind(command_id=str(command.command_id), command_name=command.command_name).info(
            "Command started"
        )
        if cancel_event.is_set():
            return self._build_result(command, started_at, started_at, CommandStatus.CANCELLED, error="cancelled before start", cancelled=True)

        try:
            output = self._dispatch(command)
            finished_at = datetime.now(timezone.utc)
            return self._build_result(command, started_at, finished_at, CommandStatus.COMPLETED, output=output)
        except Exception as exc:
            finished_at = datetime.now(timezone.utc)
            return self._build_result(
                command,
                started_at,
                finished_at,
                CommandStatus.FAILED,
                error=str(exc),
            )

    def _dispatch(self, command: DesktopCommand) -> dict[str, Any]:
        if isinstance(command, MoveMouseCommand):
            self.mouse_controller.move(
                command.parameters.x,
                command.parameters.y,
                duration=command.parameters.duration,
                relative=command.parameters.relative,
                command_id=str(command.command_id),
            )
            return command.parameters.model_dump()
        if isinstance(command, ClickMouseCommand):
            self.mouse_controller.click(
                button=command.parameters.button,
                clicks=command.parameters.clicks,
                interval=command.parameters.interval,
                x=command.parameters.x,
                y=command.parameters.y,
            )
            return command.parameters.model_dump()
        if isinstance(command, DoubleClickCommand):
            self.mouse_controller.double_click(
                button=command.parameters.button,
                interval=command.parameters.interval,
                x=command.parameters.x,
                y=command.parameters.y,
            )
            return command.parameters.model_dump()
        if isinstance(command, RightClickCommand):
            self.mouse_controller.right_click(x=command.parameters.x, y=command.parameters.y)
            return command.parameters.model_dump()
        if isinstance(command, ScrollCommand):
            self.mouse_controller.scroll(
                amount=command.parameters.amount,
                dx=command.parameters.dx,
                dy=command.parameters.dy,
                x=command.parameters.x,
                y=command.parameters.y,
            )
            return command.parameters.model_dump()
        if isinstance(command, TypeTextCommand):
            self.keyboard_controller.type_text(
                command.parameters.text,
                interval=command.parameters.interval,
                command_id=str(command.command_id),
            )
            return command.parameters.model_dump()
        if isinstance(command, KeyPressCommand):
            self.keyboard_controller.press_key(command.parameters.key, command_id=str(command.command_id))
            return command.parameters.model_dump()
        if isinstance(command, HotkeyCommand):
            self.keyboard_controller.hotkey(command.parameters.keys, command_id=str(command.command_id))
            return command.parameters.model_dump()
        if isinstance(command, CopyCommand):
            value = self.clipboard_controller.copy(command.parameters.text, command_id=str(command.command_id))
            return {"text": value}
        if isinstance(command, PasteCommand):
            value = self.clipboard_controller.paste(command.parameters.text, command_id=str(command.command_id))
            return {"text": value}
        if isinstance(command, ReadClipboardCommand):
            value = self.clipboard_controller.read(command_id=str(command.command_id))
            return {"text": value}
        if isinstance(command, WriteClipboardCommand):
            value = self.clipboard_controller.write(command.parameters.text, command_id=str(command.command_id))
            return {"text": value}
        if isinstance(command, ClearClipboardCommand):
            value = self.clipboard_controller.clear(command_id=str(command.command_id))
            return {"text": value}
        if isinstance(command, TakeScreenshotCommand):
            if command.parameters.region is None:
                metadata = self.screenshot_controller.capture_full_screen(
                    command_id=str(command.command_id),
                    save_path=command.parameters.save_path,
                )
            else:
                metadata = self.screenshot_controller.capture_region(
                    command.parameters.region,
                    command_id=str(command.command_id),
                    save_path=command.parameters.save_path,
                )
            return metadata.model_dump(mode="json")
        if isinstance(command, GetActiveWindowCommand):
            window = self.window_controller.get_active_window(command_id=str(command.command_id))
            return {} if window is None else window.model_dump(mode="json")
        if isinstance(command, FocusWindowCommand):
            window = self.window_controller.focus(
                title=command.parameters.title,
                handle=command.parameters.handle,
                command_id=str(command.command_id),
            )
            return {} if window is None else window.model_dump(mode="json")
        if isinstance(command, ListWindowsCommand):
            return {
                "windows": [window.model_dump(mode="json") for window in self.window_controller.list_windows()]
            }
        if isinstance(command, FindWindowCommand):
            return {
                "windows": [window.model_dump(mode="json") for window in self.window_controller.find_by_title(command.parameters.title)]
            }
        if isinstance(command, MinimizeWindowCommand):
            window = self.window_controller.minimize(
                title=command.parameters.title,
                handle=command.parameters.handle,
            )
            return {} if window is None else window.model_dump(mode="json")
        if isinstance(command, MaximizeWindowCommand):
            window = self.window_controller.maximize(
                title=command.parameters.title,
                handle=command.parameters.handle,
            )
            return {} if window is None else window.model_dump(mode="json")
        if isinstance(command, RestoreWindowCommand):
            window = self.window_controller.restore(
                title=command.parameters.title,
                handle=command.parameters.handle,
            )
            return {} if window is None else window.model_dump(mode="json")
        raise TypeError(f"Unsupported command type: {command.command_name}")

    def _handle_timeout(self, command_id: UUID) -> CommandResult:
        command = self._command(command_id)
        now = datetime.now(timezone.utc)
        result = CommandResult(
            command_id=command.command_id,
            command_name=command.command_name,
            status=CommandStatus.TIMEOUT,
            success=False,
            started_at=now,
            finished_at=now,
            duration_ms=0.0,
            error="command timed out",
            retry_count=self._history_entry(command_id).attempts - 1,
            timed_out=True,
        )
        self._store_result(command_id, result)
        self._publish(
            CommandFailedEvent(
                source="desktop-command-executor",
                command_id=str(command.command_id),
                command_name=command.command_name,
                payload={"error": result.error, "timed_out": True},
            )
        )
        logger.bind(command_id=str(command_id), command_name=command.command_name).error(
            "Command timed out"
        )
        return result

    def _handle_cancelled(self, command_id: UUID) -> CommandResult:
        command = self._command(command_id)
        now = datetime.now(timezone.utc)
        result = CommandResult(
            command_id=command.command_id,
            command_name=command.command_name,
            status=CommandStatus.CANCELLED,
            success=False,
            started_at=now,
            finished_at=now,
            duration_ms=0.0,
            error=None,
            retry_count=self._history_entry(command_id).attempts - 1,
            cancelled=True,
        )
        self._store_result(command_id, result)
        logger.bind(command_id=str(command_id), command_name=command.command_name).info(
            "Command cancelled"
        )
        return result

    def _handle_failure(self, command: DesktopCommand, exc: Exception) -> CommandResult:
        now = datetime.now(timezone.utc)
        result = CommandResult(
            command_id=command.command_id,
            command_name=command.command_name,
            status=CommandStatus.FAILED,
            success=False,
            started_at=now,
            finished_at=now,
            duration_ms=0.0,
            error=str(exc),
            retry_count=self._history_entry(command.command_id).attempts - 1,
        )
        self._store_result(command.command_id, result)
        self._publish(
            CommandFailedEvent(
                source="desktop-command-executor",
                command_id=str(command.command_id),
                command_name=command.command_name,
                payload={"error": str(exc)},
            )
        )
        logger.bind(command_id=str(command.command_id), error=str(exc)).exception(
            "Command failed"
        )
        return result

    def _finalize_success(self, result: CommandResult) -> None:
        self._store_result(result.command_id, result)
        self._publish(
            CommandCompletedEvent(
                source="desktop-command-executor",
                command_id=str(result.command_id),
                command_name=result.command_name,
                payload=result.model_dump(mode="json"),
            )
        )
        logger.bind(
            command_id=str(result.command_id),
            command_name=result.command_name,
            duration_ms=result.duration_ms,
            output=result.output,
        ).info("Command completed")

    def _build_result(
        self,
        command: DesktopCommand,
        started_at: datetime,
        finished_at: datetime,
        status: CommandStatus,
        *,
        output: dict[str, Any] | None = None,
        error: str | None = None,
        cancelled: bool = False,
        timed_out: bool = False,
    ) -> CommandResult:
        duration_ms = round((finished_at - started_at).total_seconds() * 1000, 2)
        success = status == CommandStatus.COMPLETED
        return CommandResult(
            command_id=command.command_id,
            command_name=command.command_name,
            status=status,
            success=success,
            started_at=started_at,
            finished_at=finished_at,
            duration_ms=duration_ms,
            output=output or {},
            error=error,
            retry_count=self._history_entry(command.command_id).attempts - 1,
            timed_out=timed_out,
            cancelled=cancelled,
        )

    def _store_result(self, command_id: UUID, result: CommandResult) -> None:
        self.history_store.update_result(command_id, result)

    def _publish(self, event: Any) -> None:
        if self.event_bus is None:
            return
        self.event_bus.publish_sync(event)

    def _future(self, command_id: UUID) -> Future[CommandResult]:
        with self._lock:
            try:
                return self._futures[command_id]
            except KeyError as exc:
                raise KeyError(f"Command '{command_id}' is not running") from exc

    def _command(self, command_id: UUID) -> DesktopCommand:
        entry = self._history_entry(command_id)
        return entry.command

    def _history_entry(self, command_id: UUID) -> CommandHistoryEntry:
        entry = self.history_store.get(command_id)
        if entry is None:
            raise KeyError(f"Command '{command_id}' is not registered")
        return entry
