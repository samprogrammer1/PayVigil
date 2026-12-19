# PayMind AI — Security Architecture

## Core Security Controls (Planned & Implemented)

- **Environment-based Secrets:** Secrets (`SECRET_KEY`, database passwords, API keys) are loaded from environment variables and never committed to Git (`.env` is gitignored).
- **Tenant Isolation (Phase 2+):** All tenant-owned tables will include `organization_id` and enforce backend authorization checks.
- **API Keys (Phase 2+):** API keys will be hashed at rest and support instant revocation.
- **LLM Data Protection (Phase 5+):** Never send CVV, card numbers, payment credentials, API secrets, or auth tokens to LLMs. Untrusted documents and logs will be sanitized against prompt injection.
- **Read-Only AI & MCP (Phase 6–7):** Initial AI investigations and MCP tools are strictly read-only; no autonomous financial writes.
