import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.rbac import RoleName
from app.models.organization import Membership, Organization, Role


class OrganizationRepository:
    """Data access layer for organizations, roles, and memberships."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def get_or_create_role(self, role_name: RoleName) -> Role:
        role = self.db.scalar(select(Role).where(Role.name == role_name.value))
        if role is None:
            role = Role(
                name=role_name.value,
                description=f"{role_name.value.replace('_', ' ').title()} role",
            )
            self.db.add(role)
            self.db.flush()
        return role

    def get_by_id(self, organization_id: uuid.UUID) -> Organization | None:
        return self.db.scalar(
            select(Organization).where(Organization.id == organization_id)
        )

    def get_by_slug(self, slug: str) -> Organization | None:
        return self.db.scalar(
            select(Organization).where(Organization.slug == slug)
        )

    def create(self, name: str, slug: str) -> Organization:
        org = Organization(name=name.strip(), slug=slug)
        self.db.add(org)
        self.db.flush()
        return org

    def list_for_user(
        self, user_id: uuid.UUID
    ) -> list[tuple[Organization, str]]:
        stmt = (
            select(Organization, Role.name)
            .join(Membership, Membership.organization_id == Organization.id)
            .join(Role, Role.id == Membership.role_id)
            .where(
                Membership.user_id == user_id,
                Membership.is_active.is_(True),
                Organization.is_active.is_(True),
            )
            .order_by(Organization.created_at.asc())
        )
        return list(self.db.execute(stmt).all())

    def get_membership(
        self, user_id: uuid.UUID, organization_id: uuid.UUID
    ) -> Membership | None:
        stmt = (
            select(Membership)
            .options(joinedload(Membership.role))
            .where(
                Membership.user_id == user_id,
                Membership.organization_id == organization_id,
                Membership.is_active.is_(True),
            )
        )
        return self.db.scalar(stmt)

    def create_membership(
        self,
        user_id: uuid.UUID,
        organization_id: uuid.UUID,
        role_id: uuid.UUID,
    ) -> Membership:
        membership = Membership(
            user_id=user_id,
            organization_id=organization_id,
            role_id=role_id,
        )
        self.db.add(membership)
        self.db.flush()
        return membership
