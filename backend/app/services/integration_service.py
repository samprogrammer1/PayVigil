import hashlib
import logging
import uuid
from datetime import datetime, timezone
from typing import Any

import httpx
from fastapi import HTTPException, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.integrations.gateways import get_gateway_adapter
from app.models.integration import IntegrationConfig
from app.services.audit_service import AuditService

logger = logging.getLogger(__name__)

SUPPORTED_CONNECTORS = {
    "simulated",
    "payu",
    "razorpay",
    "stripe",
    "slack_webhook",
    "generic_webhook",
    "custom_gateway",
}


class IntegrationCreateRequest(BaseModel):
    """Create or register a connector configuration."""

    name: str = Field(min_length=2, max_length=128)
    connector_type: str = Field(min_length=2, max_length=64)
    config: dict[str, Any] = Field(default_factory=dict)
    secret: str | None = Field(default=None, max_length=512)


class IntegrationResponse(BaseModel):
    """Public integration metadata (never exposes stored secrets)."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    name: str
    connector_type: str
    config_json: dict[str, Any]
    has_secret: bool
    is_active: bool
    health_status: str
    last_checked_at: datetime | None
    created_at: datetime


class IntegrationTestResponse(BaseModel):
    """Result of testing an integration connector."""

    id: uuid.UUID
    health_status: str
    message: str


class IntegrationService:
    """Manages tenant-scoped payment gateway and notification connectors."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def create(
        self,
        organization_id: uuid.UUID,
        actor_user_id: uuid.UUID | None,
        payload: IntegrationCreateRequest,
    ) -> IntegrationResponse:
        ctype = payload.connector_type.strip().lower()
        if ctype not in SUPPORTED_CONNECTORS:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    "Unsupported connector_type. Allowed: "
                    + ", ".join(sorted(SUPPORTED_CONNECTORS))
                ),
            )

        secret_digest = (
            hashlib.sha256(payload.secret.encode("utf-8")).hexdigest()
            if payload.secret
            else None
        )
        record = IntegrationConfig(
            organization_id=organization_id,
            name=payload.name.strip(),
            connector_type=ctype,
            config_json=payload.config,
            secret_hash_or_ref=secret_digest,
            health_status="UNKNOWN",
        )
        self.db.add(record)
        self.db.commit()
        self.db.refresh(record)
        AuditService(self.db).record(
            organization_id=organization_id,
            actor_user_id=actor_user_id,
            action="integration.create",
            resource_type="integration_config",
            resource_id=str(record.id),
            status="CREATED",
            details={"connector_type": ctype},
        )
        return self._to_response(record)

    def list_for_organization(
        self, organization_id: uuid.UUID
    ) -> list[IntegrationResponse]:
        stmt = (
            select(IntegrationConfig)
            .where(IntegrationConfig.organization_id == organization_id)
            .order_by(IntegrationConfig.created_at.desc())
        )
        return [self._to_response(r) for r in self.db.scalars(stmt).all()]

    def test_connection(
        self, organization_id: uuid.UUID, integration_id: uuid.UUID
    ) -> IntegrationTestResponse:
        record = self._get(organization_id, integration_id)
        now = datetime.now(timezone.utc)
        if record.connector_type in ("slack_webhook", "generic_webhook"):
            url = str(record.config_json.get("webhook_url", "")).strip()
            if not url.startswith(("http://", "https://")):
                record.health_status = "ERROR"
                record.last_checked_at = now
                self.db.commit()
                return IntegrationTestResponse(
                    id=record.id,
                    health_status="ERROR",
                    message="Missing or invalid webhook_url in config.",
                )
            record.health_status = "HEALTHY"
            record.last_checked_at = now
            self.db.commit()
            return IntegrationTestResponse(
                id=record.id,
                health_status="HEALTHY",
                message="Webhook connector configuration validated.",
            )

        adapter = get_gateway_adapter(record.connector_type)
        record.health_status = "HEALTHY"
        record.last_checked_at = now
        self.db.commit()
        return IntegrationTestResponse(
            id=record.id,
            health_status="HEALTHY",
            message=f"Gateway adapter '{adapter.name}' is registered and ready.",
        )

    def delete(
        self, organization_id: uuid.UUID, integration_id: uuid.UUID
    ) -> None:
        record = self._get(organization_id, integration_id)
        self.db.delete(record)
        self.db.commit()

    def dispatch_alert(
        self, organization_id: uuid.UUID, title: str, message: str
    ) -> None:
        """Best-effort Slack/webhook alert dispatch for configured connectors."""
        stmt = select(IntegrationConfig).where(
            IntegrationConfig.organization_id == organization_id,
            IntegrationConfig.is_active.is_(True),
            IntegrationConfig.connector_type.in_(
                ["slack_webhook", "generic_webhook"]
            ),
        )
        for conn in self.db.scalars(stmt).all():
            url = str(conn.config_json.get("webhook_url", "")).strip()
            if not url.startswith(("http://", "https://")):
                continue
            try:
                httpx.post(
                    url,
                    json={"text": f"*[PayMind AI] {title}*\n{message}"},
                    timeout=2.0,
                )
            except Exception as exc:
                logger.warning("Alert dispatch failed for %s: %s", conn.id, exc)

    def _get(
        self, organization_id: uuid.UUID, integration_id: uuid.UUID
    ) -> IntegrationConfig:
        stmt = select(IntegrationConfig).where(
            IntegrationConfig.id == integration_id,
            IntegrationConfig.organization_id == organization_id,
        )
        record = self.db.scalar(stmt)
        if record is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Integration not found.",
            )
        return record

    @staticmethod
    def _to_response(record: IntegrationConfig) -> IntegrationResponse:
        return IntegrationResponse(
            id=record.id,
            organization_id=record.organization_id,
            name=record.name,
            connector_type=record.connector_type,
            config_json=record.config_json,
            has_secret=bool(record.secret_hash_or_ref),
            is_active=record.is_active,
            health_status=record.health_status,
            last_checked_at=record.last_checked_at,
            created_at=record.created_at,
        )
