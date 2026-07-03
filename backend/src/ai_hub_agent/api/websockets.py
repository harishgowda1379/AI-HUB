from __future__ import annotations

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from loguru import logger

router = APIRouter(tags=["WebSockets"])


@router.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket) -> None:
    await websocket.accept()
    await websocket.send_json({"type": "connected", "service": "ai-hub-agent"})

    try:
        while True:
            message = await websocket.receive_text()
            await websocket.send_json(
                {"type": "message", "payload": message, "status": "received"}
            )
    except WebSocketDisconnect:
        logger.info("WebSocket disconnected")

