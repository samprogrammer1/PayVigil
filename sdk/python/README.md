# PayMind Python SDK (`paymind-sdk`)

Official Python SDK for integrating applications with PayMind AI.

## Installation

```bash
pip install -e sdk/python
```

## Quickstart

```python
from paymind import PayMind

client = PayMind(
    api_key="YOUR_API_KEY",
    base_url="http://localhost:8000",
)

txn = client.track_payment(
    transaction_id="TXN1001",
    gateway="PAYU",
    status="SUCCESS",
    amount=1500,
    currency="INR",
)
print(txn.id, txn.has_status_mismatch)
```
