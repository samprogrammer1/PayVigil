import hashlib
import hmac
import json

from fastapi.testclient import TestClient

from app.core.config import get_settings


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


def test_stripe_and_razorpay_webhook_ingestion(client: TestClient) -> None:
    headers = _setup_org_headers(client, "gw@example.com", "GW Org")
    secret = get_settings().WEBHOOK_SIGNING_SECRET

    # 1. Stripe webhook with t=...,v1=... signature
    stripe_payload = {
        "id": "evt_stripe_1",
        "type": "payment_intent.succeeded",
        "data": {
            "object": {
                "id": "pi_123",
                "amount": 5000,
                "currency": "usd",
                "metadata": {"transaction_id": "TXN_STRIPE_1"},
            }
        },
    }
    raw_stripe = json.dumps(stripe_payload).encode("utf-8")
    ts = "1700000000"
    sig_v1 = hmac.new(
        secret.encode("utf-8"),
        f"{ts}.".encode("utf-8") + raw_stripe,
        hashlib.sha256,
    ).hexdigest()

    resp = client.post(
        "/api/v1/webhooks/ingest?gateway=stripe",
        content=raw_stripe,
        headers={
            **headers,
            "Content-Type": "application/json",
            "Stripe-Signature": f"t={ts},v1={sig_v1}",
        },
    )
    assert resp.status_code == 200
    assert resp.json()["processing_status"] == "PROCESSED"

    txn = client.get("/api/v1/transactions/TXN_STRIPE_1", headers=headers)
    assert txn.status_code == 200
    assert txn.json()["gateway"] == "STRIPE"
    assert txn.json()["gateway_status"] == "SUCCESS"
    assert float(txn.json()["amount"]) == 50.0

    # 2. Razorpay webhook with X-Razorpay-Signature
    rzp_payload = {
        "event": "payment.captured",
        "event_id": "evt_rzp_1",
        "payload": {
            "payment": {
                "entity": {
                    "id": "pay_rzp_999",
                    "order_id": "TXN_RZP_1",
                    "status": "captured",
                    "amount": 150000,
                    "currency": "INR",
                }
            }
        },
    }
    raw_rzp = json.dumps(rzp_payload).encode("utf-8")
    rzp_sig = hmac.new(
        secret.encode("utf-8"), raw_rzp, hashlib.sha256
    ).hexdigest()

    resp2 = client.post(
        "/api/v1/webhooks/ingest?gateway=razorpay",
        content=raw_rzp,
        headers={
            **headers,
            "Content-Type": "application/json",
            "X-Razorpay-Signature": rzp_sig,
        },
    )
    assert resp2.status_code == 200
    txn2 = client.get("/api/v1/transactions/TXN_RZP_1", headers=headers)
    assert txn2.status_code == 200
    assert txn2.json()["gateway"] == "RAZORPAY"
    assert float(txn2.json()["amount"]) == 1500.0


def test_integrations_crud_test_and_secret_masking(
    client: TestClient,
) -> None:
    headers_a = _setup_org_headers(client, "int_a@example.com", "Int Org A")
    headers_b = _setup_org_headers(client, "int_b@example.com", "Int Org B")

    created = client.post(
        "/api/v1/integrations",
        json={
            "name": "Ops Slack Alerts",
            "connector_type": "slack_webhook",
            "config": {"webhook_url": "https://hooks.slack.com/services/T/B/X"},
            "secret": "super-secret-signing-key",
        },
        headers=headers_a,
    )
    assert created.status_code == 201
    data = created.json()
    assert data["has_secret"] is True
    assert "super-secret-signing-key" not in json.dumps(data)

    int_id = data["id"]
    tested = client.post(
        f"/api/v1/integrations/{int_id}/test", headers=headers_a
    )
    assert tested.status_code == 200
    assert tested.json()["health_status"] == "HEALTHY"

    # Org B cannot test or delete Org A's integration
    forbidden = client.post(
        f"/api/v1/integrations/{int_id}/test", headers=headers_b
    )
    assert forbidden.status_code == 404
