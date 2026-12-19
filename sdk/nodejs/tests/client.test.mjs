import assert from "node:assert/strict";
import test from "node:test";
import { PayMind, PayMindAPIError } from "../dist/index.js";

test("trackPayment sends expected API contract and headers", async () => {
  let capturedUrl = "";
  let capturedInit = null;

  const mockFetch = async (url, init) => {
    capturedUrl = url;
    capturedInit = init;
    return new Response(
      JSON.stringify({
        id: "11111111-1111-1111-1111-111111111111",
        organization_id: "22222222-2222-2222-2222-222222222222",
        external_transaction_id: "TXN1001",
        gateway: "PAYU",
        gateway_reference: null,
        gateway_status: "SUCCESS",
        internal_status: "PENDING",
        has_status_mismatch: true,
        amount: "1500.0000",
        currency: "INR",
        refund_status: "NONE",
        metadata_json: null,
        created_at: "2026-12-19T00:00:00Z",
        updated_at: "2026-12-19T00:00:00Z",
      }),
      { status: 201, headers: { "Content-Type": "application/json" } }
    );
  };

  const client = new PayMind({
    apiKey: "pm_live_testkey",
    baseURL: "http://localhost:8000",
    fetchImpl: mockFetch,
  });

  const txn = await client.trackPayment({
    transactionId: "TXN1001",
    gateway: "PAYU",
    status: "SUCCESS",
    internalStatus: "PENDING",
    amount: 1500,
    currency: "INR",
  });

  assert.equal(capturedUrl, "http://localhost:8000/api/v1/transactions");
  assert.equal(capturedInit.method, "POST");
  assert.equal(capturedInit.headers["X-API-Key"], "pm_live_testkey");
  assert.equal(capturedInit.headers["Idempotency-Key"], "TXN1001");
  const parsedBody = JSON.parse(capturedInit.body);
  assert.equal(parsedBody.transaction_id, "TXN1001");
  assert.equal(parsedBody.gateway_status, "SUCCESS");
  assert.equal(parsedBody.internal_status, "PENDING");
  assert.equal(txn.has_status_mismatch, true);
});

test("retries on 503 and raises PayMindAPIError on 401", async () => {
  let calls = 0;
  const mockFetch = async () => {
    calls += 1;
    if (calls === 1) {
      return new Response(JSON.stringify({ detail: "Busy" }), { status: 503 });
    }
    return new Response(JSON.stringify({ detail: "Invalid API key" }), {
      status: 401,
    });
  };

  const client = new PayMind({
    apiKey: "pm_live_bad",
    maxRetries: 1,
    backoffMs: 1,
    fetchImpl: mockFetch,
  });

  await assert.rejects(
    () => client.getTransaction("TXN1001"),
    (err) => err instanceof PayMindAPIError && err.statusCode === 401
  );
  assert.equal(calls, 2);
});
