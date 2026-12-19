# PayMind AI — System Architecture

## Architectural Style

PayMind AI starts as a **modular monolith** built with FastAPI, SQLAlchemy 2, PostgreSQL, Redis, and Qdrant. Both **Self-hosted** and **Cloud SaaS** deployments run the exact same core application, configured via environment variables (`DEPLOYMENT_MODE=self_hosted|saas`).

## Backend Directory Layout

```text
backend/
├── app/
│   ├── api/v1/          # Versioned REST routers (/api/v1)
│   ├── core/            # Settings, structured logging, DB/Redis/Qdrant clients
│   ├── models/          # SQLAlchemy 2 ORM models
│   ├── schemas/         # Pydantic v2 request/response schemas
│   ├── repositories/    # Data access layer (tenant-scoped queries)
│   ├── services/        # Business logic
│   ├── integrations/    # Payment gateway & connector adapters
│   ├── reconciliation/  # Deterministic Python matching & exception engine
│   ├── ai/              # LLM abstraction, RAG (Qdrant), LangGraph agents, evals
│   ├── workers/         # Background job processors
│   └── main.py          # FastAPI app factory & lifespan
├── migrations/          # Alembic database migrations
└── tests/               # Pytest automated test suite
```

## Key Architectural Principles

1. **Tenant Isolation:** Every tenant-owned record carries `organization_id`, enforced in backend repositories/services (with PostgreSQL RLS evaluated in Phase 2+).
2. **Deterministic Finance:** All reconciliation math and matching run in deterministic Python code, never in an LLM.
3. **Evidence-Based AI:** LangGraph orchestrates read-only tool calls and Qdrant RAG retrieval with mandatory `organization_id` filters.
4. **No Direct AI DB Access:** AI agents and MCP tools only access controlled backend services.

## Architectural Risks & Decisions Needed Before Phase 2+

1. **Background Queue Choice:** Choose between `arq` (async Redis), `RQ`, or `Celery` for webhook retries, document ingestion, and reconciliation jobs.
2. **Async vs Sync SQLAlchemy:** Phase 1 uses sync SQLAlchemy (`psycopg2-binary`) for simplicity; decide whether to stay sync or migrate to `asyncpg` + `AsyncSession` before Phase 2/3 high-throughput webhook ingestion.
3. **Auth Token Strategy:** Decide between JWT access+refresh tokens (with Redis revocation list) vs opaque session tokens for web UI + API keys (`pm_live_...` / `pm_test_...`) for SDKs.
4. **PostgreSQL Row-Level Security (RLS):** Decide whether to enforce tenant isolation via application-layer repository filters alone in Phase 2 or add PostgreSQL RLS session variables (`SET LOCAL app.current_org_id`) from the start.
