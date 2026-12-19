import uuid

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.security import generate_api_key
from app.repositories.api_key_repository import ApiKeyRepository
from app.schemas.api_key import (
    ApiKeyCreate,
    ApiKeyCreatedResponse,
    ApiKeyResponse,
)


class ApiKeyService:
    """Tenant-scoped API key lifecycle service."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.api_keys = ApiKeyRepository(db)

    def create_key(
        self,
        organization_id: uuid.UUID,
        actor_user_id: uuid.UUID | None,
        payload: ApiKeyCreate,
    ) -> ApiKeyCreatedResponse:
        raw_key, key_prefix, key_hash = generate_api_key()
        record = self.api_keys.create(
            organization_id=organization_id,
            created_by_user_id=actor_user_id,
            name=payload.name,
            key_prefix=key_prefix,
            key_hash=key_hash,
            role_name=payload.role.value,
            expires_at=payload.expires_at,
        )
        self.db.commit()
        self.db.refresh(record)
        return ApiKeyCreatedResponse(
            id=record.id,
            organization_id=record.organization_id,
            name=record.name,
            key_prefix=record.key_prefix,
            role_name=record.role_name,
            is_revoked=record.is_revoked,
            revoked_at=record.revoked_at,
            last_used_at=record.last_used_at,
            expires_at=record.expires_at,
            created_at=record.created_at,
            raw_key=raw_key,
        )

    def list_keys(self, organization_id: uuid.UUID) -> list[ApiKeyResponse]:
        records = self.api_keys.list_for_organization(organization_id)
        return [ApiKeyResponse.model_validate(r) for r in records]

    def revoke_key(
        self, organization_id: uuid.UUID, key_id: uuid.UUID
    ) -> ApiKeyResponse:
        record = self.api_keys.get_for_organization(key_id, organization_id)
        if record is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="API key not found in this organization.",
            )
        if not record.is_revoked:
            self.api_keys.revoke(record)
            self.db.commit()
            self.db.refresh(record)
        return ApiKeyResponse.model_validate(record)
