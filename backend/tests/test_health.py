from fastapi.testclient import TestClient

from app.core.config import Settings


def test_health_endpoint_returns_ok(client: TestClient) -> None:
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["service"] == "PayMind AI"
    assert data["version"] == "0.1.0"
    assert data["deployment_mode"] in ("self_hosted", "saas")


def test_readiness_endpoint_ready_when_all_dependencies_up(
    client: TestClient, monkeypatch
) -> None:
    monkeypatch.setattr(
        "app.api.v1.health.check_database_health", lambda: (True, None)
    )
    monkeypatch.setattr(
        "app.api.v1.health.check_redis_health", lambda: (True, None)
    )
    monkeypatch.setattr(
        "app.api.v1.health.check_qdrant_health", lambda: (True, None)
    )

    response = client.get("/api/v1/ready")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ready"
    assert data["dependencies"]["postgres"] == {"status": "up", "error": None}
    assert data["dependencies"]["redis"] == {"status": "up", "error": None}
    assert data["dependencies"]["qdrant"] == {"status": "up", "error": None}


def test_readiness_endpoint_degraded_when_dependency_down(
    client: TestClient, monkeypatch
) -> None:
    monkeypatch.setattr(
        "app.api.v1.health.check_database_health", lambda: (True, None)
    )
    monkeypatch.setattr(
        "app.api.v1.health.check_redis_health",
        lambda: (False, "Connection refused"),
    )
    monkeypatch.setattr(
        "app.api.v1.health.check_qdrant_health", lambda: (True, None)
    )

    response = client.get("/api/v1/ready")
    assert response.status_code == 503
    data = response.json()
    assert data["status"] == "degraded"
    assert data["dependencies"]["postgres"]["status"] == "up"
    assert data["dependencies"]["redis"] == {
        "status": "down",
        "error": "Connection refused",
    }
    assert data["dependencies"]["qdrant"]["status"] == "up"


def test_settings_builds_and_overrides_connection_urls() -> None:
    default_settings = Settings(
        POSTGRES_USER="u",
        POSTGRES_PASSWORD="p",
        POSTGRES_HOST="db",
        POSTGRES_PORT=5433,
        POSTGRES_DB="paymind_test",
        REDIS_HOST="cache",
        REDIS_PORT=6380,
        REDIS_DB=2,
        QDRANT_HOST="vec",
        QDRANT_PORT=6334,
    )
    assert (
        default_settings.sqlalchemy_database_uri
        == "postgresql+psycopg2://u:p@db:5433/paymind_test"
    )
    assert default_settings.redis_connection_url == "redis://cache:6380/2"
    assert default_settings.qdrant_base_url == "http://vec:6334"

    override_settings = Settings(
        DATABASE_URL="postgresql+psycopg2://custom:pass@host:5432/db",
        REDIS_URL="redis://:secret@redis.internal:6379/1",
        QDRANT_URL="https://qdrant.internal:6333/",
    )
    assert (
        override_settings.sqlalchemy_database_uri
        == "postgresql+psycopg2://custom:pass@host:5432/db"
    )
    assert (
        override_settings.redis_connection_url
        == "redis://:secret@redis.internal:6379/1"
    )
    assert override_settings.qdrant_base_url == "https://qdrant.internal:6333"
