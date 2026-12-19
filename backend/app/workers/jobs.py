import json
import logging
import uuid
from datetime import datetime, timezone
from typing import Any

import redis

from app.core.config import get_settings
from app.core.database import SessionLocal
from app.services.reconciliation_service import ReconciliationService

logger = logging.getLogger(__name__)

_LOCAL_JOBS: dict[str, dict[str, Any]] = {}


def _redis_client() -> redis.Redis | None:
    try:
        client = redis.from_url(
            get_settings().REDIS_URL,
            decode_responses=True,
            socket_connect_timeout=1.0,
        )
        client.ping()
        return client
    except Exception:
        return None


def set_job_state(job_id: str, organization_id: uuid.UUID, data: dict[str, Any]) -> None:
    payload = {
        "job_id": job_id,
        "organization_id": str(organization_id),
        "updated_at": datetime.now(timezone.utc).isoformat(),
        **data,
    }
    client = _redis_client()
    if client is not None:
        try:
            client.setex(f"paymind:job:{job_id}", 86400, json.dumps(payload))
            return
        except Exception:
            pass
    _LOCAL_JOBS[job_id] = payload


def get_job_state(job_id: str, organization_id: uuid.UUID) -> dict[str, Any] | None:
    client = _redis_client()
    raw: dict[str, Any] | None = None
    if client is not None:
        try:
            text = client.get(f"paymind:job:{job_id}")
            if text:
                raw = json.loads(text)
        except Exception:
            raw = None
    if raw is None:
        raw = _LOCAL_JOBS.get(job_id)
    if raw is None or raw.get("organization_id") != str(organization_id):
        return None
    return raw


def run_reconciliation_job(
    job_id: str,
    organization_id: uuid.UUID,
    actor_user_id: uuid.UUID | None,
    actor_api_key_id: uuid.UUID | None,
    filename: str,
    raw_bytes: bytes,
) -> None:
    """Execute deterministic CSV reconciliation in a background task."""
    set_job_state(job_id, organization_id, {"status": "PROCESSING", "filename": filename})
    db = SessionLocal()
    try:
        result = ReconciliationService(db).upload_and_reconcile(
            organization_id=organization_id,
            actor_user_id=actor_user_id,
            actor_api_key_id=actor_api_key_id,
            filename=filename,
            raw_bytes=raw_bytes,
        )
        set_job_state(
            job_id,
            organization_id,
            {
                "status": "COMPLETED",
                "filename": filename,
                "run_id": str(result.id),
                "total_rows": result.total_rows,
                "matched_count": result.matched_count,
                "exception_count": result.exception_count,
            },
        )
    except Exception as exc:
        logger.exception("Background reconciliation job %s failed", job_id)
        set_job_state(
            job_id,
            organization_id,
            {"status": "FAILED", "filename": filename, "error": str(exc)},
        )
    finally:
        db.close()
