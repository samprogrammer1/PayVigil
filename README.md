# PayMind AI

Open-source (MIT) AI-powered Payment Intelligence, Monitoring & Reconciliation Platform — built for developers, payment ops, and finance teams.

## Key Capabilities

- **Full Payment Lifecycle Tracking:** Track `INITIATED → PENDING → SUCCESS / FAILED → REFUNDED` across multiple gateways per organization, with automatic mismatch and duplicate webhook detection.
- **Universal Gateway Support:** Built-in **PayU**, **Razorpay**, **Stripe**, **Simulated** adapters plus **Universal Custom Gateway** (`status_url_template` + webhook ingestion) for 100+ gateways.
- **LangGraph + Qdrant AI Investigations:** Evidence-grounded root-cause analysis with strict tenant isolation, PII masking, human review, and an embeddable `/api/v1/widget.js` chatbot.
- **Deterministic Finance Reconciliation:** Python `Decimal` CSV reconciliation (sync & Redis-backed async jobs) for missing settlements, duplicates, and fee mismatches.
- **Multi-Language SDKs & MCP:** Official clients for **Node.js, Python, Java, Go, PHP, cURL** plus a read-only **MCP Server** (9 tools).
- **Security First:** Multi-tenant RBAC, **TOTP 2FA** (Google Authenticator / Authy QR), SHA-256 API keys, HMAC webhook verification, and SMTP / dev-outbox invites & password reset.

## Quickstart (Self-Hosted Docker Compose)

### 1. Configure Environment

```bash
cp .env.example .env
```

### 2. Start All Services

```bash
docker compose up -d --build
```

This starts:
- `postgres` (PostgreSQL 16) on port `5432`
- `redis` (Redis 7) on port `6379`
- `qdrant` (Qdrant v1.12.5) on port `6333`
- `backend` (FastAPI) on port `8000`
- `frontend` (Next.js) on port `3000`

### 3. Verify Health & Docs

- Frontend Landing Page: `http://localhost:3000`
- Workspace Dashboard: `http://localhost:3000/dashboard`
- Liveness: `GET http://localhost:8000/api/v1/health`
- Readiness: `GET http://localhost:8000/api/v1/ready`
- Swagger API Docs: `http://localhost:8000/api/v1/docs`

### 4. Local Tests

```bash
backend/.venv/bin/pytest backend/tests -v
```

## SDKs

- Node.js / TypeScript: [`sdk/nodejs`](sdk/nodejs)
- Python: [`sdk/python`](sdk/python)
- Java 11+: [`sdk/java/PayMindClient.java`](sdk/java/PayMindClient.java)
- Go: [`sdk/go/paymind.go`](sdk/go/paymind.go)
- PHP: [`sdk/php/PayMindClient.php`](sdk/php/PayMindClient.php)

## Documentation

- [Self-Hosting Guide](docs/SELF_HOSTING.md)
- [API Reference](docs/API.md)
- [Architecture](docs/ARCHITECTURE.md)
- [Security](docs/SECURITY.md)
- [Project Status](docs/PROJECT_STATUS.md)
- [Development Roadmap](docs/DEVELOPMENT_ROADMAP.md)
- [License (MIT)](LICENSE)
# PayVigil
