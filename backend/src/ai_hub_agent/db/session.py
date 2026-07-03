from __future__ import annotations

from pathlib import Path

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker

from ai_hub_agent.core.settings import Settings


def create_engine_from_settings(settings: Settings) -> Engine:
    if settings.database_url.startswith("sqlite:///") and ":memory:" not in settings.database_url:
        database_path = settings.database_url.removeprefix("sqlite:///")
        Path(database_path).expanduser().resolve().parent.mkdir(parents=True, exist_ok=True)

    connect_args = {}
    if settings.database_url.startswith("sqlite"):
        connect_args["check_same_thread"] = False

    return create_engine(
        settings.database_url,
        connect_args=connect_args,
        pool_pre_ping=True,
    )


def create_session_factory(engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(
        bind=engine,
        autoflush=False,
        autocommit=False,
        expire_on_commit=False,
    )
