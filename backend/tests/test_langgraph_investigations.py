from fastapi.testclient import TestClient
from qdrant_client import QdrantClient

from app.ai.rag.vector_store import QdrantVectorStore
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


def test_langgraph_investigation_evidence_and_human_review(
    client: TestClient, monkeypatch
) -> None:
    in_memory_qdrant = QdrantVectorStore(client=QdrantClient(":memory:"))
    monkeypatch.setattr(rag_service, "get_vector_store", lambda: in_memory_qdrant)

    headers = _setup_org_headers(client, "lg_a@example.com", "LG Org A")

    # 1. Seed a mismatched transaction TXN1001
    client.post(
        "/api/v1/transactions",
        json={
            "transaction_id": "TXN1001",
            "gateway": "PAYU",
            "gateway_status": "SUCCESS",
            "internal_status": "PENDING",
            "amount": "1500.00",
            "currency": "INR",
        },
        headers=headers,
    )

    # 2. Seed a runbook in Qdrant
    client.post(
        "/api/v1/documents/upload",
        data={"document_type": "payment_runbook"},
        files={
            "file": (
                "payu-mismatch.md",
                b"If TXN shows SUCCESS in PayU but PENDING internally, verify webhook delivery.",
                "text/markdown",
            )
        },
        headers=headers,
    )

    # 3. Trigger LangGraph investigation
    inv = client.post(
        "/api/v1/ai/investigations",
        json={
            "query": "Why is TXN1001 showing SUCCESS in PayU but PENDING internally?"
        },
        headers=headers,
    )
    assert inv.status_code == 201
    data = inv.json()
    assert data["external_transaction_id"] == "TXN1001"
    assert data["status"] == "PENDING_REVIEW"
    assert data["evidence_json"]["transaction"]["gateway_status"] == "SUCCESS"
    assert data["evidence_json"]["transaction"]["internal_status"] == "PENDING"
    assert len(data["confirmed_facts_json"]) >= 2
    assert len(data["hypotheses_json"]) >= 1
    assert len(data["sources_json"]) >= 1

    # 4. Human review approval
    inv_id = data["id"]
    reviewed = client.post(
        f"/api/v1/ai/investigations/{inv_id}/review",
        json={
            "decision": "APPROVED",
            "review_notes": "Confirmed missing webhook; replaying event.",
        },
        headers=headers,
    )
    assert reviewed.status_code == 200
    assert reviewed.json()["status"] == "APPROVED"
    assert (
        reviewed.json()["review_notes"]
        == "Confirmed missing webhook; replaying event."
    )


def test_langgraph_reports_insufficient_evidence_and_enforces_isolation(
    client: TestClient, monkeypatch
) -> None:
    in_memory_qdrant = QdrantVectorStore(client=QdrantClient(":memory:"))
    monkeypatch.setattr(rag_service, "get_vector_store", lambda: in_memory_qdrant)

    headers_a = _setup_org_headers(client, "lg_iso_a@example.com", "LG Iso A")
    headers_b = _setup_org_headers(client, "lg_iso_b@example.com", "LG Iso B")

    inv = client.post(
        "/api/v1/ai/investigations",
        json={"query": "Why did TXN_MISSING fail?"},
        headers=headers_a,
    )
    assert inv.status_code == 201
    data = inv.json()
    assert "Insufficient evidence" in data["summary"]
    assert data["evidence_json"]["transaction"] is None

    # Org B cannot read Org A's investigation
    inv_id = data["id"]
    forbidden = client.get(
        f"/api/v1/ai/investigations/{inv_id}", headers=headers_b
    )
    assert forbidden.status_code == 404
