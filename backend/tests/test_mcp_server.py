import importlib.util
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.database import Base, get_db
from app.main import create_app

MCP_SERVER_PATH = (
    Path(__file__).resolve().parents[2] / "mcp-server" / "server.py"
)


def _load_mcp_module():
    spec = importlib.util.spec_from_file_location("paymind_mcp", MCP_SERVER_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _create_shared_app_and_session_factory():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )
    Base.metadata.create_all(bind=engine)
    SessionFactory = sessionmaker(
        bind=engine, autocommit=False, autoflush=False, expire_on_commit=False
    )
    app = create_app()

    def _override_get_db():
        db = SessionFactory()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _override_get_db
    return app, SessionFactory


def _issue_org_and_key(
    client: TestClient, email: str, org_name: str, role: str = "developer"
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
    key_resp = client.post(
        "/api/v1/api-keys",
        json={"name": f"{role} key", "role": role},
        headers={**auth, "X-Organization-Id": org_id},
    ).json()
    return {**auth, "X-Organization-Id": org_id}, key_resp["raw_key"]


def test_mcp_server_registers_expected_read_only_tools() -> None:
    mcp_mod = _load_mcp_module()
    tools = mcp_mod.mcp._tool_manager.list_tools()
    names = {t.name for t in tools}
    expected = {
        "search_transactions",
        "get_transaction_details",
        "get_payment_events",
        "get_webhook_history",
        "get_transaction_logs",
        "search_payment_runbooks",
        "investigate_transaction",
        "get_reconciliation_summary",
        "get_reconciliation_exceptions",
    }
    assert expected.issubset(names)


def test_mcp_enforces_tenant_isolation_rbac_and_audit_logging() -> None:
    mcp_mod = _load_mcp_module()
    app, SessionFactory = _create_shared_app_and_session_factory()
    client = TestClient(app)

    headers_a, dev_key_a = _issue_org_and_key(
        client, "mcp_a@example.com", "MCP Org A", role="developer"
    )
    _, viewer_key_a = _issue_org_and_key(
        client, "mcp_v@example.com", "MCP Viewer Org", role="viewer"
    )
    _, key_b = _issue_org_and_key(
        client, "mcp_b@example.com", "MCP Org B", role="developer"
    )

    # Seed TXN_MCP_1 in Org A
    client.post(
        "/api/v1/transactions",
        json={
            "transaction_id": "TXN_MCP_1",
            "gateway": "PAYU",
            "gateway_status": "SUCCESS",
            "internal_status": "PENDING",
            "amount": "750.00",
            "currency": "INR",
        },
        headers=headers_a,
    )

    toolbox = mcp_mod.PayMindMCPToolbox(session_factory=SessionFactory)

    # Org A developer can search & get details
    found_a = toolbox.search_transactions(
        search="TXN_MCP_1", api_key=dev_key_a
    )
    assert found_a["total"] == 1

    # Org B cannot see Org A's transaction via MCP
    found_b = toolbox.get_transaction_details(
        transaction_id="TXN_MCP_1", api_key=key_b
    )
    assert found_b["found"] is False

    # Viewer role can read transactions, but cannot invoke investigate_transaction
    viewer_search = toolbox.search_transactions(api_key=viewer_key_a)
    assert viewer_search["total"] == 0

    with pytest.raises(mcp_mod.MCPAuthorizationError):
        toolbox.investigate_transaction(
            query="Investigate TXN_MCP_1", api_key=viewer_key_a
        )

    # Audit logs recorded for Org A
    logs_a = client.get("/api/v1/audit-logs", headers=headers_a)
    assert logs_a.status_code == 200
    assert any(
        entry["action"] == "mcp.search_transactions"
        and entry["status"] == "ALLOWED"
        for entry in logs_a.json()
    )

    # Revoked / invalid key is rejected
    with pytest.raises(mcp_mod.MCPAuthorizationError):
        toolbox.search_transactions(api_key="pm_live_invalid_key")
