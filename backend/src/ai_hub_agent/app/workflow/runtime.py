from __future__ import annotations

import time
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import datetime, timezone
from threading import Event, RLock
from typing import Any
from uuid import UUID, uuid4

from ai_hub_agent.app.core.logging import logger
from ai_hub_agent.app.desktop.commands import DesktopCommand
from ai_hub_agent.app.events.bus import EventBus
from ai_hub_agent.app.events.models import BaseEvent
from ai_hub_agent.app.perception.engine import PerceptionEngine
from ai_hub_agent.app.perception.models import ScreenRegion, SystemSnapshot, WindowSnapshot
from ai_hub_agent.app.providers.manager import ProviderManager
from ai_hub_agent.app.services.registry import ServiceRegistry
from ai_hub_agent.app.state.manager import StateManager
from ai_hub_agent.app.tasks.manager import TaskManager
from ai_hub_agent.app.tasks.models import TaskCreate, TaskStatus
from ai_hub_agent.app.workflow.conditions import WorkflowConditionEvaluator
from ai_hub_agent.app.workflow.models import (
    Workflow,
    WorkflowCondition,
    WorkflowConditionType,
    WorkflowContext,
    WorkflowHistory,
    WorkflowHistoryEntry,
    WorkflowInstance,
    WorkflowMetadata,
    WorkflowResult,
    WorkflowStatistics,
    WorkflowStatus,
    WorkflowStep,
    WorkflowStepResult,
    WorkflowStepType,
    WorkflowTrigger,
    WorkflowVariable,
    WorkflowVariableScope,
    utcnow,
)
from ai_hub_agent.app.workflow.repository import (
    InMemoryWorkflowInstanceRepository,
    InMemoryWorkflowRepository,
    WorkflowInstanceRepository,
    WorkflowRepository,
)
from ai_hub_agent.app.events.models import (
    WorkflowCancelledEvent,
    WorkflowCompletedEvent,
    WorkflowCreatedEvent,
    WorkflowFailedEvent,
    WorkflowPausedEvent,
    WorkflowProgressEvent,
    WorkflowResumedEvent,
    WorkflowStartedEvent,
    WorkflowStepCompletedEvent,
    WorkflowStepFailedEvent,
    WorkflowStepStartedEvent,
    WorkflowTimeoutEvent,
    WorkflowWaitingEvent,
)


@dataclass(slots=True)
class _WaitHandle:
    event: Event = field(default_factory=Event)
    subscription_ids: list[tuple[str, str]] = field(default_factory=list)


@dataclass(slots=True)
class WorkflowRuntime:
    event_bus: EventBus
    task_manager: TaskManager
    desktop_engine: Any
    perception_engine: PerceptionEngine
    state_manager: StateManager
    service_registry: ServiceRegistry
    workflow_repository: WorkflowRepository = field(default_factory=InMemoryWorkflowRepository)
    instance_repository: WorkflowInstanceRepository = field(default_factory=InMemoryWorkflowInstanceRepository)
    provider_manager: ProviderManager | None = None
    max_workers: int = 2
    _executor: ThreadPoolExecutor = field(init=False, repr=False)
    _lock: RLock = field(default_factory=RLock, init=False, repr=False)
    _futures: dict[UUID, Future[WorkflowResult]] = field(default_factory=dict, init=False, repr=False)
    _waiters: dict[UUID, _WaitHandle] = field(default_factory=dict, init=False, repr=False)
    _condition_evaluator: WorkflowConditionEvaluator = field(
        default_factory=WorkflowConditionEvaluator, init=False, repr=False
    )

    def __post_init__(self) -> None:
        self._executor = ThreadPoolExecutor(max_workers=self.max_workers)
        self._register_events()

    def shutdown(self, *, wait: bool = False) -> None:
        self._executor.shutdown(wait=wait, cancel_futures=True)

    def register_workflow(self, workflow: Workflow) -> Workflow:
        stored = self.workflow_repository.add(workflow)
        logger.bind(workflow_id=str(stored.workflow_id), workflow_name=stored.name).info(
            "Workflow registered"
        )
        self._publish(
            WorkflowCreatedEvent(
                source="workflow-runtime",
                workflow_id=str(stored.workflow_id),
                payload=stored.model_dump(mode="json"),
            )
        )
        return stored

    def list_workflows(self) -> list[Workflow]:
        return self.workflow_repository.list()

    def get_workflow(self, workflow_id: UUID) -> Workflow | None:
        return self.workflow_repository.get(workflow_id)

    def start(self, workflow: Workflow | UUID, *, input_data: dict[str, Any] | None = None) -> WorkflowInstance:
        stored_workflow = self._resolve_workflow(workflow)
        instance = self._create_instance(stored_workflow, input_data=input_data or {})
        instance.status = WorkflowStatus.RUNNING
        instance.started_at = utcnow()
        instance.statistics.started_at = instance.started_at
        instance.history = WorkflowHistory(
            workflow_id=stored_workflow.workflow_id,
            instance_id=instance.instance_id,
        )
        self.instance_repository.add(instance)
        self._sync_state(instance)
        logger.bind(
            workflow_id=str(stored_workflow.workflow_id),
            instance_id=str(instance.instance_id),
        ).info("Workflow started")
        self._publish(
            WorkflowStartedEvent(
                source="workflow-runtime",
                workflow_id=str(stored_workflow.workflow_id),
                instance_id=str(instance.instance_id),
                payload=instance.model_dump(mode="json"),
            )
        )
        with self._lock:
            self._futures[instance.instance_id] = self._executor.submit(
                self._run_instance,
                instance.instance_id,
            )
        return self.get_instance(instance.instance_id)

    def pause(self, instance_id: UUID) -> WorkflowInstance:
        instance = self._require_instance(instance_id)
        if instance.status not in {WorkflowStatus.RUNNING, WorkflowStatus.WAITING}:
            raise ValueError("workflow can only be paused while running or waiting")
        instance.status = WorkflowStatus.PAUSED
        instance.paused_at = utcnow()
        self._store_instance(instance)
        self._sync_state(instance)
        logger.bind(instance_id=str(instance_id)).info("Workflow paused")
        self._publish(
            WorkflowPausedEvent(
                source="workflow-runtime",
                workflow_id=str(instance.workflow_id),
                instance_id=str(instance.instance_id),
                payload=instance.model_dump(mode="json"),
            )
        )
        return self.get_instance(instance_id)

    def resume(self, instance_id: UUID) -> WorkflowInstance:
        instance = self._require_instance(instance_id)
        if instance.status != WorkflowStatus.PAUSED:
            raise ValueError("workflow can only be resumed from PAUSED state")
        instance.status = WorkflowStatus.RUNNING
        instance.paused_at = None
        self._store_instance(instance)
        self._sync_state(instance)
        logger.bind(instance_id=str(instance_id)).info("Workflow resumed")
        self._publish(
            WorkflowResumedEvent(
                source="workflow-runtime",
                workflow_id=str(instance.workflow_id),
                instance_id=str(instance.instance_id),
                payload=instance.model_dump(mode="json"),
            )
        )
        return self.get_instance(instance_id)

    def cancel(self, instance_id: UUID, reason: str | None = None) -> WorkflowInstance:
        instance = self._require_instance(instance_id)
        if self._is_terminal(instance.status):
            return instance
        instance.status = WorkflowStatus.CANCELLED
        instance.error = reason
        instance.finished_at = utcnow()
        instance.statistics.finished_at = instance.finished_at
        instance.statistics.duration_ms = self._duration(instance.started_at, instance.finished_at)
        self._cancel_waiter(instance.instance_id)
        self._store_instance(instance)
        self._sync_state(instance)
        logger.bind(instance_id=str(instance_id), reason=reason).info("Workflow cancelled")
        self._publish(
            WorkflowCancelledEvent(
                source="workflow-runtime",
                workflow_id=str(instance.workflow_id),
                instance_id=str(instance.instance_id),
                payload={"reason": reason},
            )
        )
        return self.get_instance(instance_id)

    def retry(self, instance_id: UUID) -> WorkflowInstance:
        instance = self._require_instance(instance_id)
        if instance.status not in {WorkflowStatus.FAILED, WorkflowStatus.TIMEOUT}:
            raise ValueError("workflow can only be retried after FAILED or TIMEOUT")
        return self.start(instance.workflow_id, input_data=instance.context.input)

    def restart(self, instance_id: UUID) -> WorkflowInstance:
        instance = self._require_instance(instance_id)
        return self.start(instance.workflow_id, input_data=instance.context.input)

    def skip_step(self, instance_id: UUID) -> WorkflowInstance:
        instance = self._require_instance(instance_id)
        self._advance_step(instance, skipped=True)
        return self.get_instance(instance_id)

    def move_to_step(self, instance_id: UUID, step_index: int) -> WorkflowInstance:
        instance = self._require_instance(instance_id)
        workflow = self._resolve_workflow(instance.workflow_id)
        if not 0 <= step_index < len(workflow.steps):
            raise IndexError("step index is out of range")
        instance.current_step_index = step_index
        instance.current_step_id = workflow.steps[step_index].step_id
        instance.status = WorkflowStatus.RUNNING
        self._store_instance(instance)
        self._sync_state(instance)
        return self.get_instance(instance_id)

    def current_step(self, instance_id: UUID) -> WorkflowStep | None:
        instance = self._require_instance(instance_id)
        workflow = self._resolve_workflow(instance.workflow_id)
        if instance.current_step_index >= len(workflow.steps):
            return None
        return workflow.steps[instance.current_step_index]

    def history(self, instance_id: UUID) -> WorkflowHistory:
        return self._require_instance(instance_id).history or WorkflowHistory(
            workflow_id=self._require_instance(instance_id).workflow_id,
            instance_id=instance_id,
        )

    def result(self, instance_id: UUID) -> WorkflowResult | None:
        instance = self.instance_repository.get(instance_id)
        if instance is None:
            return None
        return self._to_result(instance)

    def get_instance(self, instance_id: UUID) -> WorkflowInstance:
        return self._require_instance(instance_id)

    def list_instances(self) -> list[WorkflowInstance]:
        return self.instance_repository.list()

    def progress(self, instance_id: UUID) -> int:
        return self._require_instance(instance_id).progress

    def set_variable(
        self,
        instance_id: UUID,
        name: str,
        value: Any,
        *,
        scope: WorkflowVariableScope = WorkflowVariableScope.WORKFLOW,
    ) -> WorkflowInstance:
        instance = self._require_instance(instance_id)
        self._set_variable(instance, WorkflowVariable(name=name, value=value, scope=scope))
        return self.get_instance(instance_id)

    def get_variable(self, instance_id: UUID, name: str) -> Any:
        instance = self._require_instance(instance_id)
        return instance.context.runtime_variables.get(name)

    def update_variable(self, instance_id: UUID, name: str, value: Any) -> WorkflowInstance:
        return self.set_variable(instance_id, name, value)

    def delete_variable(self, instance_id: UUID, name: str) -> WorkflowInstance:
        instance = self._require_instance(instance_id)
        instance.context.runtime_variables.pop(name, None)
        self._store_instance(instance)
        self._sync_state(instance)
        return self.get_instance(instance_id)

    def execute_step(self, instance_id: UUID) -> WorkflowStepResult:
        instance = self._require_instance(instance_id)
        workflow = self._resolve_workflow(instance.workflow_id)
        if instance.current_step_index >= len(workflow.steps):
            raise IndexError("workflow has no remaining steps")
        step = workflow.steps[instance.current_step_index]
        return self._execute_step(instance, step)

    def shutdown_instance(self, instance_id: UUID) -> None:
        self._cancel_waiter(instance_id)
        with self._lock:
            future = self._futures.pop(instance_id, None)
        if future is not None:
            future.cancel()

    def _run_instance(self, instance_id: UUID) -> WorkflowResult:
        instance = self._require_instance(instance_id)
        workflow = self._resolve_workflow(instance.workflow_id)
        started_at = instance.started_at or utcnow()
        instance.started_at = started_at
        instance.statistics.started_at = instance.statistics.started_at or started_at
        self._store_instance(instance)

        try:
            while True:
                instance = self._require_instance(instance_id)
                if instance.status == WorkflowStatus.PAUSED:
                    time.sleep(0.05)
                    continue
                if instance.status == WorkflowStatus.CANCELLED:
                    return self._to_result(instance)
                if instance.current_step_index >= len(workflow.steps):
                    return self._complete_instance(instance)

                step = workflow.steps[instance.current_step_index]
                result = self._execute_step(instance, step)
                if result.status == WorkflowStatus.WAITING:
                    return self._to_result(self._require_instance(instance_id))
                if result.status == WorkflowStatus.FAILED:
                    return self._to_result(self._require_instance(instance_id))
                if result.status in {WorkflowStatus.TIMEOUT, WorkflowStatus.CANCELLED}:
                    return self._to_result(self._require_instance(instance_id))
                self._advance_step(instance)
        except _WorkflowCancelled:
            return self._to_result(self._require_instance(instance_id))
        except _WorkflowTimedOut as exc:
            return self._timeout_instance(instance_id, str(exc))
        except Exception as exc:
            return self._fail_instance(instance_id, str(exc))
        finally:
            with self._lock:
                self._futures.pop(instance_id, None)

    def _execute_step(self, instance: WorkflowInstance, step: WorkflowStep) -> WorkflowStepResult:
        self._refresh_instance(instance)
        history_entry = WorkflowHistoryEntry(
            step_id=step.step_id,
            step_name=step.name,
            step_type=step.step_type,
            status=WorkflowStatus.RUNNING,
            started_at=utcnow(),
        )
        instance.current_step_id = step.step_id
        self._append_history(instance, history_entry)
        self._publish(
            WorkflowStepStartedEvent(
                source="workflow-runtime",
                workflow_id=str(instance.workflow_id),
                instance_id=str(instance.instance_id),
                step_id=str(step.step_id),
                payload=step.model_dump(mode="json"),
            )
        )
        logger.bind(
            workflow_id=str(instance.workflow_id),
            instance_id=str(instance.instance_id),
            step_id=str(step.step_id),
            step_name=step.name,
        ).info("Workflow step started")

        try:
            output = self._execute_step_action(instance, step)
            if instance.status == WorkflowStatus.WAITING:
                instance.status = WorkflowStatus.RUNNING
            finished_at = utcnow()
            history_entry.status = WorkflowStatus.COMPLETED
            history_entry.finished_at = finished_at
            history_entry.duration_ms = self._duration(history_entry.started_at, finished_at)
            history_entry.output = output or {}
            self._update_history_entry(instance, history_entry)
            instance.statistics.steps_completed += 1
            self._publish_progress(instance)
            self._publish(
                WorkflowStepCompletedEvent(
                    source="workflow-runtime",
                    workflow_id=str(instance.workflow_id),
                    instance_id=str(instance.instance_id),
                    step_id=str(step.step_id),
                    payload=output or {},
                )
            )
            logger.bind(
                workflow_id=str(instance.workflow_id),
                instance_id=str(instance.instance_id),
                step_id=str(step.step_id),
                duration_ms=history_entry.duration_ms,
            ).info("Workflow step completed")
            return WorkflowStepResult(
                workflow_id=instance.workflow_id,
                instance_id=instance.instance_id,
                step_id=step.step_id,
                step_name=step.name,
                step_type=step.step_type,
                status=WorkflowStatus.COMPLETED,
                output=output or {},
            )
        except _WorkflowWaiting:
            finished_at = utcnow()
            history_entry.status = WorkflowStatus.WAITING
            history_entry.finished_at = finished_at
            history_entry.duration_ms = self._duration(history_entry.started_at, finished_at)
            history_entry.output = {}
            self._update_history_entry(instance, history_entry)
            instance.status = WorkflowStatus.WAITING
            instance.statistics.waits += 1
            self._store_instance(instance)
            self._sync_state(instance)
            self._publish(
                WorkflowWaitingEvent(
                    source="workflow-runtime",
                    workflow_id=str(instance.workflow_id),
                    instance_id=str(instance.instance_id),
                    step_id=str(step.step_id),
                    payload=step.model_dump(mode="json"),
                )
            )
            self._arm_condition_waiter(instance, step)
            logger.bind(
                workflow_id=str(instance.workflow_id),
                instance_id=str(instance.instance_id),
                step_id=str(step.step_id),
            ).info("Workflow waiting")
            return WorkflowStepResult(
                workflow_id=instance.workflow_id,
                instance_id=instance.instance_id,
                step_id=step.step_id,
                step_name=step.name,
                step_type=step.step_type,
                status=WorkflowStatus.WAITING,
            )
        except _WorkflowTimedOut as exc:
            finished_at = utcnow()
            history_entry.status = WorkflowStatus.TIMEOUT
            history_entry.finished_at = finished_at
            history_entry.duration_ms = self._duration(history_entry.started_at, finished_at)
            history_entry.error = str(exc)
            self._update_history_entry(instance, history_entry)
            instance.status = WorkflowStatus.TIMEOUT
            instance.error = str(exc)
            instance.finished_at = finished_at
            instance.statistics.finished_at = finished_at
            instance.statistics.duration_ms = self._duration(instance.started_at, finished_at)
            self._store_instance(instance)
            self._sync_state(instance)
            self._publish(
                WorkflowTimeoutEvent(
                    source="workflow-runtime",
                    workflow_id=str(instance.workflow_id),
                    instance_id=str(instance.instance_id),
                    step_id=str(step.step_id),
                    payload={"error": str(exc)},
                )
            )
            return WorkflowStepResult(
                workflow_id=instance.workflow_id,
                instance_id=instance.instance_id,
                step_id=step.step_id,
                step_name=step.name,
                step_type=step.step_type,
                status=WorkflowStatus.TIMEOUT,
                error=str(exc),
            )
        except _WorkflowCancelled as exc:
            raise exc
        except Exception as exc:
            finished_at = utcnow()
            history_entry.status = WorkflowStatus.FAILED
            history_entry.finished_at = finished_at
            history_entry.duration_ms = self._duration(history_entry.started_at, finished_at)
            history_entry.error = str(exc)
            self._update_history_entry(instance, history_entry)
            instance.statistics.steps_failed += 1
            instance.context.errors.append(str(exc))
            instance.error = str(exc)
            self._store_instance(instance)
            self._sync_state(instance)
            self._publish(
                WorkflowStepFailedEvent(
                    source="workflow-runtime",
                    workflow_id=str(instance.workflow_id),
                    instance_id=str(instance.instance_id),
                    step_id=str(step.step_id),
                    payload={"error": str(exc)},
                )
            )
            logger.bind(
                workflow_id=str(instance.workflow_id),
                instance_id=str(instance.instance_id),
                step_id=str(step.step_id),
                error=str(exc),
            ).exception("Workflow step failed")
            if history_entry.retry_count < step.retry_limit:
                history_entry.retry_count += 1
                instance.statistics.retries += 1
                self._update_history_entry(instance, history_entry)
                self._store_instance(instance)
                return self._execute_step(instance, step)
            instance.status = WorkflowStatus.FAILED
            instance.finished_at = finished_at
            instance.statistics.finished_at = finished_at
            instance.statistics.duration_ms = self._duration(instance.started_at, finished_at)
            self._store_instance(instance)
            self._sync_state(instance)
            self._publish(
                WorkflowFailedEvent(
                    source="workflow-runtime",
                    workflow_id=str(instance.workflow_id),
                    instance_id=str(instance.instance_id),
                    payload={"error": str(exc)},
                )
            )
            return WorkflowStepResult(
                workflow_id=instance.workflow_id,
                instance_id=instance.instance_id,
                step_id=step.step_id,
                step_name=step.name,
                step_type=step.step_type,
                status=WorkflowStatus.FAILED,
                error=str(exc),
            )

    def _execute_step_action(self, instance: WorkflowInstance, step: WorkflowStep) -> dict[str, Any]:
        if step.step_type == WorkflowStepType.EXECUTE_COMMAND:
            command = self._require_value(step.parameters, "command")
            resolved = self._resolve_command(command)
            result = self.desktop_engine.execute(resolved)
            instance.statistics.commands_executed += 1
            return result.model_dump(mode="json")
        if step.step_type == WorkflowStepType.WAIT:
            condition = self._resolve_condition(step)
            self._wait_for_condition(instance, step, condition)
            return {"waited": True}
        if step.step_type == WorkflowStepType.CONDITION:
            condition = self._resolve_condition(step)
            if not self._condition_matches(condition, instance):
                self._wait_for_condition(instance, step, condition)
            return {"condition_met": True}
        if step.step_type == WorkflowStepType.SET_VARIABLE:
            name = self._require_value(step.parameters, "name")
            value = step.parameters.get("value")
            scope = WorkflowVariableScope(step.parameters.get("scope", WorkflowVariableScope.WORKFLOW.value))
            self._set_variable(instance, WorkflowVariable(name=name, value=value, scope=scope))
            return {"name": name, "value": value}
        if step.step_type == WorkflowStepType.GET_VARIABLE:
            name = self._require_value(step.parameters, "name")
            value = instance.context.runtime_variables.get(name)
            target = step.parameters.get("target")
            if target:
                instance.context.output[target] = value
            return {"name": name, "value": value}
        if step.step_type == WorkflowStepType.DELAY:
            seconds = float(step.parameters.get("seconds", step.timeout or 0.0))
            self._delay(instance, step, seconds)
            return {"seconds": seconds}
        if step.step_type == WorkflowStepType.PUBLISH_EVENT:
            event = self._build_event(step.parameters)
            self._publish(event)
            return {"event_type": event.event_type}
        if step.step_type == WorkflowStepType.CALL_SERVICE:
            service_name = self._require_value(step.parameters, "service_name")
            service = self.service_registry.resolve(service_name)
            method_name = step.parameters.get("method")
            arguments = step.parameters.get("arguments", [])
            keyword_arguments = step.parameters.get("keyword_arguments", {})
            value = service
            if method_name:
                value = getattr(service, method_name)(*arguments, **keyword_arguments)
            elif callable(service):
                value = service(*arguments, **keyword_arguments)
            instance.context.output[service_name] = value
            return {"service_name": service_name}
        if step.step_type == WorkflowStepType.CREATE_TASK:
            payload = self._require_value(step.parameters, "task")
            task = self.task_manager.create_task(
                payload if isinstance(payload, TaskCreate) else TaskCreate(**payload)
            )
            instance.statistics.tasks_created += 1
            return task.model_dump(mode="json")
        if step.step_type == WorkflowStepType.COMPLETE_TASK:
            task_id = UUID(str(self._require_value(step.parameters, "task_id")))
            result = step.parameters.get("result", {})
            task = self.task_manager.complete_task(task_id, result=result)
            instance.statistics.tasks_completed += 1
            return task.model_dump(mode="json")
        if step.step_type == WorkflowStepType.FAIL_WORKFLOW:
            raise RuntimeError(str(step.parameters.get("reason", "workflow failed")))
        raise ValueError(f"unsupported workflow step type: {step.step_type}")

    def _wait_for_condition(
        self,
        instance: WorkflowInstance,
        step: WorkflowStep,
        condition: WorkflowCondition | None,
    ) -> None:
        if condition is None:
            raise _WorkflowWaiting()
        if self._condition_matches(condition, instance):
            return

        handle = _WaitHandle()
        self._waiters[instance.instance_id] = handle
        timeout = condition.timeout if condition.timeout is not None else step.timeout
        deadline = None if timeout is None else time.monotonic() + timeout

        def on_event(event: BaseEvent) -> None:
            if self._condition_matches(condition, instance, event=event):
                handle.event.set()

        for event_name in self._condition_evaluator.observed_events(condition):
            subscription_id = self.event_bus.subscribe(event_name, on_event)
            handle.subscription_ids.append((event_name, subscription_id))

        self._publish_state_waiting(instance)
        try:
            while not handle.event.is_set():
                current = self._require_instance(instance.instance_id)
                if current.status == WorkflowStatus.CANCELLED:
                    raise _WorkflowCancelled("workflow cancelled")
                if current.status == WorkflowStatus.PAUSED:
                    time.sleep(0.05)
                    continue
                if deadline is not None and time.monotonic() >= deadline:
                    raise _WorkflowTimedOut("workflow step timed out")
                time.sleep(0.05)
        finally:
            self._cancel_waiter(instance.instance_id)

    def _delay(self, instance: WorkflowInstance, step: WorkflowStep, seconds: float) -> None:
        deadline = None if step.timeout is None else time.monotonic() + step.timeout
        remaining = seconds
        while remaining > 0:
            current = self._require_instance(instance.instance_id)
            if current.status == WorkflowStatus.CANCELLED:
                raise _WorkflowCancelled("workflow cancelled")
            if current.status == WorkflowStatus.PAUSED:
                time.sleep(0.05)
                continue
            if deadline is not None and time.monotonic() >= deadline:
                raise _WorkflowTimedOut("workflow step timed out")
            chunk = min(0.05, remaining)
            time.sleep(chunk)
            remaining -= chunk

    def _complete_instance(self, instance: WorkflowInstance) -> WorkflowResult:
        finished_at = utcnow()
        instance.status = WorkflowStatus.COMPLETED
        instance.progress = 100
        instance.finished_at = finished_at
        instance.statistics.finished_at = finished_at
        instance.statistics.duration_ms = self._duration(instance.started_at, finished_at)
        self._store_instance(instance)
        self._sync_state(instance)
        self._publish(
            WorkflowCompletedEvent(
                source="workflow-runtime",
                workflow_id=str(instance.workflow_id),
                instance_id=str(instance.instance_id),
                payload=instance.model_dump(mode="json"),
            )
        )
        logger.bind(
            workflow_id=str(instance.workflow_id),
            instance_id=str(instance.instance_id),
            duration_ms=instance.statistics.duration_ms,
        ).info("Workflow completed")
        return self._to_result(instance)

    def _fail_instance(self, instance_id: UUID, error: str) -> WorkflowResult:
        instance = self._require_instance(instance_id)
        instance.status = WorkflowStatus.FAILED
        instance.error = error
        instance.finished_at = utcnow()
        instance.statistics.finished_at = instance.finished_at
        instance.statistics.duration_ms = self._duration(instance.started_at, instance.finished_at)
        self._store_instance(instance)
        self._sync_state(instance)
        self._publish(
            WorkflowFailedEvent(
                source="workflow-runtime",
                workflow_id=str(instance.workflow_id),
                instance_id=str(instance.instance_id),
                payload={"error": error},
            )
        )
        logger.bind(
            workflow_id=str(instance.workflow_id),
            instance_id=str(instance.instance_id),
            error=error,
        ).exception("Workflow failed")
        return self._to_result(instance)

    def _timeout_instance(self, instance_id: UUID, error: str) -> WorkflowResult:
        instance = self._require_instance(instance_id)
        instance.status = WorkflowStatus.TIMEOUT
        instance.error = error
        instance.finished_at = utcnow()
        instance.statistics.finished_at = instance.finished_at
        instance.statistics.duration_ms = self._duration(instance.started_at, instance.finished_at)
        self._store_instance(instance)
        self._sync_state(instance)
        self._publish(
            WorkflowTimeoutEvent(
                source="workflow-runtime",
                workflow_id=str(instance.workflow_id),
                instance_id=str(instance.instance_id),
                payload={"error": error},
            )
        )
        logger.bind(
            workflow_id=str(instance.workflow_id),
            instance_id=str(instance.instance_id),
            error=error,
        ).error("Workflow timed out")
        return self._to_result(instance)

    def _advance_step(self, instance: WorkflowInstance, *, skipped: bool = False) -> WorkflowInstance:
        workflow = self._resolve_workflow(instance.workflow_id)
        if instance.current_step_index < len(workflow.steps):
            current_step = workflow.steps[instance.current_step_index]
            if skipped:
                entry = WorkflowHistoryEntry(
                    step_id=current_step.step_id,
                    step_name=current_step.name,
                    step_type=current_step.step_type,
                    status=WorkflowStatus.CANCELLED,
                    started_at=utcnow(),
                    finished_at=utcnow(),
                    output={"skipped": True},
                )
                self._append_history(instance, entry)
            instance.current_step_index += 1
            instance.current_step_id = None
        if instance.status not in {WorkflowStatus.PAUSED, WorkflowStatus.CANCELLED, WorkflowStatus.FAILED, WorkflowStatus.TIMEOUT}:
            instance.status = WorkflowStatus.RUNNING
        instance.progress = self._progress(instance, len(workflow.steps))
        if instance.current_step_index >= len(workflow.steps) and not self._is_terminal(instance.status):
            instance.status = WorkflowStatus.COMPLETED
        self._store_instance(instance)
        self._sync_state(instance)
        self._publish_progress(instance)
        return self._require_instance(instance.instance_id)

    def _progress(self, instance: WorkflowInstance, total_steps: int) -> int:
        if total_steps <= 0:
            return 100
        completed = min(instance.current_step_index, total_steps)
        return min(100, int(round((completed / total_steps) * 100)))

    def _publish_progress(self, instance: WorkflowInstance) -> None:
        instance.progress = self._progress(instance, len(self._resolve_workflow(instance.workflow_id).steps))
        self._store_instance(instance)
        self._publish(
            WorkflowProgressEvent(
                source="workflow-runtime",
                workflow_id=str(instance.workflow_id),
                instance_id=str(instance.instance_id),
                progress=instance.progress,
                payload={"progress": instance.progress},
            )
        )

    def _set_variable(self, instance: WorkflowInstance, variable: WorkflowVariable) -> None:
        instance.context.runtime_variables[variable.name] = variable.value
        self._store_instance(instance)
        self._sync_state(instance)

    def _condition_matches(
        self,
        condition: WorkflowCondition,
        instance: WorkflowInstance,
        *,
        event: BaseEvent | None = None,
    ) -> bool:
        window = self.perception_engine.get_window()
        clipboard = self.perception_engine.get_clipboard()
        system = self.perception_engine.get_system()
        task_status = None
        if condition.task_id is not None:
            task = self.task_manager.get_task(condition.task_id)
            task_status = None if task is None else task.status.value
        event_name = None if event is None else event.event_type
        return self._condition_evaluator.matches(
            condition,
            window=window,
            clipboard_text=clipboard.text,
            task_status=task_status,
            system_state=system,
            event_name=event_name,
        )

    def _arm_condition_waiter(self, instance: WorkflowInstance, step: WorkflowStep) -> None:
        condition = self._resolve_condition(step)
        if condition is None:
            return
        handle = self._waiters.get(instance.instance_id)
        if handle is None:
            return

        def on_event(event: BaseEvent) -> None:
            if self._condition_matches(condition, instance, event=event):
                handle.event.set()

        for event_name in self._condition_evaluator.observed_events(condition):
            subscription_id = self.event_bus.subscribe(event_name, on_event)
            handle.subscription_ids.append((event_name, subscription_id))

    def _publish_state_waiting(self, instance: WorkflowInstance) -> None:
        instance.status = WorkflowStatus.WAITING
        self._store_instance(instance)
        self._sync_state(instance)

    def _cancel_waiter(self, instance_id: UUID) -> None:
        handle = self._waiters.pop(instance_id, None)
        if handle is None:
            return
        for event_name, subscription_id in handle.subscription_ids:
            self.event_bus.unsubscribe(event_name, subscription_id)
        handle.event.set()

    def _resolve_condition(self, step: WorkflowStep) -> WorkflowCondition | None:
        condition = step.condition
        if condition is not None:
            return condition
        raw = step.parameters.get("condition")
        if isinstance(raw, WorkflowCondition):
            return raw
        if isinstance(raw, dict):
            return WorkflowCondition(**raw)
        return None

    def _resolve_command(self, command: Any) -> DesktopCommand:
        if isinstance(command, DesktopCommand):
            return command
        if isinstance(command, dict):
            command_name = command.get("command_name")
            from ai_hub_agent.app.desktop import commands as desktop_commands

            for value in desktop_commands.__dict__.values():
                if getattr(value, "__name__", None) == command_name:
                    return value(**command)
            raise ValueError(f"unsupported desktop command: {command_name}")
        raise TypeError("command must be a desktop command or mapping")

    def _build_event(self, payload: dict[str, Any]) -> BaseEvent:
        event_type = self._require_value(payload, "event_type")
        source = payload.get("source", "workflow-runtime")
        return BaseEvent(
            source=source,
            event_type=event_type,
            payload=payload.get("payload", {}),
        )

    def _resolve_workflow(self, workflow: Workflow | UUID) -> Workflow:
        if isinstance(workflow, Workflow):
            return self.workflow_repository.add(workflow)
        stored = self.workflow_repository.get(workflow)
        if stored is None:
            raise KeyError(f"workflow '{workflow}' is not registered")
        return stored

    def _create_instance(self, workflow: Workflow, *, input_data: dict[str, Any]) -> WorkflowInstance:
        runtime_variables = {variable.name: variable.value for variable in workflow.variables}
        context = WorkflowContext(
            input=input_data,
            runtime_variables=runtime_variables,
            metadata=workflow.metadata.metadata.copy(),
        )
        instance = WorkflowInstance(
            workflow_id=workflow.workflow_id,
            workflow_name=workflow.name,
            context=context,
            metadata=workflow.metadata.metadata.copy(),
        )
        instance.history = WorkflowHistory(
            workflow_id=workflow.workflow_id,
            instance_id=instance.instance_id,
        )
        instance.statistics.steps_total = len(workflow.steps)
        instance.status = WorkflowStatus.CREATED
        return instance

    def _sync_state(self, instance: WorkflowInstance) -> None:
        self.state_manager.update(
            current_workflow={
                "workflow_id": str(instance.workflow_id),
                "instance_id": str(instance.instance_id),
                "workflow_name": instance.workflow_name,
                "status": instance.status.value,
                "current_step_index": instance.current_step_index,
                "progress": instance.progress,
                "error": instance.error,
            }
        )

    def _store_instance(self, instance: WorkflowInstance) -> WorkflowInstance:
        instance.updated_at = utcnow()
        stored = self.instance_repository.update(instance)
        return stored

    def _refresh_instance(self, instance: WorkflowInstance) -> WorkflowInstance:
        stored = self.instance_repository.get(instance.instance_id)
        if stored is None:
            raise KeyError(f"workflow instance '{instance.instance_id}' is not registered")
        return stored

    def _append_history(self, instance: WorkflowInstance, entry: WorkflowHistoryEntry) -> None:
        current = self._refresh_instance(instance)
        current.context.execution_history.append(entry)
        current.history.entries.append(entry)
        self._store_instance(current)
        instance.context.execution_history = current.context.execution_history
        instance.history = current.history

    def _update_history_entry(self, instance: WorkflowInstance, entry: WorkflowHistoryEntry) -> None:
        current = self._refresh_instance(instance)
        for target in (current.context.execution_history, current.history.entries):
            for index, existing in enumerate(target):
                if existing.step_id == entry.step_id and existing.started_at == entry.started_at:
                    target[index] = entry
                    break
        self._store_instance(current)
        instance.context.execution_history = current.context.execution_history
        instance.history = current.history

    def _publish(self, event: BaseEvent) -> None:
        self.event_bus.publish_sync(event)

    def _register_events(self) -> None:
        for event_name in (
            "WORKFLOW_CREATED",
            "WORKFLOW_STARTED",
            "WORKFLOW_PAUSED",
            "WORKFLOW_RESUMED",
            "WORKFLOW_COMPLETED",
            "WORKFLOW_FAILED",
            "WORKFLOW_CANCELLED",
            "WORKFLOW_TIMEOUT",
            "WORKFLOW_STEP_STARTED",
            "WORKFLOW_STEP_COMPLETED",
            "WORKFLOW_STEP_FAILED",
            "WORKFLOW_WAITING",
            "WORKFLOW_PROGRESS",
        ):
            self.event_bus.register_event(event_name)

    def _to_result(self, instance: WorkflowInstance) -> WorkflowResult:
        workflow = self._resolve_workflow(instance.workflow_id)
        return WorkflowResult(
            instance_id=instance.instance_id,
            workflow_id=instance.workflow_id,
            workflow_name=workflow.name,
            status=instance.status,
            context=instance.context,
            history=instance.history or WorkflowHistory(
                workflow_id=instance.workflow_id,
                instance_id=instance.instance_id,
                entries=list(instance.context.execution_history),
            ),
            statistics=instance.statistics,
            started_at=instance.started_at,
            finished_at=instance.finished_at,
            duration_ms=instance.statistics.duration_ms,
            error=instance.error,
        )

    def _require_instance(self, instance_id: UUID) -> WorkflowInstance:
        instance = self.instance_repository.get(instance_id)
        if instance is None:
            raise KeyError(f"workflow instance '{instance_id}' is not registered")
        return instance

    def _duration(self, started_at: datetime | None, finished_at: datetime) -> float:
        if started_at is None:
            return 0.0
        return round((finished_at - started_at).total_seconds() * 1000, 2)

    def _is_terminal(self, status: WorkflowStatus) -> bool:
        return status in {
            WorkflowStatus.COMPLETED,
            WorkflowStatus.FAILED,
            WorkflowStatus.CANCELLED,
            WorkflowStatus.TIMEOUT,
        }

    def _require_value(self, payload: dict[str, Any], key: str) -> Any:
        if key not in payload:
            raise KeyError(f"workflow step parameter '{key}' is required")
        return payload[key]

    def providers_for_capability(self, capability_name: str) -> list[Any]:
        if self.provider_manager is None:
            return []
        return self.provider_manager.capability_lookup(capability_name)


class _WorkflowWaiting(Exception):
    pass


class _WorkflowCancelled(Exception):
    pass


class _WorkflowTimedOut(Exception):
    pass
