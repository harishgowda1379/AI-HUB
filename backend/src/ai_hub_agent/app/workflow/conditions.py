from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from ai_hub_agent.app.perception.models import SystemSnapshot, WindowSnapshot
from ai_hub_agent.app.workflow.models import WorkflowCondition, WorkflowConditionType


@dataclass(slots=True)
class WorkflowConditionEvaluator:
    def matches(
        self,
        condition: WorkflowCondition,
        *,
        window: WindowSnapshot | None = None,
        clipboard_text: str = "",
        task_status: str | None = None,
        system_state: SystemSnapshot | None = None,
        event_name: str | None = None,
    ) -> bool:
        if condition.condition_type == WorkflowConditionType.EVENT:
            return condition.event_name == event_name
        if condition.condition_type == WorkflowConditionType.WINDOW:
            if window is None:
                return False
            if condition.window_title and condition.window_title.lower() not in (window.title or "").lower():
                return False
            return True
        if condition.condition_type == WorkflowConditionType.CLIPBOARD:
            return condition.clipboard_contains in clipboard_text
        if condition.condition_type == WorkflowConditionType.TASK:
            if condition.task_status is not None and condition.task_status != task_status:
                return False
            return True
        if condition.condition_type == WorkflowConditionType.SYSTEM_STATE:
            if system_state is None:
                return False
            key = condition.system_key
            if key is None:
                return True
            return getattr(system_state, key, None) == condition.expected_value
        return True

    def observed_events(self, condition: WorkflowCondition) -> list[str]:
        if condition.condition_type == WorkflowConditionType.EVENT and condition.event_name:
            return [condition.event_name]
        if condition.condition_type == WorkflowConditionType.WINDOW:
            return ["WINDOW_CHANGED"]
        if condition.condition_type == WorkflowConditionType.CLIPBOARD:
            return ["CLIPBOARD_CHANGED"]
        if condition.condition_type == WorkflowConditionType.TASK:
            return [
                "TASK_CREATED",
                "TASK_UPDATED",
                "TASK_STARTED",
                "TASK_PAUSED",
                "TASK_RESUMED",
                "TASK_COMPLETED",
                "TASK_FAILED",
                "TASK_CANCELLED",
                "TASK_PROGRESS_UPDATED",
                "TASK_TIMEOUT",
                "TASK_RETRY",
                "TASK_REMOVED",
            ]
        if condition.condition_type == WorkflowConditionType.SYSTEM_STATE:
            return ["SYSTEM_UPDATED"]
        return []
