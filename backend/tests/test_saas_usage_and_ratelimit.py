from fastapi.testclient import TestClient
from qdrant_client import QdrantClient

from app.ai.rag.vector_store import QdrantVectorStore
from app.core.config import Settings
from app.core.rate_limit import get_memory_limiter
from app.services import rag_service


def _setup_org_headers(
    client: TestClient, email: str, org_name: str
) -> dict[str, str]:
    client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "StrongPass123!", "full_name": email},
    )
    token = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "StrongPass123!"},
    ).json()["access_token"]
    auth = {"Authorization": f"Bearer {token}"}
    org_id = client.post(
        "/api/v1/organizations", json={"name": org_name}, headers=auth
    ).json()["id"]
    return {**auth, "X-Organization-Id": org_id}


def test_tenant_usage_metering_for_ai_investigations(
    client: TestClient, monkeypatch
) -> None:
    in_memory_qdrant = QdrantVectorStore(client=QdrantClient(":memory:"))
    monkeypatch.setattr(rag_service, "get_vector_store", lambda: in_memory_qdrant)

    headers_a = _setup_org_headers(client, "usage_a@example.com", "Usage Org A")
    headers_b = _setup_org_headers(client, "usage_b@example.com", "Usage Org B")

    inv = client.post(
        "/api/v1/ai/investigations",
        json={"query": "Check TXN_USAGE_1"},
        headers=headers_a,
    )
    assert inv.status_code == 201

    usage_a = client.get("/api/v1/usage", headers=headers_a)
    assert usage_a.status_code == 200
    assert usage_a.json()["total_events"] == 1
    assert usage_a.json()["by_event_type"]["ai_investigation"] == 1

    # Org B has 0 usage events (tenant isolated)
    usage_b = client.get("/api/v1/usage", headers=headers_b)
    assert usage_b.status_code == 200
    assert usage_b.json()["total_events"] == 0


def test_saas_rate_limit_middleware_enforces_quota(
    client: TestClient, monkeypatch
) -> None:
    get_memory_limiter()._buckets.clear()
    saas_settings = Settings(
        DEPLOYMENT_MODE="saas",
        RATE_LIMIT_ENABLED=True,
        RATE_LIMIT_REQUESTS_PER_MINUTE=2,
    )
    monkeypatch.setattr("app.core.rate_limit.get_settings", lambda: saas_settings)

    headers = {"X-Organization-Id": "org-rate-limit-test"}
    r1 = client.get("/api/v1/auth/nonexistent", headers=headers)
    r2 = client.get("/api/v1/auth/nonexistent", headers=headers)
    r3 = client.get("/api/v1/auth/nonexistent", headers=headers)

    assert r1.status_code != 429
    assert r2.status_code != 429
    assert r3.status_code == 429
    assert r3.json()["detail"] == "Rate limit exceeded. Please retry later."
