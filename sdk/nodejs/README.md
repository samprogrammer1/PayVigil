# PayMind Node.js SDK (`@paymind/sdk`)

Official Node.js / TypeScript SDK for PayMind AI.

## Quickstart

```typescript
import { PayMind } from "@paymind/sdk";

const paymind = new PayMind({
  apiKey: process.env.PAYMIND_API_KEY!,
  baseURL: process.env.PAYMIND_URL ?? "http://localhost:8000",
});

await paymind.trackPayment({
  transactionId: "TXN1001",
  gateway: "PAYU",
  status: "SUCCESS",
  amount: 1500,
  currency: "INR",
});
```
