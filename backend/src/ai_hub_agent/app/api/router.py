from __future__ import annotations

from fastapi import APIRouter

from ai_hub_agent.app.api.health import router as health_router
from ai_hub_agent.app.api.perception import router as perception_router
from ai_hub_agent.app.api.providers import router as providers_router
from ai_hub_agent.app.api.validation import router as validation_router
from ai_hub_agent.app.api.workflow import router as workflow_router
from ai_hub_agent.app.websocket.router import router as websocket_router

api_router = APIRouter()
api_router.include_router(health_router)
api_router.include_router(perception_router)
api_router.include_router(providers_router)
api_router.include_router(validation_router)
api_router.include_router(workflow_router)
api_router.include_router(websocket_router)
