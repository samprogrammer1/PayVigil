# PayU Webhook & Status Mismatch Runbook

## Symptom: Gateway status is SUCCESS, internal status is PENDING

1. Check **Webhooks** in PayMind AI to see if a webhook delivery was `REJECTED` (invalid HMAC signature) or missing.
2. Verify `WEBHOOK_SIGNING_SECRET` matches the gateway dashboard configuration.
3. If the webhook was never delivered, query the gateway status API and reconcile the internal order state machine.
4. For settlement discrepancies (`AMOUNT_MISMATCH`), check whether gateway processing fees were deducted before settlement.
