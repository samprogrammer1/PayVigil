import json

from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.integrations.simulated_gateway import SimulatedGatewayAdapter


def _setup_org_headers(
    client: TestClient, email: str, org_name: str
) -> tuple[dict[str, str], str]:
    client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "StrongPass123!", "full_name": email},
    )
    login = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "StrongPass123!"},
    )
    token = login.json()["access_token"]
    auth = {"Authorization": f"Bearer {token}"}
    org = client.post(
        "/api/v1/organizations", json={"name": org_name}, headers=auth
    )
    org_id = org.json()["id"]
    return {**auth, "X-Organization-Id": org_id}, org_id


def test_transaction_creation_and_mismatch_detection(
    client: TestClient,
) -> None:
    headers, _ = _setup_org_headers(client, "pay_a@example.com", "PayOrg A")

    # Create a mismatched transaction (PAYU=SUCCESS, internal=PENDING)
    resp = client.post(
        "/api/v1/transactions",
        json={
            "transaction_id": "TXN1001",
            "gateway": "PAYU",
            "gateway_reference": "PAYU_999",
            "gateway_status": "SUCCESS",
            "internal_status": "PENDING",
            "amount": "1500.00",
            "currency": "INR",
        },
        headers=headers,
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["external_transaction_id"] == "TXN1001"
    assert data["has_status_mismatch"] is True

    # Create a consistent transaction
    resp2 = client.post(
        "/api/v1/transactions",
        json={
            "transaction_id": "TXN1002",
            "gateway": "PAYU",
            "gateway_status": "SUCCESS",
            "internal_status": "SUCCESS",
            "amount": "500.00",
            "currency": "INR",
        },
        headers=headers,
    )
    assert resp2.status_code == 201
    assert resp2.json()["has_status_mismatch"] is False

    # Filter mismatch_only=true returns only TXN1001
    listed = client.get(
        "/api/v1/transactions?mismatch_only=true", headers=headers
    )
    assert listed.status_code == 200
    assert listed.json()["total"] == 1
    assert listed.json()["items"][0]["external_transaction_id"] == "TXN1001"


def test_idempotent_payment_events_and_webhook_deduplication(
    client: TestClient,
) -> None:
    headers, _ = _setup_org_headers(client, "pay_b@example.com", "PayOrg B")
    settings = get_settings()
    adapter = SimulatedGatewayAdapter()

    # Create pending transaction
    client.post(
        "/api/v1/transactions",
        json={
            "transaction_id": "TXN2001",
            "gateway": "SIMULATED",
            "gateway_status": "PENDING",
            "internal_status": "PENDING",
            "amount": "250.00",
            "currency": "USD",
        },
        headers=headers,
    )

    # Record same payment event twice -> idempotent
    ev1 = client.post(
        "/api/v1/transactions/events",
        json={
            "event_id": "evt_manual_1",
            "transaction_id": "TXN2001",
            "event_type": "payment.initiated",
            "gateway": "SIMULATED",
        },
        headers=headers,
    )
    ev2 = client.post(
        "/api/v1/transactions/events",
        json={
            "event_id": "evt_manual_1",
            "transaction_id": "TXN2001",
            "event_type": "payment.initiated",
            "gateway": "SIMULATED",
        },
        headers=headers,
    )
    assert ev1.status_code == 201
    assert ev2.status_code == 201
    assert ev1.json()["id"] == ev2.json()["id"]

    # Send valid signed webhook
    webhook_payload = {
        "event_id": "wh_evt_100",
        "event_type": "payment.succeeded",
        "gateway": "SIMULATED",
        "transaction_id": "TXN2001",
        "gateway_status": "SUCCESS",
        "gateway_reference": "SIM_REF_100",
    }
    raw_body, sig = adapter.build_signed_payload(
        webhook_payload, settings.WEBHOOK_SIGNING_SECRET
    )

    wh1 = client.post(
        "/api/v1/webhooks/ingest",
        content=raw_body,
        headers={
            **headers,
            "Content-Type": "application/json",
            "X-Webhook-Signature": sig,
        },
    )
    assert wh1.status_code == 200
    assert wh1.json()["processing_status"] == "PROCESSED"
    assert wh1.json()["duplicate"] is False

    # Send duplicate webhook -> detected, no duplicate event created
    wh2 = client.post(
        "/api/v1/webhooks/ingest",
        content=raw_body,
        headers={
            **headers,
            "Content-Type": "application/json",
            "X-Webhook-Signature": sig,
        },
    )
    assert wh2.status_code == 200
    assert wh2.json()["processing_status"] == "DUPLICATE"
    assert wh2.json()["duplicate"] is True

    # Transaction detail reflects updated gateway_status & 2 events (1 manual + 1 webhook)
    detail = client.get("/api/v1/transactions/TXN2001", headers=headers)
    assert detail.status_code == 200
    assert detail.json()["gateway_status"] == "SUCCESS"
    assert detail.json()["has_status_mismatch"] is True
    assert len(detail.json()["events"]) == 2
    assert len(detail.json()["webhook_deliveries"]) == 2


def test_invalid_webhook_signature_is_rejected(client: TestClient) -> None:
    headers, _ = _setup_org_headers(client, "pay_c@example.com", "PayOrg C")

    bad_payload = json.dumps(
        {
            "event_id": "wh_bad_sig",
            "event_type": "payment.succeeded",
            "gateway": "SIMULATED",
            "transaction_id": "TXN9999",
            "gateway_status": "SUCCESS",
        }
    ).encode("utf-8")

    resp = client.post(
        "/api/v1/webhooks/ingest",
        content=bad_payload,
        headers={
            **headers,
            "Content-Type": "application/json",
            "X-Webhook-Signature": "invalid-signature",
        },
    )
    assert resp.status_code == 401

    events = client.get("/api/v1/webhooks/events", headers=headers)
    assert events.status_code == 200
    assert events.json()[0]["processing_status"] == "REJECTED"
    assert events.json()[0]["signature_valid"] is False


def test_simulate_webhook_and_tenant_isolation(client: TestClient) -> None:
    headers_a, _ = _setup_org_headers(client, "iso_a@example.com", "Iso Org A")
    headers_b, _ = _setup_org_headers(client, "iso_b@example.com", "Iso Org B")

    sim = client.post(
        "/api/v1/webhooks/simulate",
        json={
            "transaction_id": "TXN_SIM_1",
            "gateway": "SIMULATED",
            "gateway_status": "FAILED",
            "amount": "999.00",
            "currency": "INR",
        },
        headers=headers_a,
    )
    assert sim.status_code == 200
    assert sim.json()["processing_status"] == "PROCESSED"

    # Org B cannot read Org A's transaction or webhook events
    b_txn = client.get("/api/v1/transactions/TXN_SIM_1", headers=headers_b)
    assert b_txn.status_code == 404

    b_webhooks = client.get("/api/v1/webhooks/events", headers=headers_b)
    assert b_webhooks.status_code == 200
    assert b_webhooks.json() == []
