from __future__ import annotations

from fastapi.testclient import TestClient

from ai_hub_agent.main import create_app


def test_health_endpoint_returns_healthy_status() -> None:
    app = create_app()
    with TestClient(app) as client:
        response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "healthy", "database": "ok"}

