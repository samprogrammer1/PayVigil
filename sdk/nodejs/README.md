# `@paymind/sdk` — Node.js / TypeScript SDK

Official TypeScript & Node.js SDK for PayMind AI / PayVigil.

## Installation

```bash
npm install @paymind/sdk
# or from local repo:
npm install ./sdk/nodejs
```

## Full Payment Lifecycle & Webhook Example

```typescript
import { PayMind } from "@paymind/sdk";

const paymind = new PayMind({
  apiKey: process.env.PAYMIND_API_KEY!,
  baseURL: process.env.PAYMIND_URL ?? "http://localhost:8000",
});

// 1. Payment Initiated -> Pending -> Success
await paymind.trackInitiatedPayment({
  transactionId: "TXN1001",
  gateway: "PAYU",
  amount: 1500,
  currency: "INR",
});

await paymind.trackPendingPayment({
  transactionId: "TXN1001",
  gateway: "PAYU",
  amount: 1500,
  currency: "INR",
});

await paymind.trackSuccessPayment({
  transactionId: "TXN1001",
  gateway: "PAYU",
  amount: 1500,
  currency: "INR",
});

// 2. Failed Payment (with failure reason)
await paymind.trackFailedPayment({
  transactionId: "TXN1002",
  gateway: "PAYU",
  amount: 899,
  currency: "INR",
  reason: "Bank timeout",
});

// 3. Refund Tracking (REQUESTED | PARTIAL | REFUNDED)
await paymind.trackRefund({
  transactionId: "TXN1001",
  gateway: "PAYU",
  amount: 1500,
  currency: "INR",
  refundStatus: "REFUNDED",
});

// 4. Forward Gateway Webhook (success, failed, or refund)
await paymind.ingestWebhook({
  payload: req.body,
  gateway: "PAYU",
  signature: req.headers["x-webhook-signature"] as string,
});
```

## Development & Tests

```bash
npm run build
npm test
```
