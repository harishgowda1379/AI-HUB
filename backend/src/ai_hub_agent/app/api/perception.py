from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query

from ai_hub_agent.app.dependencies import get_perception_engine
from ai_hub_agent.app.perception.engine import PerceptionEngine
from ai_hub_agent.app.perception.models import (
    ClipboardSnapshot,
    MouseSnapshot,
    ProcessSnapshot,
    ScreenRegion,
    ScreenshotMetadata,
    SystemSnapshot,
    WindowSnapshot,
)

router = APIRouter(tags=["Perception"])


@router.get("/system", response_model=SystemSnapshot)
def get_system(
    perception_engine: PerceptionEngine = Depends(get_perception_engine),
) -> SystemSnapshot:
    return perception_engine.get_system()


@router.get("/window", response_model=WindowSnapshot | None)
def get_window(
    perception_engine: PerceptionEngine = Depends(get_perception_engine),
) -> WindowSnapshot | None:
    return perception_engine.get_window()


@router.get("/clipboard", response_model=ClipboardSnapshot)
def get_clipboard(
    perception_engine: PerceptionEngine = Depends(get_perception_engine),
) -> ClipboardSnapshot:
    return perception_engine.get_clipboard()


@router.get("/mouse", response_model=MouseSnapshot)
def get_mouse(
    perception_engine: PerceptionEngine = Depends(get_perception_engine),
) -> MouseSnapshot:
    return perception_engine.get_mouse()


@router.get("/processes", response_model=ProcessSnapshot)
def get_processes(
    perception_engine: PerceptionEngine = Depends(get_perception_engine),
) -> ProcessSnapshot:
    return perception_engine.get_processes()


@router.get("/screenshot", response_model=ScreenshotMetadata)
def get_screenshot(
    perception_engine: PerceptionEngine = Depends(get_perception_engine),
    left: int | None = Query(default=None),
    top: int | None = Query(default=None),
    width: int | None = Query(default=None),
    height: int | None = Query(default=None),
) -> ScreenshotMetadata:
    if any(value is not None for value in (left, top, width, height)):
        if None in (left, top, width, height):
            raise HTTPException(
                status_code=400,
                detail="left, top, width, and height must all be provided together",
            )
        return perception_engine.capture_screenshot(
            region=ScreenRegion(
                left=left or 0,
                top=top or 0,
                width=width or 0,
                height=height or 0,
            )
        )
    return perception_engine.capture_screenshot()
