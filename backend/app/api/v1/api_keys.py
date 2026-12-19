import uuid

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.deps import AuthContext, require_permission
from app.core.database import get_db
from app.core.rbac import Permission
from app.schemas.api_key import (
    ApiKeyCreate,
    ApiKeyCreatedResponse,
    ApiKeyResponse,
)
from app.services.api_key_service import ApiKeyService

router = APIRouter(prefix="/api-keys", tags=["API Keys"])


@router.post(
    "",
    response_model=ApiKeyCreatedResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_api_key(
    payload: ApiKeyCreate,
    ctx: AuthContext = Depends(require_permission(Permission.API_KEY_CREATE)),
    db: Session = Depends(get_db),
) -> ApiKeyCreatedResponse:
    """Create a new organization-scoped API key (returns raw key once)."""
    actor_id = ctx.user.id if ctx.user else None
    return ApiKeyService(db).create_key(
        organization_id=ctx.organization_id,
        actor_user_id=actor_id,
        payload=payload,
    )


@router.get("", response_model=list[ApiKeyResponse])
def list_api_keys(
    ctx: AuthContext = Depends(require_permission(Permission.API_KEY_READ)),
    db: Session = Depends(get_db),
) -> list[ApiKeyResponse]:
    """List API keys belonging to the current organization."""
    return ApiKeyService(db).list_keys(ctx.organization_id)


@router.delete("/{key_id}", response_model=ApiKeyResponse)
def revoke_api_key(
    key_id: uuid.UUID,
    ctx: AuthContext = Depends(require_permission(Permission.API_KEY_REVOKE)),
    db: Session = Depends(get_db),
) -> ApiKeyResponse:
    """Revoke an API key in the current organization."""
    return ApiKeyService(db).revoke_key(ctx.organization_id, key_id)
