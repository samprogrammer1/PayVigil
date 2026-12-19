from dataclasses import dataclass
from decimal import Decimal
from typing import Any, Protocol


@dataclass
class NormalizedWebhookEvent:
    """Gateway-agnostic normalized webhook payload."""

    event_id: str
    event_type: str
    gateway: str
    external_transaction_id: str | None
    gateway_reference: str | None
    gateway_status: str | None
    amount: Decimal | None
    currency: str | None
    raw_payload: dict[str, Any]


class PaymentGatewayAdapter(Protocol):
    """Contract for payment gateway webhook verification and normalization."""

    name: str

    def verify_signature(
        self, raw_body: bytes, signature_header: str | None, secret: str
    ) -> bool:
        """Verify incoming webhook HMAC or cryptographic signature."""
        ...

    def normalize_event(
        self, payload: dict[str, Any]
    ) -> NormalizedWebhookEvent:
        """Normalize gateway-specific webhook payload into PayMind format."""
        ...
