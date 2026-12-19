import uuid
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.user import RefreshSession, User


class UserRepository:
    """Data access layer for users and refresh sessions."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def get_by_id(self, user_id: uuid.UUID) -> User | None:
        return self.db.scalar(select(User).where(User.id == user_id))

    def get_by_email(self, email: str) -> User | None:
        normalized = email.strip().lower()
        return self.db.scalar(select(User).where(User.email == normalized))

    def create(self, email: str, hashed_password: str, full_name: str) -> User:
        user = User(
            email=email.strip().lower(),
            hashed_password=hashed_password,
            full_name=full_name.strip(),
        )
        self.db.add(user)
        self.db.flush()
        return user

    def create_refresh_session(
        self, user_id: uuid.UUID, jti: str, expires_at: datetime
    ) -> RefreshSession:
        session = RefreshSession(
            user_id=user_id,
            jti=jti,
            expires_at=expires_at,
        )
        self.db.add(session)
        self.db.flush()
        return session

    def get_refresh_session_by_jti(self, jti: str) -> RefreshSession | None:
        return self.db.scalar(
            select(RefreshSession).where(RefreshSession.jti == jti)
        )

    def revoke_refresh_session(self, session: RefreshSession) -> None:
        session.is_revoked = True
        self.db.flush()
