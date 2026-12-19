import uuid
from dataclasses import dataclass
from datetime import datetime, timezone

import jwt
from fastapi import Depends, Header, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.rbac import Permission, has_permission
from app.core.security import decode_token, hash_api_key
from app.models.user import User
from app.repositories.api_key_repository import ApiKeyRepository
from app.repositories.organization_repository import OrganizationRepository
from app.repositories.user_repository import UserRepository

bearer_scheme = HTTPBearer(auto_error=False)


@dataclass
class AuthContext:
    """Resolved tenant and RBAC context for the current request."""

    organization_id: uuid.UUID
    role_name: str
    user: User | None = None
    api_key_id: uuid.UUID | None = None


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    """Authenticate a user via Bearer JWT access token."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
        )

    try:
        payload = decode_token(credentials.credentials)
    except jwt.PyJWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired access token.",
        ) from exc

    if payload.get("type") != "access" or not payload.get("sub"):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid access token.",
        )

    try:
        user_id = uuid.UUID(payload["sub"])
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token subject.",
        ) from exc

    user = UserRepository(db).get_by_id(user_id)
    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found or inactive.",
        )
    return user


def get_org_context(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    x_api_key: str | None = Header(default=None, alias="X-API-Key"),
    x_organization_id: str | None = Header(
        default=None, alias="X-Organization-Id"
    ),
    db: Session = Depends(get_db),
) -> AuthContext:
    """Resolve organization context from X-API-Key or Bearer JWT + X-Organization-Id."""
    if x_api_key:
        api_key_repo = ApiKeyRepository(db)
        record = api_key_repo.get_by_hash(hash_api_key(x_api_key))
        if record is None or record.is_revoked:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or revoked API key.",
            )
        if record.expires_at is not None:
            expires_at = record.expires_at
            if expires_at.tzinfo is None:
                expires_at = expires_at.replace(tzinfo=timezone.utc)
            if expires_at <= datetime.now(timezone.utc):
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="API key has expired.",
                )
        if x_organization_id:
            try:
                requested_org_id = uuid.UUID(x_organization_id)
            except ValueError as exc:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Invalid X-Organization-Id header.",
                ) from exc
            if requested_org_id != record.organization_id:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="API key does not belong to the requested organization.",
                )
        record.last_used_at = datetime.now(timezone.utc)
        db.commit()
        return AuthContext(
            organization_id=record.organization_id,
            role_name=record.role_name,
            api_key_id=record.id,
        )

    user = get_current_user(credentials=credentials, db=db)
    if not x_organization_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="X-Organization-Id header is required.",
        )
    try:
        org_id = uuid.UUID(x_organization_id)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid X-Organization-Id header.",
        ) from exc

    membership = OrganizationRepository(db).get_membership(user.id, org_id)
    if membership is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied to this organization.",
        )
    return AuthContext(
        organization_id=org_id,
        role_name=membership.role.name,
        user=user,
    )


def require_permission(permission: Permission):
    """Dependency factory enforcing backend RBAC permissions."""

    def _checker(ctx: AuthContext = Depends(get_org_context)) -> AuthContext:
        if not has_permission(ctx.role_name, permission):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Missing required permission: {permission.value}",
            )
        return ctx

    return _checker
