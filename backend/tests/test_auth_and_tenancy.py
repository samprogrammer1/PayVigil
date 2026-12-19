from fastapi.testclient import TestClient


def _register_and_login(
    client: TestClient, email: str, password: str, full_name: str
) -> dict[str, str]:
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": password, "full_name": full_name},
    )
    assert reg.status_code == 201
    login = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    assert login.status_code == 200
    return login.json()


def test_auth_register_login_refresh_and_logout(client: TestClient) -> None:
    tokens = _register_and_login(
        client, "alice@example.com", "StrongPass123!", "Alice"
    )
    assert "access_token" in tokens
    assert "refresh_token" in tokens

    # Refresh rotates token pair
    refreshed = client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": tokens["refresh_token"]},
    )
    assert refreshed.status_code == 200
    new_tokens = refreshed.json()
    assert new_tokens["refresh_token"] != tokens["refresh_token"]

    # Old refresh token can no longer be reused
    reused = client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": tokens["refresh_token"]},
    )
    assert reused.status_code == 401

    # Logout revokes current refresh token
    logout = client.post(
        "/api/v1/auth/logout",
        json={"refresh_token": new_tokens["refresh_token"]},
    )
    assert logout.status_code == 204

    after_logout = client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": new_tokens["refresh_token"]},
    )
    assert after_logout.status_code == 401


def test_tenant_isolation_between_organizations(client: TestClient) -> None:
    tokens_a = _register_and_login(
        client, "owner_a@example.com", "StrongPass123!", "Owner A"
    )
    tokens_b = _register_and_login(
        client, "owner_b@example.com", "StrongPass123!", "Owner B"
    )

    headers_a = {"Authorization": f"Bearer {tokens_a['access_token']}"}
    headers_b = {"Authorization": f"Bearer {tokens_b['access_token']}"}

    org_a = client.post(
        "/api/v1/organizations",
        json={"name": "Org Alpha"},
        headers=headers_a,
    )
    assert org_a.status_code == 201
    org_a_id = org_a.json()["id"]

    org_b = client.post(
        "/api/v1/organizations",
        json={"name": "Org Beta"},
        headers=headers_b,
    )
    assert org_b.status_code == 201
    org_b_id = org_b.json()["id"]

    # User A cannot read Org B
    forbidden_org = client.get(
        f"/api/v1/organizations/{org_b_id}", headers=headers_a
    )
    assert forbidden_org.status_code == 403

    # User B creates an API key in Org B
    key_b = client.post(
        "/api/v1/api-keys",
        json={"name": "Beta Key", "role": "developer"},
        headers={**headers_b, "X-Organization-Id": org_b_id},
    )
    assert key_b.status_code == 201
    key_b_id = key_b.json()["id"]
    raw_key_b = key_b.json()["raw_key"]

    # User A cannot list or revoke Org B's API keys
    list_forbidden = client.get(
        "/api/v1/api-keys",
        headers={**headers_a, "X-Organization-Id": org_b_id},
    )
    assert list_forbidden.status_code == 403

    revoke_forbidden = client.delete(
        f"/api/v1/api-keys/{key_b_id}",
        headers={**headers_a, "X-Organization-Id": org_b_id},
    )
    assert revoke_forbidden.status_code == 403

    # Org B's API key cannot be used against Org A
    cross_org_key = client.get(
        "/api/v1/api-keys",
        headers={"X-API-Key": raw_key_b, "X-Organization-Id": org_a_id},
    )
    assert cross_org_key.status_code == 403


def test_rbac_permissions_enforced_on_backend(client: TestClient) -> None:
    owner_tokens = _register_and_login(
        client, "owner@example.com", "StrongPass123!", "Owner"
    )
    viewer_tokens = _register_and_login(
        client, "viewer@example.com", "StrongPass123!", "Viewer"
    )

    owner_headers = {
        "Authorization": f"Bearer {owner_tokens['access_token']}"
    }
    viewer_headers = {
        "Authorization": f"Bearer {viewer_tokens['access_token']}"
    }

    org = client.post(
        "/api/v1/organizations",
        json={"name": "RBAC Org"},
        headers=owner_headers,
    )
    assert org.status_code == 201
    org_id = org.json()["id"]

    # Owner adds viewer@example.com with role=viewer
    add_member = client.post(
        f"/api/v1/organizations/{org_id}/members",
        json={"email": "viewer@example.com", "role": "viewer"},
        headers=owner_headers,
    )
    assert add_member.status_code == 201
    assert add_member.json()["role"] == "viewer"

    # Viewer can read org details
    can_read = client.get(
        f"/api/v1/organizations/{org_id}", headers=viewer_headers
    )
    assert can_read.status_code == 200

    # Viewer cannot add members or create API keys
    cannot_add = client.post(
        f"/api/v1/organizations/{org_id}/members",
        json={"email": "other@example.com", "role": "developer"},
        headers=viewer_headers,
    )
    assert cannot_add.status_code == 403

    cannot_create_key = client.post(
        "/api/v1/api-keys",
        json={"name": "Unauthorized Key"},
        headers={**viewer_headers, "X-Organization-Id": org_id},
    )
    assert cannot_create_key.status_code == 403


def test_revoked_api_key_cannot_authenticate(client: TestClient) -> None:
    tokens = _register_and_login(
        client, "dev@example.com", "StrongPass123!", "Dev"
    )
    auth_headers = {"Authorization": f"Bearer {tokens['access_token']}"}

    org = client.post(
        "/api/v1/organizations",
        json={"name": "Key Lifecycle Org"},
        headers=auth_headers,
    )
    org_id = org.json()["id"]

    created = client.post(
        "/api/v1/api-keys",
        json={"name": "Service Key", "role": "developer"},
        headers={**auth_headers, "X-Organization-Id": org_id},
    )
    assert created.status_code == 201
    key_id = created.json()["id"]
    raw_key = created.json()["raw_key"]
    assert raw_key.startswith("pm_live_")

    # Valid API key can list keys
    valid_req = client.get(
        "/api/v1/api-keys",
        headers={"X-API-Key": raw_key},
    )
    assert valid_req.status_code == 200
    assert len(valid_req.json()) == 1
    assert "raw_key" not in valid_req.json()[0]

    # Revoke the API key
    revoked = client.delete(
        f"/api/v1/api-keys/{key_id}",
        headers={**auth_headers, "X-Organization-Id": org_id},
    )
    assert revoked.status_code == 200
    assert revoked.json()["is_revoked"] is True

    # Revoked API key is rejected
    rejected = client.get(
        "/api/v1/api-keys",
        headers={"X-API-Key": raw_key},
    )
    assert rejected.status_code == 401
