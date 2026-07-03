from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from ai_hub_agent.app.dependencies import get_db_session
from ai_hub_agent.app.schemas.health import HealthResponse

router = APIRouter(tags=["Health"])


@router.get("/health", response_model=HealthResponse)
def health(session: Session = Depends(get_db_session)) -> HealthResponse:
    session.execute(text("SELECT 1"))
    return HealthResponse(status="healthy", database="ok")

