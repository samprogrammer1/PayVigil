export interface PayMindOptions {
  apiKey: string;
  baseURL?: string;
  timeoutMs?: number;
  maxRetries?: number;
  backoffMs?: number;
  fetchImpl?: typeof fetch;
}

export interface TrackPaymentInput {
  transactionId: string;
  gateway: string;
  status: string;
  amount: number | string;
  currency: string;
  internalStatus?: string;
  gatewayReference?: string;
  refundStatus?: string;
  metadata?: Record<string, unknown>;
  idempotencyKey?: string;
}

export interface RecordEventInput {
  eventId: string;
  transactionId: string;
  eventType: string;
  gateway: string;
  gatewayStatus?: string;
  internalStatus?: string;
  payload?: Record<string, unknown>;
}

export interface TransactionRecord {
  id: string;
  organization_id: string;
  external_transaction_id: string;
  gateway: string;
  gateway_reference: string | null;
  gateway_status: string;
  internal_status: string;
  has_status_mismatch: boolean;
  amount: string;
  currency: string;
  refund_status: string;
  metadata_json: Record<string, unknown> | null;
  created_at: string;
  updated_at: string;
}

export interface PaymentEventRecord {
  id: string;
  organization_id: string;
  transaction_id: string | null;
  external_transaction_id: string;
  event_id: string;
  event_type: string;
  gateway: string;
  gateway_status: string | null;
  internal_status: string | null;
  payload_json: Record<string, unknown>;
  occurred_at: string;
  created_at: string;
}
