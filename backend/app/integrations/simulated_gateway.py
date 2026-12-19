import hashlib
import hmac
import json
from decimal import Decimal
from typing import Any

from app.integrations.base import NormalizedWebhookEvent


class SimulatedGatewayAdapter:
    """Simulated payment gateway adapter for local dev, testing, and demos.

    NOTE: This is a SIMULATED adapter and does not connect to any live
    payment processor or move real money.
    """

    name = "SIMULATED"

    def compute_signature(self, raw_body: bytes, secret: str) -> str:
        """Compute HMAC-SHA256 hex digest for a webhook payload."""
        return hmac.new(
            secret.encode("utf-8"),
            raw_body,
            hashlib.sha256,
        ).hexdigest()

    def verify_signature(
        self, raw_body: bytes, signature_header: str | None, secret: str
    ) -> bool:
        """Verify HMAC-SHA256 signature in constant time."""
        if not signature_header:
            return False
        provided = signature_header.removeprefix("sha256=").strip()
        expected = self.compute_signature(raw_body, secret)
        return hmac.compare_digest(provided, expected)

    def normalize_event(
        self, payload: dict[str, Any]
    ) -> NormalizedWebhookEvent:
        """Normalize a simulated webhook JSON payload."""
        amount_raw = payload.get("amount")
        amount = (
            Decimal(str(amount_raw)) if amount_raw is not None else None
        )
        return NormalizedWebhookEvent(
            event_id=str(payload["event_id"]),
            event_type=str(payload.get("event_type", "payment.updated")),
            gateway=str(payload.get("gateway", self.name)).upper(),
            external_transaction_id=payload.get("transaction_id"),
            gateway_reference=payload.get("gateway_reference"),
            gateway_status=(
                str(payload["gateway_status"]).upper()
                if payload.get("gateway_status")
                else None
            ),
            amount=amount,
            currency=(
                str(payload["currency"]).upper()
                if payload.get("currency")
                else None
            ),
            raw_payload=payload,
        )

    def build_signed_payload(
        self, payload: dict[str, Any], secret: str
    ) -> tuple[bytes, str]:
        """Serialize payload and return (raw_bytes, signature) for simulation."""
        raw_bytes = json.dumps(payload, separators=(",", ":")).encode("utf-8")
        return raw_bytes, self.compute_signature(raw_bytes, secret)
