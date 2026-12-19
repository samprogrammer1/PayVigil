import uuid
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.api_key import ApiKey


class ApiKeyRepository:
    """Tenant-scoped data access layer for API keys."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def create(
        self,
        organization_id: uuid.UUID,
        created_by_user_id: uuid.UUID | None,
        name: str,
        key_prefix: str,
        key_hash: str,
        role_name: str,
        expires_at: datetime | None = None,
    ) -> ApiKey:
        api_key = ApiKey(
            organization_id=organization_id,
            created_by_user_id=created_by_user_id,
            name=name.strip(),
            key_prefix=key_prefix,
            key_hash=key_hash,
            role_name=role_name,
            expires_at=expires_at,
        )
        self.db.add(api_key)
        self.db.flush()
        return api_key

    def list_for_organization(
        self, organization_id: uuid.UUID
    ) -> list[ApiKey]:
        stmt = (
            select(ApiKey)
            .where(ApiKey.organization_id == organization_id)
            .order_by(ApiKey.created_at.desc())
        )
        return list(self.db.scalars(stmt).all())

    def get_for_organization(
        self, key_id: uuid.UUID, organization_id: uuid.UUID
    ) -> ApiKey | None:
        stmt = select(ApiKey).where(
            ApiKey.id == key_id,
            ApiKey.organization_id == organization_id,
        )
        return self.db.scalar(stmt)

    def get_by_hash(self, key_hash: str) -> ApiKey | None:
        return self.db.scalar(
            select(ApiKey).where(ApiKey.key_hash == key_hash)
        )

    def revoke(self, api_key: ApiKey) -> ApiKey:
        api_key.is_revoked = True
        api_key.revoked_at = datetime.now(timezone.utc)
        self.db.flush()
        return api_key
