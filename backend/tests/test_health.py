"""/healthz against a real PostgreSQL (no mocks).

Start the database first: docker compose up -d
"""

from fastapi.testclient import TestClient

from app.main import app


def test_healthz_reports_db_ok() -> None:
    response = TestClient(app).get("/healthz")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "db": "ok"}
