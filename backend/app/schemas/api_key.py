import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.core.rbac import RoleName


class ApiKeyCreate(BaseModel):
    """Create API key payload."""

    name: str = Field(min_length=1, max_length=128)
    role: RoleName = RoleName.DEVELOPER
    expires_at: datetime | None = None


class ApiKeyResponse(BaseModel):
    """Public API key metadata (never exposes raw key or hash)."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    name: str
    key_prefix: str
    role_name: str
    is_revoked: bool
    revoked_at: datetime | None
    last_used_at: datetime | None
    expires_at: datetime | None
    created_at: datetime


class ApiKeyCreatedResponse(ApiKeyResponse):
    """Returned once upon API key creation, including the plaintext key."""

    raw_key: str
