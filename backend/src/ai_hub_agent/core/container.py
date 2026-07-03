from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from ai_hub_agent.core.settings import Settings
from ai_hub_agent.db.session import create_engine_from_settings, create_session_factory


@dataclass(slots=True)
class ApplicationContainer:
    settings: Settings
    engine: Engine
    session_factory: sessionmaker[Session]


def build_container(settings: Settings) -> ApplicationContainer:
    engine = create_engine_from_settings(settings)
    session_factory = create_session_factory(engine)
    return ApplicationContainer(
        settings=settings,
        engine=engine,
        session_factory=session_factory,
    )

