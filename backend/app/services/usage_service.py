import uuid
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.usage import UsageRecord


class UsageService:
    """Tenant-scoped API and AI usage metering service."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def record_usage(
        self,
        organization_id: uuid.UUID,
        event_type: str,
        quantity: int = 1,
        metadata: dict[str, Any] | None = None,
    ) -> UsageRecord:
        record = UsageRecord(
            organization_id=organization_id,
            event_type=event_type,
            quantity=quantity,
            metadata_json=metadata or {},
        )
        self.db.add(record)
        self.db.commit()
        self.db.refresh(record)
        return record

    def get_summary(self, organization_id: uuid.UUID) -> dict[str, Any]:
        settings = get_settings()
        stmt = (
            select(
                UsageRecord.event_type,
                func.coalesce(func.sum(UsageRecord.quantity), 0),
            )
            .where(UsageRecord.organization_id == organization_id)
            .group_by(UsageRecord.event_type)
        )
        rows = self.db.execute(stmt).all()
        by_event_type = {event_type: int(total) for event_type, total in rows}
        return {
            "organization_id": str(organization_id),
            "deployment_mode": settings.DEPLOYMENT_MODE,
            "rate_limit_enabled": settings.is_rate_limit_enabled,
            "rate_limit_requests_per_minute": settings.RATE_LIMIT_REQUESTS_PER_MINUTE,
            "total_events": sum(by_event_type.values()),
            "by_event_type": by_event_type,
        }
