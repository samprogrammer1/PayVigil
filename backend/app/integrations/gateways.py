import hashlib
import hmac
from decimal import Decimal
from typing import Any

from app.integrations.base import NormalizedWebhookEvent, PaymentGatewayAdapter
from app.integrations.simulated_gateway import SimulatedGatewayAdapter


class RazorpayGatewayAdapter:
    """Razorpay webhook signature verification and event normalization."""

    name = "RAZORPAY"

    def verify_signature(
        self, raw_body: bytes, signature_header: str | None, secret: str
    ) -> bool:
        if not signature_header:
            return False
        expected = hmac.new(
            secret.encode("utf-8"), raw_body, hashlib.sha256
        ).hexdigest()
        return hmac.compare_digest(signature_header.strip(), expected)

    def normalize_event(
        self, payload: dict[str, Any]
    ) -> NormalizedWebhookEvent:
        entity = (
            payload.get("payload", {}).get("payment", {}).get("entity", {})
        )
        raw_status = str(entity.get("status", payload.get("event", ""))).lower()
        status_map = {
            "captured": "SUCCESS",
            "authorized": "PENDING",
            "failed": "FAILED",
            "refunded": "REFUNDED",
        }
        amount_paise = entity.get("amount")
        amount = (
            (Decimal(str(amount_paise)) / Decimal("100"))
            if amount_paise is not None
            else None
        )
        return NormalizedWebhookEvent(
            event_id=str(
                payload.get("event_id") or entity.get("id") or "rzp_evt"
            ),
            event_type=str(payload.get("event", "payment.updated")),
            gateway=self.name,
            external_transaction_id=entity.get("order_id")
            or entity.get("notes", {}).get("transaction_id")
            or payload.get("transaction_id"),
            gateway_reference=entity.get("id"),
            gateway_status=status_map.get(raw_status, "PENDING"),
            amount=amount,
            currency=str(entity.get("currency", "INR")).upper(),
            raw_payload=payload,
        )


class StripeGatewayAdapter:
    """Stripe webhook signature verification (t=...,v1=...) and normalization."""

    name = "STRIPE"

    def verify_signature(
        self, raw_body: bytes, signature_header: str | None, secret: str
    ) -> bool:
        if not signature_header:
            return False
        parts = {}
        for item in signature_header.split(","):
            if "=" in item:
                k, v = item.strip().split("=", 1)
                parts[k] = v
        timestamp = parts.get("t")
        v1_sig = parts.get("v1")
        if not timestamp or not v1_sig:
            return False
        signed_payload = f"{timestamp}.".encode("utf-8") + raw_body
        expected = hmac.new(
            secret.encode("utf-8"), signed_payload, hashlib.sha256
        ).hexdigest()
        return hmac.compare_digest(v1_sig, expected)

    def normalize_event(
        self, payload: dict[str, Any]
    ) -> NormalizedWebhookEvent:
        obj = payload.get("data", {}).get("object", {})
        event_type = str(payload.get("type", "payment_intent.updated"))
        status_map = {
            "payment_intent.succeeded": "SUCCESS",
            "payment_intent.payment_failed": "FAILED",
            "charge.refunded": "REFUNDED",
        }
        amount_cents = obj.get("amount")
        amount = (
            (Decimal(str(amount_cents)) / Decimal("100"))
            if amount_cents is not None
            else None
        )
        return NormalizedWebhookEvent(
            event_id=str(payload.get("id") or payload.get("event_id")),
            event_type=event_type,
            gateway=self.name,
            external_transaction_id=obj.get("metadata", {}).get(
                "transaction_id"
            )
            or payload.get("transaction_id"),
            gateway_reference=obj.get("id"),
            gateway_status=status_map.get(event_type, "PENDING"),
            amount=amount,
            currency=str(obj.get("currency", "USD")).upper(),
            raw_payload=payload,
        )


class PayUGatewayAdapter:
    """PayU webhook verification and normalization."""

    name = "PAYU"

    def verify_signature(
        self, raw_body: bytes, signature_header: str | None, secret: str
    ) -> bool:
        if not signature_header:
            return False
        expected = hmac.new(
            secret.encode("utf-8"), raw_body, hashlib.sha512
        ).hexdigest()
        return hmac.compare_digest(signature_header.strip(), expected)

    def normalize_event(
        self, payload: dict[str, Any]
    ) -> NormalizedWebhookEvent:
        raw_status = str(
            payload.get("status") or payload.get("gateway_status") or "PENDING"
        ).upper()
        status_map = {
            "SUCCESS": "SUCCESS",
            "FAILURE": "FAILED",
            "FAILED": "FAILED",
            "PENDING": "PENDING",
        }
        amt_raw = payload.get("amount")
        return NormalizedWebhookEvent(
            event_id=str(
                payload.get("event_id")
                or payload.get("mihpayid")
                or payload.get("txnid")
            ),
            event_type=f"payu.{raw_status.lower()}",
            gateway=self.name,
            external_transaction_id=payload.get("txnid")
            or payload.get("transaction_id"),
            gateway_reference=payload.get("mihpayid")
            or payload.get("gateway_reference"),
            gateway_status=status_map.get(raw_status, "PENDING"),
            amount=Decimal(str(amt_raw)) if amt_raw is not None else None,
            currency=str(payload.get("currency", "INR")).upper(),
            raw_payload=payload,
        )


_ADAPTERS: dict[str, PaymentGatewayAdapter] = {
    "SIMULATED": SimulatedGatewayAdapter(),
    "RAZORPAY": RazorpayGatewayAdapter(),
    "STRIPE": StripeGatewayAdapter(),
    "PAYU": PayUGatewayAdapter(),
}


def get_gateway_adapter(gateway: str | None = None) -> PaymentGatewayAdapter:
    """Return the matching gateway adapter, defaulting to SimulatedGatewayAdapter."""
    if not gateway:
        return _ADAPTERS["SIMULATED"]
    return _ADAPTERS.get(gateway.strip().upper(), _ADAPTERS["SIMULATED"])


def sync_transaction_status(
    gateway: str,
    external_transaction_id: str,
    config: dict,
) -> dict:
    """Query the configured payment gateway API (or simulated adapter) for live status."""
    import hashlib
    import httpx

    gw = gateway.strip().upper()
    if gw == "SIMULATED":
        return {
            "gateway": "SIMULATED",
            "external_transaction_id": external_transaction_id,
            "gateway_status": "SUCCESS",
            "simulated": True,
        }

    if gw == "STRIPE":
        secret_key = str(config.get("secret_key", "")).strip()
        if not secret_key:
            raise ValueError("Stripe integration config requires 'secret_key'.")
        resp = httpx.get(
            f"https://api.stripe.com/v1/payment_intents/{external_transaction_id}",
            headers={"Authorization": f"Bearer {secret_key}"},
            timeout=10.0,
        )
        resp.raise_for_status()
        data = resp.json()
        raw_status = str(data.get("status", "processing")).lower()
        mapped = {
            "succeeded": "SUCCESS",
            "canceled": "FAILED",
            "requires_payment_method": "FAILED",
        }.get(raw_status, "PENDING")
        return {
            "gateway": "STRIPE",
            "external_transaction_id": external_transaction_id,
            "gateway_status": mapped,
            "raw_status": raw_status,
            "simulated": False,
        }

    if gw == "RAZORPAY":
        key_id = str(config.get("key_id", "")).strip()
        key_secret = str(config.get("key_secret", "")).strip()
        if not key_id or not key_secret:
            raise ValueError("Razorpay integration config requires 'key_id' and 'key_secret'.")
        resp = httpx.get(
            f"https://api.razorpay.com/v1/payments/{external_transaction_id}",
            auth=(key_id, key_secret),
            timeout=10.0,
        )
        resp.raise_for_status()
        data = resp.json()
        raw_status = str(data.get("status", "created")).lower()
        mapped = {
            "captured": "SUCCESS",
            "authorized": "PENDING",
            "failed": "FAILED",
            "refunded": "REFUNDED",
        }.get(raw_status, "PENDING")
        return {
            "gateway": "RAZORPAY",
            "external_transaction_id": external_transaction_id,
            "gateway_status": mapped,
            "raw_status": raw_status,
            "simulated": False,
        }

    if gw == "PAYU":
        merchant_key = str(config.get("merchant_key", "")).strip()
        merchant_salt = str(config.get("merchant_salt", "")).strip()
        if not merchant_key or not merchant_salt:
            raise ValueError("PayU integration config requires 'merchant_key' and 'merchant_salt'.")
        command = "verify_payment"
        hash_str = f"{merchant_key}|{command}|{external_transaction_id}|{merchant_salt}"
        digest = hashlib.sha512(hash_str.encode("utf-8")).hexdigest()
        base_url = str(config.get("verify_url", "https://info.payu.in/merchant/postservice?form=2"))
        resp = httpx.post(
            base_url,
            data={
                "key": merchant_key,
                "command": command,
                "var1": external_transaction_id,
                "hash": digest,
            },
            timeout=10.0,
        )
        resp.raise_for_status()
        data = resp.json()
        tx_details = (data.get("transaction_details") or {}).get(external_transaction_id, {})
        raw_status = str(tx_details.get("status", "pending")).lower()
        mapped = {"success": "SUCCESS", "failure": "FAILED"}.get(raw_status, "PENDING")
        return {
            "gateway": "PAYU",
            "external_transaction_id": external_transaction_id,
            "gateway_status": mapped,
            "raw_status": raw_status,
            "simulated": False,
        }

    status_url_template = str(config.get("status_url_template", "")).strip()
    if status_url_template:
        url = status_url_template.replace("{external_transaction_id}", external_transaction_id)
        method = str(config.get("http_method", "GET")).strip().upper()
        headers: dict[str, str] = {}
        if config.get("bearer_token"):
            headers["Authorization"] = f"Bearer {config['bearer_token']}"
        elif config.get("auth_header_name") and config.get("auth_header_value"):
            headers[str(config["auth_header_name"])] = str(config["auth_header_value"])

        resp = httpx.request(method, url, headers=headers, timeout=10.0)
        resp.raise_for_status()
        data = resp.json()

        # Traverse dot-separated path like "data.order_status"
        val: object = data
        for part in str(config.get("status_field_path", "status")).split("."):
            if isinstance(val, dict):
                val = val.get(part)
            else:
                val = None
                break
        raw_status = str(val or "pending").strip()
        custom_map = {
            str(k).upper(): str(v).upper()
            for k, v in (config.get("status_mapping") or {}).items()
        }
        default_map = {
            "SUCCESS": "SUCCESS",
            "SUCCEEDED": "SUCCESS",
            "PAID": "SUCCESS",
            "CAPTURED": "SUCCESS",
            "COMPLETED": "SUCCESS",
            "FAILED": "FAILED",
            "FAILURE": "FAILED",
            "CANCELED": "FAILED",
            "CANCELLED": "FAILED",
            "EXPIRED": "FAILED",
            "REFUNDED": "REFUNDED",
        }
        mapped = custom_map.get(
            raw_status.upper(),
            default_map.get(raw_status.upper(), "PENDING"),
        )
        return {
            "gateway": gw,
            "external_transaction_id": external_transaction_id,
            "gateway_status": mapped,
            "raw_status": raw_status,
            "simulated": False,
        }

    raise ValueError(
        f"Provide built-in gateway ('STRIPE', 'RAZORPAY', 'PAYU', 'SIMULATED') "
        f"or configure 'status_url_template' for custom gateway '{gateway}'."
    )
