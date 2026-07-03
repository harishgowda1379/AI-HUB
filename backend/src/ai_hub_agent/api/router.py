from __future__ import annotations

from fastapi import APIRouter

from ai_hub_agent.api.health import router as health_router
from ai_hub_agent.api.websockets import router as websocket_router

api_router = APIRouter()
api_router.include_router(health_router)
api_router.include_router(websocket_router)

