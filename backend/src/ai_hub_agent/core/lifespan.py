from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from loguru import logger
from sqlalchemy import text


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Application startup")
    container = app.state.container
    try:
        with container.engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        logger.info("Database connection verified")
        yield
    finally:
        container.engine.dispose()
        logger.info("Database engine disposed")
        logger.info("Application shutdown")
