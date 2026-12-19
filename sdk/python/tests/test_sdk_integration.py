import sys
from pathlib import Path

import httpx
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

ROOT_DIR = Path(__file__).resolve().parents[3]
BACKEND_DIR = ROOT_DIR / "backend"
PYTHON_SDK_DIR = ROOT_DIR / "sdk" / "python"

for p in (str(BACKEND_DIR), str(PYTHON_SDK_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

import app.models  # noqa: E402, F401
from app.core.database import Base, get_db  # noqa: E402
from app.main import create_app  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from paymind import PayMind, PayMindAPIError  # noqa: E402


def _create_isolated_app():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )
    Base.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(
        bind=engine, autocommit=False, autoflush=False, expire_on_commit=False
    )
    app = create_app()

    def _override_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _override_db
    return app


def test_python_sdk_end_to_end_against_fastapi() -> None:
    app = _create_isolated_app()
    test_client = TestClient(app)

    # Register, login, create org, and issue an API key
    test_client.post(
        "/api/v1/auth/register",
        json={
            "email": "sdk@example.com",
            "password": "StrongPass123!",
            "full_name": "SDK User",
        },
    )
    token = test_client.post(
        "/api/v1/auth/login",
        json={"email": "sdk@example.com", "password": "StrongPass123!"},
    ).json()["access_token"]
    auth = {"Authorization": f"Bearer {token}"}
    org_id = test_client.post(
        "/api/v1/organizations", json={"name": "SDK Org"}, headers=auth
    ).json()["id"]
    raw_key = test_client.post(
        "/api/v1/api-keys",
        json={"name": "Python SDK Key", "role": "developer"},
        headers={**auth, "X-Organization-Id": org_id},
    ).json()["raw_key"]

    # Point PayMind SDK directly at FastAPI via synchronous TestClient transport
    class _TestClientTransport(httpx.BaseTransport):
        def __init__(self, tc: TestClient) -> None:
            self._tc = tc

        def handle_request(self, request: httpx.Request) -> httpx.Response:
            resp = self._tc.request(
                method=request.method,
                url=str(request.url),
                content=request.content,
                headers=dict(request.headers),
            )
            return httpx.Response(
                status_code=resp.status_code,
                headers=resp.headers,
                content=resp.content,
            )

    transport = _TestClientTransport(test_client)
    with PayMind(
        api_key=raw_key,
        base_url="http://testserver",
        transport=transport,
    ) as sdk:
        txn = sdk.track_payment(
            transaction_id="TXN_SDK_01",
            gateway="PAYU",
            status="SUCCESS",
            amount=1500,
            currency="INR",
            internal_status="PENDING",
        )
        assert txn.external_transaction_id == "TXN_SDK_01"
        assert txn.has_status_mismatch is True

        ev = sdk.record_event(
            event_id="evt_sdk_01",
            transaction_id="TXN_SDK_01",
            event_type="payment.captured",
            gateway="PAYU",
            gateway_status="SUCCESS",
        )
        assert ev.event_id == "evt_sdk_01"

        detail = sdk.get_transaction("TXN_SDK_01")
        assert len(detail["events"]) == 1


def test_python_sdk_retries_transient_503_and_raises_on_401() -> None:
    attempts = {"count": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        attempts["count"] += 1
        if attempts["count"] == 1:
            return httpx.Response(503, json={"detail": "Temporarily unavailable"})
        return httpx.Response(
            401, json={"detail": "Invalid or revoked API key."}
        )

    transport = httpx.MockTransport(handler)
    with PayMind(
        api_key="pm_live_bad",
        base_url="http://testserver",
        max_retries=1,
        backoff_factor=0.0,
        transport=transport,
    ) as sdk:
        with pytest.raises(PayMindAPIError) as exc_info:
            sdk.get_transaction("TXN_ANY")
        assert exc_info.value.status_code == 401
        assert attempts["count"] == 2
