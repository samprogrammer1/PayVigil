from decimal import Decimal

from fastapi.testclient import TestClient


def _setup_user_and_org(
    client: TestClient, email: str, org_name: str
) -> tuple[dict[str, str], str]:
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
    return {**auth, "X-Organization-Id": org_id}, org_id


def test_deterministic_reconciliation_and_exception_review(
    client: TestClient,
) -> None:
    headers, _ = _setup_user_and_org(
        client, "fin_owner@example.com", "Finance Org"
    )

    # Seed 3 internal SUCCESS transactions:
    # TXN_MATCH (1000.00), TXN_MISMATCH (500.00), TXN_MISSING_SETTLE (200.00)
    for txn_id, amt in [
        ("TXN_MATCH", "1000.00"),
        ("TXN_MISMATCH", "500.00"),
        ("TXN_MISSING_SETTLE", "200.00"),
    ]:
        resp = client.post(
            "/api/v1/transactions",
            json={
                "transaction_id": txn_id,
                "gateway": "PAYU",
                "gateway_status": "SUCCESS",
                "internal_status": "SUCCESS",
                "amount": amt,
                "currency": "INR",
            },
            headers=headers,
        )
        assert resp.status_code == 201

    csv_content = (
        "transaction_id,gateway,amount,currency,status,gateway_reference\n"
        "TXN_MATCH,PAYU,1000.00,INR,SETTLED,REF1\n"
        "TXN_MISMATCH,PAYU,490.00,INR,SETTLED,REF2\n"
        "TXN_DUP,PAYU,100.00,INR,SETTLED,REF3\n"
        "TXN_DUP,PAYU,100.00,INR,SETTLED,REF3\n"
        "TXN_EXTRA,PAYU,50.00,INR,SETTLED,REF4\n"
    ).encode("utf-8")

    upload = client.post(
        "/api/v1/reconciliation/upload",
        files={"file": ("payu_settlement.csv", csv_content, "text/csv")},
        headers=headers,
    )
    assert upload.status_code == 201
    run = upload.json()
    assert run["status"] == "COMPLETED_WITH_EXCEPTIONS"
    assert run["total_settlement_rows"] == 5
    assert run["matched_count"] == 1
    assert run["exception_count"] == 5
    assert Decimal(run["total_internal_amount"]) == Decimal("1700.0000")
    assert Decimal(run["total_settlement_amount"]) == Decimal("1740.0000")

    classifications = [i["classification"] for i in run["items"]]
    assert classifications.count("MATCHED") == 1
    assert classifications.count("AMOUNT_MISMATCH") == 1
    assert classifications.count("DUPLICATE_SETTLEMENT") == 2
    assert classifications.count("MISSING_IN_INTERNAL") == 1
    assert classifications.count("MISSING_SETTLEMENT") == 1

    # List exceptions and resolve the amount mismatch
    run_id = run["id"]
    exceptions = client.get(
        f"/api/v1/reconciliation/{run_id}/exceptions", headers=headers
    )
    assert exceptions.status_code == 200
    assert len(exceptions.json()) == 5

    mismatch_item = next(
        i
        for i in exceptions.json()
        if i["classification"] == "AMOUNT_MISMATCH"
    )
    assert Decimal(mismatch_item["discrepancy_amount"]) == Decimal("-10.0000")

    reviewed = client.post(
        f"/api/v1/reconciliation/{run_id}/exceptions/{mismatch_item['id']}/review",
        json={"review_status": "RESOLVED", "notes": "Gateway fee deducted."},
        headers=headers,
    )
    assert reviewed.status_code == 200
    assert reviewed.json()["review_status"] == "RESOLVED"


def test_invalid_csv_rows_are_reported(client: TestClient) -> None:
    headers, _ = _setup_user_and_org(
        client, "fin_csv@example.com", "CSV Err Org"
    )

    bad_csv = (
        "transaction_id,gateway,amount,currency,status\n"
        "TXN_BAD,PAYU,not-a-number,INR,SETTLED\n"
        "TXN_NEG,PAYU,-10.00,INR,SETTLED\n"
    ).encode("utf-8")

    resp = client.post(
        "/api/v1/reconciliation/upload",
        files={"file": ("bad.csv", bad_csv, "text/csv")},
        headers=headers,
    )
    assert resp.status_code == 400
    assert len(resp.json()["detail"]["row_errors"]) == 2


def test_reconciliation_rbac_and_tenant_isolation(client: TestClient) -> None:
    owner_headers, org_a_id = _setup_user_and_org(
        client, "fin_iso_a@example.com", "Fin Iso A"
    )
    headers_b, _ = _setup_user_and_org(
        client, "fin_iso_b@example.com", "Fin Iso B"
    )

    # Register a developer and add to Org A -> developer cannot upload settlement CSVs
    client.post(
        "/api/v1/auth/register",
        json={
            "email": "dev_fin@example.com",
            "password": "StrongPass123!",
            "full_name": "Dev",
        },
    )
    dev_token = client.post(
        "/api/v1/auth/login",
        json={"email": "dev_fin@example.com", "password": "StrongPass123!"},
    ).json()["access_token"]
    client.post(
        f"/api/v1/organizations/{org_a_id}/members",
        json={"email": "dev_fin@example.com", "role": "developer"},
        headers={"Authorization": owner_headers["Authorization"]},
    )

    csv_bytes = (
        b"transaction_id,gateway,amount,currency,status\n"
        b"TXN_1,PAYU,100.00,INR,SETTLED\n"
    )

    dev_upload = client.post(
        "/api/v1/reconciliation/upload",
        files={"file": ("s.csv", csv_bytes, "text/csv")},
        headers={
            "Authorization": f"Bearer {dev_token}",
            "X-Organization-Id": org_a_id,
        },
    )
    assert dev_upload.status_code == 403

    # Owner uploads in Org A
    ok_upload = client.post(
        "/api/v1/reconciliation/upload",
        files={"file": ("s.csv", csv_bytes, "text/csv")},
        headers=owner_headers,
    )
    assert ok_upload.status_code == 201
    run_id = ok_upload.json()["id"]

    # Org B cannot access Org A's reconciliation run
    forbidden_run = client.get(
        f"/api/v1/reconciliation/{run_id}", headers=headers_b
    )
    assert forbidden_run.status_code == 404
