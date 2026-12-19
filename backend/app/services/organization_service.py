import re
import uuid

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.rbac import Permission, RoleName, has_permission
from app.models.organization import Organization
from app.models.user import User
from app.repositories.organization_repository import OrganizationRepository
from app.repositories.user_repository import UserRepository
from app.schemas.organization import (
    AddMemberRequest,
    MembershipResponse,
    OrganizationCreate,
    OrganizationResponse,
)


def _slugify(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", name.strip().lower()).strip("-")
    return slug or f"org-{uuid.uuid4().hex[:8]}"


class OrganizationService:
    """Organization management and tenant-scoped membership service."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.orgs = OrganizationRepository(db)
        self.users = UserRepository(db)

    def create_organization(
        self, payload: OrganizationCreate, creator: User
    ) -> OrganizationResponse:
        slug = payload.slug or _slugify(payload.name)
        if self.orgs.get_by_slug(slug) is not None:
            slug = f"{slug}-{uuid.uuid4().hex[:6]}"

        org = self.orgs.create(name=payload.name, slug=slug)
        owner_role = self.orgs.get_or_create_role(RoleName.OWNER)
        self.orgs.create_membership(
            user_id=creator.id,
            organization_id=org.id,
            role_id=owner_role.id,
        )
        self.db.commit()
        self.db.refresh(org)
        return OrganizationResponse(
            id=org.id,
            name=org.name,
            slug=org.slug,
            is_active=org.is_active,
            created_at=org.created_at,
            role=RoleName.OWNER.value,
        )

    def list_user_organizations(
        self, user: User
    ) -> list[OrganizationResponse]:
        rows = self.orgs.list_for_user(user.id)
        return [
            OrganizationResponse(
                id=org.id,
                name=org.name,
                slug=org.slug,
                is_active=org.is_active,
                created_at=org.created_at,
                role=role_name,
            )
            for org, role_name in rows
        ]

    def get_organization(
        self, organization_id: uuid.UUID, user: User
    ) -> OrganizationResponse:
        membership = self.orgs.get_membership(user.id, organization_id)
        if membership is None:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied to this organization.",
            )
        org: Organization | None = self.orgs.get_by_id(organization_id)
        if org is None or not org.is_active:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Organization not found.",
            )
        return OrganizationResponse(
            id=org.id,
            name=org.name,
            slug=org.slug,
            is_active=org.is_active,
            created_at=org.created_at,
            role=membership.role.name,
        )

    def add_member(
        self,
        organization_id: uuid.UUID,
        payload: AddMemberRequest,
        actor: User,
    ) -> MembershipResponse:
        actor_membership = self.orgs.get_membership(actor.id, organization_id)
        if actor_membership is None or not has_permission(
            actor_membership.role.name, Permission.ORG_MANAGE_MEMBERS
        ):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient permissions to manage organization members.",
            )

        target_user = self.users.get_by_email(payload.email)
        if target_user is None or not target_user.is_active:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="No registered PayMind account found for this email. Ask them to register first.",
            )

        existing = self.orgs.get_membership(target_user.id, organization_id)
        if existing is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="User is already a member of this organization.",
            )

        role = self.orgs.get_or_create_role(payload.role)
        membership = self.orgs.create_membership(
            user_id=target_user.id,
            organization_id=organization_id,
            role_id=role.id,
        )
        self.db.commit()
        self.db.refresh(membership)
        return MembershipResponse(
            id=membership.id,
            user_id=target_user.id,
            organization_id=organization_id,
            email=target_user.email,
            full_name=target_user.full_name,
            role=role.name,
            is_active=membership.is_active,
            created_at=membership.created_at,
        )

    def invite_member(
        self,
        organization_id: uuid.UUID,
        payload: AddMemberRequest,
        actor: User,
    ) -> dict:
        from app.core.config import get_settings
        from app.core.security import create_action_token
        from app.services.email_service import EmailService

        if payload.role not in ALL_ROLES:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Unknown role '{payload.role}'.",
            )
        actor_membership = self.orgs.get_membership(actor.id, organization_id)
        if actor_membership is None or not has_permission(
            actor_membership.role.name, Permission.ORG_MANAGE_MEMBERS
        ):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient permissions to invite members.",
            )
        org = self.orgs.get_by_id(organization_id)
        if org is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Organization not found.",
            )
        invite_token = create_action_token(
            subject=payload.email,
            token_type="org_invite",
            expires_minutes=1440,
            extra_claims={"org_id": str(organization_id), "role": payload.role},
        )
        settings = get_settings()
        invite_url = f"{settings.FRONTEND_URL}/login?invite_token={invite_token}"
        delivery = EmailService().send_email(
            to_email=payload.email,
            subject=f"You are invited to {org.name} on PayMind AI",
            body=(
                f"{actor.full_name} invited you to join {org.name} as {payload.role}.\n"
                f"Accept invitation here: {invite_url}\n\nToken: {invite_token}"
            ),
        )
        result: dict = {
            "status": "invited",
            "email": payload.email,
            "role": payload.role,
            "mode": delivery["mode"],
        }
        if settings.APP_ENV in {"development", "test"} and delivery["mode"] == "dev_outbox":
            result["dev_invite_token"] = invite_token
        return result
