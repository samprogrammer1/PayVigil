import { PayMindAPIError, PayMindConnectionError } from "./errors.js";
import type {
  PayMindOptions,
  PaymentEventRecord,
  RecordEventInput,
  TrackPaymentInput,
  TransactionRecord,
} from "./types.js";

function sleep(ms: number): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

export class PayMind {
  private readonly apiKey: string;
  private readonly baseURL: string;
  private readonly timeoutMs: number;
  private readonly maxRetries: number;
  private readonly backoffMs: number;
  private readonly fetchImpl: typeof fetch;

  constructor(options: PayMindOptions) {
    if (!options.apiKey) {
      throw new Error("apiKey is required");
    }
    this.apiKey = options.apiKey;
    this.baseURL = (options.baseURL ?? "http://localhost:8000").replace(/\/+$/, "");
    this.timeoutMs = options.timeoutMs ?? 10_000;
    this.maxRetries = options.maxRetries ?? 2;
    this.backoffMs = options.backoffMs ?? 250;
    this.fetchImpl = options.fetchImpl ?? fetch;
  }

  private async request<T>(
    method: string,
    path: string,
    body?: Record<string, unknown>,
    idempotencyKey?: string,
    extraHeaders?: Record<string, string>
  ): Promise<T> {
    const url = `${this.baseURL}/api/v1${path}`;
    const headers: Record<string, string> = {
      "X-API-Key": this.apiKey,
      "Content-Type": "application/json",
      "User-Agent": "@paymind/sdk/0.1.0",
      ...extraHeaders,
    };
    if (idempotencyKey) {
      headers["Idempotency-Key"] = idempotencyKey;
    }

    let lastError: unknown;
    for (let attempt = 0; attempt <= this.maxRetries; attempt++) {
      const controller = new AbortController();
      const timer = setTimeout(() => controller.abort(), this.timeoutMs);

      try {
        const response = await this.fetchImpl(url, {
          method,
          headers,
          body: body ? JSON.stringify(body) : undefined,
          signal: controller.signal,
        });
        clearTimeout(timer);

        if (response.status >= 500 && attempt < this.maxRetries) {
          await sleep(this.backoffMs * 2 ** attempt);
          continue;
        }

        if (!response.ok) {
          let detail: string | null = null;
          try {
            const errJson = (await response.json()) as { detail?: string };
            detail = errJson.detail ?? null;
          } catch {
            detail = await response.text();
          }
          throw new PayMindAPIError(
            `PayMind API error (${response.status}): ${detail ?? response.statusText}`,
            response.status,
            detail
          );
        }

        if (response.status === 204) {
          return undefined as T;
        }
        return (await response.json()) as T;
      } catch (err) {
        clearTimeout(timer);
        if (err instanceof PayMindAPIError) {
          throw err;
        }
        lastError = err;
        if (attempt < this.maxRetries) {
          await sleep(this.backoffMs * 2 ** attempt);
          continue;
        }
        throw new PayMindConnectionError(
          `Request to ${path} failed: ${err instanceof Error ? err.message : String(err)}`
        );
      }
    }

    throw new PayMindConnectionError(`Request failed: ${String(lastError)}`);
  }

  async trackPayment(input: TrackPaymentInput): Promise<TransactionRecord> {
    const payload: Record<string, unknown> = {
      transaction_id: input.transactionId,
      gateway: input.gateway,
      gateway_status: input.status,
      internal_status: input.internalStatus ?? input.status,
      amount: String(input.amount),
      currency: input.currency,
      refund_status: input.refundStatus ?? "NONE",
    };
    if (input.gatewayReference !== undefined) {
      payload.gateway_reference = input.gatewayReference;
    }
    if (input.metadata !== undefined) {
      payload.metadata = input.metadata;
    }

    return this.request<TransactionRecord>(
      "POST",
      "/transactions",
      payload,
      input.idempotencyKey ?? input.transactionId
    );
  }

  async getTransaction(transactionId: string): Promise<TransactionRecord> {
    return this.request<TransactionRecord>(
      "GET",
      `/transactions/${encodeURIComponent(transactionId)}`
    );
  }

  async recordEvent(input: RecordEventInput): Promise<PaymentEventRecord> {
    const payload: Record<string, unknown> = {
      event_id: input.eventId,
      transaction_id: input.transactionId,
      event_type: input.eventType,
      gateway: input.gateway,
      payload: input.payload ?? {},
    };
    if (input.gatewayStatus !== undefined) {
      payload.gateway_status = input.gatewayStatus;
    }
    if (input.internalStatus !== undefined) {
      payload.internal_status = input.internalStatus;
    }

    return this.request<PaymentEventRecord>(
      "POST",
      "/transactions/events",
      payload,
      input.eventId
    );
  }

  /**
   * Convenience helper to record an initiated payment.
   */
  async trackInitiatedPayment(
    input: Omit<TrackPaymentInput, "status">
  ): Promise<TransactionRecord> {
    return this.trackPayment({ ...input, status: "INITIATED" });
  }

  /**
   * Convenience helper to record a pending payment.
   */
  async trackPendingPayment(
    input: Omit<TrackPaymentInput, "status">
  ): Promise<TransactionRecord> {
    return this.trackPayment({ ...input, status: "PENDING" });
  }

  /**
   * Convenience helper to record a successful payment.
   */
  async trackSuccessPayment(
    input: Omit<TrackPaymentInput, "status">
  ): Promise<TransactionRecord> {
    return this.trackPayment({ ...input, status: "SUCCESS" });
  }

  /**
   * Convenience helper to record a refund (REQUESTED or REFUNDED).
   */
  async trackRefund(
    input: Omit<TrackPaymentInput, "status"> & {
      refundStatus?: "REQUESTED" | "PARTIAL" | "REFUNDED";
    }
  ): Promise<TransactionRecord> {
    const refundState = input.refundStatus ?? "REFUNDED";
    return this.trackPayment({
      ...input,
      status: refundState === "REFUNDED" ? "REFUNDED" : "SUCCESS",
      refundStatus: refundState,
    });
  }

  /**
   * Convenience helper to record a failed payment (and optional failure reason).
   */
  async trackFailedPayment(
    input: Omit<TrackPaymentInput, "status"> & { reason?: string }
  ): Promise<TransactionRecord> {
    return this.trackPayment({
      ...input,
      status: "FAILED",
      metadata: {
        ...(input.metadata ?? {}),
        ...(input.reason ? { failure_reason: input.reason } : {}),
      },
    });
  }

  /**
   * Forward or ingest a gateway webhook payload (success, failed, or refund) into PayMind.
   */
  async ingestWebhook(input: {
    payload: Record<string, unknown>;
    gateway?: string;
    signature?: string;
  }): Promise<Record<string, unknown>> {
    const query = input.gateway
      ? `?gateway=${encodeURIComponent(input.gateway)}`
      : "";
    const extraHeaders: Record<string, string> = {};
    if (input.signature) {
      extraHeaders["X-Webhook-Signature"] = input.signature;
    }
    return this.request<Record<string, unknown>>(
      "POST",
      `/webhooks/ingest${query}`,
      input.payload,
      undefined,
      extraHeaders
    );
  }
}
