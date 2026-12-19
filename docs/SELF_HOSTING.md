# PayMind AI — Self-Hosting Guide

PayMind AI can be deployed on your own infrastructure with Docker Compose and zero dependency on PayMind Cloud.

## 1. Prerequisites

- Docker Engine 24+
- Docker Compose v2+

## 2. Quick Installation

```bash
cp .env.example .env
```

Update `.env` with strong production secrets before starting:
- `SECRET_KEY` (e.g. `openssl rand -hex 32`)
- `WEBHOOK_SIGNING_SECRET` (e.g. `openssl rand -hex 32`)
- `POSTGRES_PASSWORD`
- `NEXT_PUBLIC_API_URL` (public URL of the backend `/api/v1`, e.g. `https://api.paymind.example.com/api/v1`)

### AI Provider Configuration (4 Variables)

| Provider | `AI_PROVIDER` | `AI_API_KEY` | `AI_MODEL` (optional) | `AI_BASE_URL` (optional) |
| :--- | :--- | :--- | :--- | :--- |
| Offline Local (Default) | `local` | *(empty)* | *(empty)* | *(empty)* |
| Google Gemini | `gemini` | `AIza...` | `gemini-3.5-flash-lite` | *(empty)* |
| OpenAI | `openai` | `sk-...` | `gpt-4o-mini` | *(empty)* |
| Groq / DeepSeek / Ollama | `openai` | `gsk_...` | `llama-3.3-70b-versatile` | `https://api.groq.com/openai/v1` |
| Anthropic Claude | `anthropic` | `sk-ant-...` | `claude-3-5-sonnet-latest` | *(empty)* |

Start the stack:

```bash
docker compose up -d --build
```

The backend container automatically runs `alembic upgrade head` on startup before serving traffic.

## 3. Health Checks & Ports

- Frontend: `http://localhost:3000`
- Backend API: `http://localhost:8000/api/v1/docs`
- Liveness: `GET http://localhost:8000/api/v1/health`
- Readiness (PostgreSQL, Redis, Qdrant): `GET http://localhost:8000/api/v1/ready`

## 4. Using External PostgreSQL, Redis, or Qdrant

Set `DATABASE_URL`, `REDIS_URL`, and/or `QDRANT_URL` in `.env` to point to your managed instances.

## 5. Backup & Restore

### PostgreSQL Backup

```bash
docker compose exec -T postgres pg_dump -U "${POSTGRES_USER:-paymind}" "${POSTGRES_DB:-paymind}" > paymind_backup_$(date +%Y%m%d).sql
```

### PostgreSQL Restore

```bash
cat paymind_backup_YYYYMMDD.sql | docker compose exec -T postgres psql -U "${POSTGRES_USER:-paymind}" "${POSTGRES_DB:-paymind}"
```

### Qdrant Snapshot Backup

```bash
docker compose exec qdrant tar czf - /qdrant/storage > qdrant_backup_$(date +%Y%m%d).tar.gz
```

## 6. Upgrading PayMind AI

1. Back up PostgreSQL and Qdrant (above).
2. Pull the latest code:
   ```bash
   git pull
   ```
3. Rebuild and restart containers (Alembic migrations run automatically via `backend/entrypoint.sh`):
   ```bash
   docker compose up -d --build
   ```
4. Verify readiness:
   ```bash
   curl -f http://localhost:8000/api/v1/ready
   ```
