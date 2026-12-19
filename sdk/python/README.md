# `paymind-sdk` — Python SDK

Official synchronous Python SDK for PayMind AI / PayVigil.

## Installation

```bash
pip install paymind-sdk
# or from local repo:
pip install ./sdk/python
```

## Full Payment Lifecycle & Webhook Example

```python
from paymind import PayMind

client = PayMind(
    api_key="YOUR_API_KEY",
    base_url="http://localhost:8000",
)

# 1. Payment Initiated -> Pending -> Success
client.track_initiated_payment("TXN1001", "PAYU", 1500, "INR")
client.track_pending_payment("TXN1001", "PAYU", 1500, "INR")
client.track_success_payment("TXN1001", "PAYU", 1500, "INR")

# 2. Failed Payment (with failure reason)
client.track_failed_payment("TXN1002", "PAYU", 899, "INR", reason="Card declined")

# 3. Refund Tracking (REQUESTED | PARTIAL | REFUNDED)
client.track_refund("TXN1001", "PAYU", 1500, "INR", refund_status="REFUNDED")

# 4. Forward Gateway Webhook (success, failed, or refund)
client.ingest_webhook(
    payload=webhook_json,
    gateway="PAYU",
    signature=sig_header,
)
```

## Development & Tests

```bash
pytest
```
