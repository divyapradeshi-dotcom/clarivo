from fastapi.testclient import TestClient

from app.main import app


def test_app_startup(client: TestClient) -> None:
    """FastAPI application initializes with expected metadata."""
    assert app.title == "Clarivo"
    assert client.app.title == "Clarivo"


def test_health_endpoint(client: TestClient) -> None:
    """GET /health returns healthy status and connected databases."""
    response = client.get("/health")
    assert response.status_code == 200

    data = response.json()
    assert data["status"] == "healthy"
    assert data["database"] == "connected"
    assert data["application"] == "Clarivo"
    assert data["connections"] == {
        "business_db": "connected",
        "app_db": "connected",
    }
