from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from sqlalchemy import text

from ai_hub_agent.app.core.logging import logger


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Application startup")
    container = app.state.container
    try:
        with container.engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        container.state_manager.update(
            application_status="running",
            system_health={"database": "ok"},
        )
        container.perception_manager.start_all()
        logger.info("Perception sensors started")
        logger.info("Database connection verified")
        yield
    finally:
        container.workflow_runtime.shutdown()
        container.perception_manager.stop_all()
        logger.info("Perception sensors stopped")
        container.state_manager.update(application_status="stopped")
        container.engine.dispose()
        logger.info("Database engine disposed")
        logger.info("Application shutdown")
