import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.core.rbac import RoleName


class OrganizationCreate(BaseModel):
    """Create organization payload."""

    name: str = Field(min_length=2, max_length=255)
    slug: str | None = Field(
        default=None,
        min_length=2,
        max_length=128,
        pattern=r"^[a-z0-9-]+$",
    )


class OrganizationResponse(BaseModel):
    """Organization representation."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    slug: str
    is_active: bool
    created_at: datetime
    role: str | None = None


class AddMemberRequest(BaseModel):
    """Invite/add an existing user to an organization with a role."""

    email: EmailStr
    role: RoleName = RoleName.DEVELOPER


class MembershipResponse(BaseModel):
    """Organization membership representation."""

    id: uuid.UUID
    user_id: uuid.UUID
    organization_id: uuid.UUID
    email: EmailStr
    full_name: str
    role: str
    is_active: bool
    created_at: datetime
