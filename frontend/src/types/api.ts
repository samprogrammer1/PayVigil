export interface TokenResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
}

export interface Organization {
  id: string;
  name: string;
  slug: string;
  is_active: boolean;
  created_at: string;
  role: string | null;
}

export interface ApiKey {
  id: string;
  organization_id: string;
  name: string;
  key_prefix: string;
  role_name: string;
  is_revoked: boolean;
  revoked_at: string | null;
  last_used_at: string | null;
  expires_at: string | null;
  created_at: string;
  raw_key?: string;
}

export interface Transaction {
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
  created_at: string;
  updated_at: string;
}

export interface PaymentEvent {
  id: string;
  event_id: string;
  event_type: string;
  gateway: string;
  gateway_status: string | null;
  internal_status: string | null;
  payload_json: Record<string, unknown>;
  occurred_at: string;
}

export interface TransactionDetail extends Transaction {
  events: PaymentEvent[];
  webhook_deliveries: WebhookDelivery[];
}

export interface WebhookDelivery {
  id: string;
  organization_id: string;
  transaction_id: string | null;
  external_transaction_id: string | null;
  gateway: string;
  event_id: string;
  event_type: string;
  signature_valid: boolean;
  processing_status: string;
  retry_count: number;
  error_message: string | null;
  received_at: string;
}

export interface InvestigationReport {
  id: string;
  organization_id: string;
  external_transaction_id: string | null;
  query: string;
  status: string;
  summary: string;
  confirmed_facts_json: string[];
  hypotheses_json: string[];
  recommended_steps_json: string[];
  evidence_json: Record<string, unknown>;
  sources_json: Array<{
    document_id: string;
    source: string;
    chunk_index: number;
    score: number;
    excerpt: string;
  }>;
  confidence_note: string;
  review_notes: string | null;
  reviewed_at: string | null;
  created_at: string;
}

export interface DocumentRecord {
  id: string;
  organization_id: string;
  title: string;
  source: string;
  document_type: string;
  content_type: string;
  chunk_count: number;
  created_at: string;
}

export interface ChatResponse {
  answer: string;
  has_sufficient_evidence: boolean;
  sources: Array<{
    document_id: string;
    document_type: string;
    source: string;
    chunk_index: number;
    score: number;
    excerpt: string;
  }>;
}

export interface ReconciliationItem {
  id: string;
  external_transaction_id: string;
  classification: string;
  internal_amount: string | null;
  settlement_amount: string | null;
  discrepancy_amount: string;
  currency: string;
  review_status: string;
  notes: string | null;
  ai_explanation: string | null;
}

export interface ReconciliationRun {
  id: string;
  source_filename: string;
  status: string;
  total_settlement_rows: number;
  matched_count: number;
  exception_count: number;
  total_internal_amount: string;
  total_settlement_amount: string;
  created_at: string;
  items?: ReconciliationItem[];
}

export interface AuditLogEntry {
  id: string;
  action: string;
  resource_type: string;
  resource_id: string | null;
  status: string;
  details_json: Record<string, unknown>;
  created_at: string;
}
