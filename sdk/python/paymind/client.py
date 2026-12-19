import time
from decimal import Decimal
from typing import Any

import httpx

from paymind.errors import PayMindAPIError, PayMindConnectionError
from paymind.models import PaymentEvent, Transaction, WebhookIngestResult


class PayMind:
    """Official synchronous client for the PayMind AI REST API."""

    def __init__(
        self,
        api_key: str,
        base_url: str = "http://localhost:8000",
        timeout: float = 10.0,
        max_retries: int = 2,
        backoff_factor: float = 0.25,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        if not api_key:
            raise ValueError("api_key is required")
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.max_retries = max_retries
        self.backoff_factor = backoff_factor
        self._client = httpx.Client(
            base_url=f"{self.base_url}/api/v1",
            timeout=timeout,
            headers={
                "X-API-Key": self.api_key,
                "User-Agent": "paymind-sdk-python/0.1.0",
            },
            transport=transport,
        )

    def close(self) -> None:
        """Close the underlying HTTP client."""
        self._client.close()

    def __enter__(self) -> "PayMind":
        return self

    def __exit__(self, *_: Any) -> None:
        self.close()

    def _request(
        self,
        method: str,
        path: str,
        json: dict[str, Any] | None = None,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        extra_headers: dict[str, str] | None = None,
    ) -> Any:
        headers: dict[str, str] = dict(extra_headers or {})
        if idempotency_key:
            headers["Idempotency-Key"] = idempotency_key

        last_exc: Exception | None = None
        for attempt in range(self.max_retries + 1):
            try:
                response = self._client.request(
                    method=method,
                    url=path,
                    json=json,
                    params=params,
                    headers=headers,
                )
            except httpx.HTTPError as exc:
                last_exc = exc
                if attempt < self.max_retries:
                    time.sleep(self.backoff_factor * (2**attempt))
                    continue
                raise PayMindConnectionError(
                    f"Request to {path} failed: {exc}"
                ) from exc

            if response.status_code >= 500 and attempt < self.max_retries:
                time.sleep(self.backoff_factor * (2**attempt))
                continue

            if response.status_code >= 400:
                detail = None
                try:
                    detail = response.json().get("detail")
                except Exception:
                    detail = response.text
                raise PayMindAPIError(
                    message=f"PayMind API error ({response.status_code}): {detail}",
                    status_code=response.status_code,
                    detail=detail,
                )

            if response.status_code == 204:
                return None
            return response.json()

        raise PayMindConnectionError(f"Request failed: {last_exc}")

    def track_payment(
        self,
        transaction_id: str,
        gateway: str,
        status: str,
        amount: int | float | Decimal | str,
        currency: str,
        internal_status: str | None = None,
        gateway_reference: str | None = None,
        refund_status: str = "NONE",
        metadata: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
    ) -> Transaction:
        """Create or idempotently update a payment transaction."""
        payload: dict[str, Any] = {
            "transaction_id": transaction_id,
            "gateway": gateway,
            "gateway_status": status,
            "internal_status": internal_status or status,
            "amount": str(amount),
            "currency": currency,
            "refund_status": refund_status,
        }
        if gateway_reference is not None:
            payload["gateway_reference"] = gateway_reference
        if metadata is not None:
            payload["metadata"] = metadata

        data = self._request(
            "POST",
            "/transactions",
            json=payload,
            idempotency_key=idempotency_key or transaction_id,
        )
        return Transaction.model_validate(data)

    def get_transaction(self, transaction_id: str) -> dict[str, Any]:
        """Retrieve transaction details including events and webhook history."""
        return self._request("GET", f"/transactions/{transaction_id}")

    def record_event(
        self,
        event_id: str,
        transaction_id: str,
        event_type: str,
        gateway: str,
        gateway_status: str | None = None,
        internal_status: str | None = None,
        payload: dict[str, Any] | None = None,
    ) -> PaymentEvent:
        """Record an idempotent payment lifecycle event."""
        body: dict[str, Any] = {
            "event_id": event_id,
            "transaction_id": transaction_id,
            "event_type": event_type,
            "gateway": gateway,
            "payload": payload or {},
        }
        if gateway_status is not None:
            body["gateway_status"] = gateway_status
        if internal_status is not None:
            body["internal_status"] = internal_status

        data = self._request(
            "POST",
            "/transactions/events",
            json=body,
            idempotency_key=event_id,
        )
        return PaymentEvent.model_validate(data)

    def simulate_webhook(
        self,
        transaction_id: str,
        gateway: str = "SIMULATED",
        gateway_status: str = "SUCCESS",
        amount: int | float | Decimal | str = "100.00",
        currency: str = "INR",
        event_id: str | None = None,
    ) -> WebhookIngestResult:
        """Trigger a simulated gateway webhook (for dev/testing only)."""
        body: dict[str, Any] = {
            "transaction_id": transaction_id,
            "gateway": gateway,
            "gateway_status": gateway_status,
            "amount": str(amount),
            "currency": currency,
        }
        if event_id is not None:
            body["event_id"] = event_id

        data = self._request("POST", "/webhooks/simulate", json=body)
        return WebhookIngestResult.model_validate(data)

    def track_initiated_payment(
        self,
        transaction_id: str,
        gateway: str,
        amount: int | float | Decimal | str,
        currency: str,
        metadata: dict[str, Any] | None = None,
    ) -> Transaction:
        """Convenience helper to record an initiated payment."""
        return self.track_payment(
            transaction_id=transaction_id,
            gateway=gateway,
            status="INITIATED",
            amount=amount,
            currency=currency,
            metadata=metadata,
        )

    def track_pending_payment(
        self,
        transaction_id: str,
        gateway: str,
        amount: int | float | Decimal | str,
        currency: str,
        metadata: dict[str, Any] | None = None,
    ) -> Transaction:
        """Convenience helper to record a pending payment."""
        return self.track_payment(
            transaction_id=transaction_id,
            gateway=gateway,
            status="PENDING",
            amount=amount,
            currency=currency,
            metadata=metadata,
        )

    def track_success_payment(
        self,
        transaction_id: str,
        gateway: str,
        amount: int | float | Decimal | str,
        currency: str,
        metadata: dict[str, Any] | None = None,
    ) -> Transaction:
        """Convenience helper to record a successful payment."""
        return self.track_payment(
            transaction_id=transaction_id,
            gateway=gateway,
            status="SUCCESS",
            amount=amount,
            currency=currency,
            metadata=metadata,
        )

    def track_refund(
        self,
        transaction_id: str,
        gateway: str,
        amount: int | float | Decimal | str,
        currency: str,
        refund_status: str = "REFUNDED",
        metadata: dict[str, Any] | None = None,
    ) -> Transaction:
        """Convenience helper to record a refund (REQUESTED, PARTIAL, or REFUNDED)."""
        return self.track_payment(
            transaction_id=transaction_id,
            gateway=gateway,
            status="REFUNDED" if refund_status == "REFUNDED" else "SUCCESS",
            refund_status=refund_status,
            amount=amount,
            currency=currency,
            metadata=metadata,
        )

    def track_failed_payment(
        self,
        transaction_id: str,
        gateway: str,
        amount: int | float | Decimal | str,
        currency: str,
        reason: str | None = None,
        internal_status: str = "FAILED",
        metadata: dict[str, Any] | None = None,
    ) -> Transaction:
        """Convenience helper to record a failed payment with an optional failure reason."""
        merged_meta = dict(metadata or {})
        if reason:
            merged_meta["failure_reason"] = reason
        return self.track_payment(
            transaction_id=transaction_id,
            gateway=gateway,
            status="FAILED",
            internal_status=internal_status,
            amount=amount,
            currency=currency,
            metadata=merged_meta or None,
        )

    def ingest_webhook(
        self,
        payload: dict[str, Any],
        gateway: str | None = None,
        signature: str | None = None,
    ) -> WebhookIngestResult:
        """Forward or ingest a gateway webhook payload (success, failed, or refund) into PayMind."""
        params = {"gateway": gateway} if gateway else None
        extra_headers = {"X-Webhook-Signature": signature} if signature else None
        data = self._request(
            "POST",
            "/webhooks/ingest",
            json=payload,
            params=params,
            extra_headers=extra_headers,
        )
        return WebhookIngestResult.model_validate(data)
