from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import Field

from ai_hub_agent.app.dependencies import get_workflow_runtime
from ai_hub_agent.app.models.base import AppModel
from ai_hub_agent.app.workflow.models import Workflow, WorkflowInstance
from ai_hub_agent.app.workflow.runtime import WorkflowRuntime


class WorkflowStartRequest(AppModel):
    workflow: Workflow
    input: dict[str, object] = Field(default_factory=dict)


class WorkflowControlRequest(AppModel):
    instance_id: UUID


class WorkflowMoveRequest(WorkflowControlRequest):
    step_index: int


router = APIRouter(prefix="/workflow", tags=["Workflow"])


@router.get("/status", response_model=WorkflowInstance)
def workflow_status(
    instance_id: UUID = Query(...),
    runtime: WorkflowRuntime = Depends(get_workflow_runtime),
) -> WorkflowInstance:
    try:
        return runtime.get_instance(instance_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="workflow instance not found") from exc


@router.post("/start", response_model=WorkflowInstance)
def workflow_start(
    request: WorkflowStartRequest,
    runtime: WorkflowRuntime = Depends(get_workflow_runtime),
) -> WorkflowInstance:
    runtime.register_workflow(request.workflow)
    return runtime.start(request.workflow.workflow_id, input_data=request.input)


@router.post("/pause", response_model=WorkflowInstance)
def workflow_pause(
    request: WorkflowControlRequest,
    runtime: WorkflowRuntime = Depends(get_workflow_runtime),
) -> WorkflowInstance:
    try:
        return runtime.pause(request.instance_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="workflow instance not found") from exc


@router.post("/resume", response_model=WorkflowInstance)
def workflow_resume(
    request: WorkflowControlRequest,
    runtime: WorkflowRuntime = Depends(get_workflow_runtime),
) -> WorkflowInstance:
    try:
        return runtime.resume(request.instance_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="workflow instance not found") from exc


@router.post("/cancel", response_model=WorkflowInstance)
def workflow_cancel(
    request: WorkflowControlRequest,
    runtime: WorkflowRuntime = Depends(get_workflow_runtime),
) -> WorkflowInstance:
    try:
        return runtime.cancel(request.instance_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="workflow instance not found") from exc
