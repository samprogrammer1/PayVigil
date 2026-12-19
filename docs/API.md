# PayMind AI — API Reference

Base Path: `/api/v1`

## Payment Lifecycle States

PayMind tracks every transaction across its complete lifecycle using idempotent updates (`POST /api/v1/transactions`) and lifecycle events (`POST /api/v1/transactions/events`):

| Stage | `internal_status` | `gateway_status` | `refund_status` | Meaning |
|---|---|---|---|---|
| 1. Initiated | `INITIATED` | `INITIATED` | `NONE` | Checkout/payment intent created |
| 2. Pending | `PENDING` | `PENDING` | `NONE` | Waiting for customer/gateway confirmation |
| 3. Success | `SUCCESS` | `SUCCESS` | `NONE` | Payment captured & order confirmed |
| 4. Mismatch | `PENDING` / `FAILED` | `SUCCESS` | `NONE` | Gateway captured funds, app DB stuck (`has_status_mismatch=true`) |
| 5. Failed | `FAILED` | `FAILED` | `NONE` | Payment failed or declined |
| 6. Refund Requested | `FAILED` | `SUCCESS` | `REQUESTED` | Human-approved refund initiated |
| 7. Refunded | `REFUNDED` | `REFUNDED` | `REFUNDED` | Refund confirmed via webhook or gateway sync |

## Health & Readiness

- `GET /api/v1/health` — Liveness probe.
- `GET /api/v1/ready` — Readiness probe checking PostgreSQL, Redis, and Qdrant.

## Authentication & 2FA

- `POST /api/v1/auth/register` — Register a new user.
- `POST /api/v1/auth/login` — Authenticate and receive `access_token` + `refresh_token` (or `requires_2fa: true` + `mfa_token` when 2FA is enabled).
- `POST /api/v1/auth/2fa/verify-login` — Complete login with `mfa_token` and 6-digit TOTP code.
- `GET /api/v1/auth/me` — Get current user profile and `totp_enabled` status.
- `POST /api/v1/auth/2fa/setup` — Generate TOTP secret and `otpauth_uri` for Google Authenticator / Authy.
- `POST /api/v1/auth/2fa/enable` — Verify 6-digit TOTP code and enable 2FA.
- `POST /api/v1/auth/2fa/disable` — Verify 6-digit TOTP code and disable 2FA.
- `POST /api/v1/auth/forgot-password` — Request a password reset email (SMTP or dev outbox).
- `POST /api/v1/auth/reset-password` — Reset password using a signed reset token.
- `POST /api/v1/auth/accept-invite` — Accept an organization email invite (registers user if needed).
- `POST /api/v1/auth/refresh` — Rotate a valid `refresh_token`.
- `POST /api/v1/auth/logout` — Revoke a `refresh_token`.

## Organizations

All endpoints require `Authorization: Bearer <access_token>`.

- `POST /api/v1/organizations` — Create an organization.
- `GET /api/v1/organizations` — List user's organizations.
- `GET /api/v1/organizations/{organization_id}` — Get organization details.
- `POST /api/v1/organizations/{organization_id}/members` — Add an existing user with RBAC role.
- `POST /api/v1/organizations/{organization_id}/invitations` — Send an email invitation link (works even before registration).

## API Keys

Authenticate with `Authorization: Bearer <token>` + `X-Organization-Id: <uuid>` or `X-API-Key: <raw_key>`.

- `POST /api/v1/api-keys` — Create an organization-scoped API key (returns `raw_key` once).
- `GET /api/v1/api-keys` — List organization API keys.
- `DELETE /api/v1/api-keys/{key_id}` — Revoke an API key.

## Transactions

- `GET /api/v1/transactions` — List transactions with filters (`gateway`, `gateway_status`, `internal_status`, `mismatch_only`, `search`, `limit`, `offset`).
- `GET /api/v1/transactions/{transaction_id}` — Get transaction details, events, and webhook deliveries (accepts UUID or `external_transaction_id`).
- `POST /api/v1/transactions` — Create or idempotently update a transaction across lifecycle stages.
- `POST /api/v1/transactions/events` — Record an idempotent payment lifecycle event.

## Webhooks

- `POST /api/v1/webhooks/ingest` — Ingest a signed webhook (`X-Webhook-Signature` HMAC-SHA256) with duplicate detection and automatic `refund_status = "REFUNDED"` updates.
- `POST /api/v1/webhooks/simulate` — Generate and ingest a signed **simulated** gateway webhook.
- `GET /api/v1/webhooks/events` — List webhook deliveries.
- `GET /api/v1/webhooks/events/{event_id}` — Get a webhook delivery by UUID or `event_id`.

## Gateways & Integrations

- `GET /api/v1/integrations` — List configured gateway/webhook connectors for the organization.
- `POST /api/v1/integrations` — Register a built-in (`payu`, `razorpay`, `stripe`, `simulated`) or universal (`custom_gateway`, `generic_webhook`) connector.
- `POST /api/v1/integrations/{integration_id}/test` — Validate connector configuration and health status.
- `POST /api/v1/integrations/{integration_id}/sync` — Query live transaction status from Stripe, Razorpay, PayU, or any `custom_gateway` (`status_url_template`).
- `DELETE /api/v1/integrations/{integration_id}` — Delete an integration configuration.

## Documents (RAG Knowledge Base)

- `POST /api/v1/documents/upload` — Upload, sanitize, chunk, and index a document into Qdrant (`payment_runbook`, `incident_knowledge`, `finance_policy`).
- `GET /api/v1/documents` — List indexed documents for the organization.
- `DELETE /api/v1/documents/{document_id}` — Delete a document and its Qdrant vectors.

## AI Assistant, Investigations & Embeddable Widget

- `POST /api/v1/ai/chat` — Answer payment operations questions grounded in organization-filtered Qdrant documents with source citations.
- `POST /api/v1/ai/investigations` — Run the LangGraph stateful investigation workflow and persist an `InvestigationReport`.
- `GET /api/v1/ai/investigations` — List investigation reports for the organization.
- `GET /api/v1/ai/investigations/{investigation_id}` — Get a specific investigation report.
- `POST /api/v1/ai/investigations/{investigation_id}/review` — Record human review (`APPROVED` or `REJECTED`) for an investigation report.
- `GET /api/v1/widget.js` — Embeddable floating AI support chatbot script for external websites and admin panels.

## Audit Logs

- `GET /api/v1/audit-logs` — List organization audit log entries (including MCP tool invocations).

## Reconciliation

- `POST /api/v1/reconciliation/upload` — Upload a settlement CSV and run deterministic reconciliation.
- `POST /api/v1/reconciliation/upload-async` — Queue a large settlement CSV for background reconciliation (`202 Accepted` + `job_id`).
- `GET /api/v1/reconciliation/jobs/{job_id}` — Check background reconciliation job status (`QUEUED`, `PROCESSING`, `COMPLETED`, `FAILED`).
- `GET /api/v1/reconciliation` — List reconciliation runs.
- `GET /api/v1/reconciliation/{run_id}` — Get reconciliation run summary and items.
- `GET /api/v1/reconciliation/{run_id}/exceptions` — List non-matched exception items for a run.
- `POST /api/v1/reconciliation/{run_id}/exceptions/{item_id}/review` — Resolve or ignore an exception item.

## Usage & SaaS

- `GET /api/v1/usage` — Get tenant-scoped AI/API usage summary and rate-limit quota status.
