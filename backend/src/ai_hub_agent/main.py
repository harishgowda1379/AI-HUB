from __future__ import annotations

import uvicorn

from ai_hub_agent.app.factory import create_app
from ai_hub_agent.app.core.settings import Settings
from ai_hub_agent.app.dependencies import get_settings


app = create_app()


def main() -> None:
    settings: Settings = get_settings()
    uvicorn.run(
        "ai_hub_agent.main:app",
        host=settings.host,
        port=settings.port,
        reload=settings.reload,
        log_config=None,
    )


if __name__ == "__main__":
    main()
