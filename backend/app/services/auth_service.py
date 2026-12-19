import uuid
from datetime import datetime, timedelta, timezone

import jwt
from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import (
    create_access_token,
    create_action_token,
    create_mfa_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)
from app.core.totp import (
    generate_totp_secret,
    get_otpauth_uri,
    verify_totp_code,
)
from app.models.user import User
from app.repositories.organization_repository import OrganizationRepository
from app.repositories.user_repository import UserRepository
from app.schemas.auth import TokenResponse, TwoFactorSetupResponse
from app.services.email_service import EmailService


class AuthService:
    """Authentication and session lifecycle service."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.users = UserRepository(db)

    def register(
        self, email: str, password: str, full_name: str
    ) -> User:
        existing = self.users.get_by_email(email)
        if existing is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="An account with this email already exists.",
            )
        user = self.users.create(
            email=email,
            hashed_password=hash_password(password),
            full_name=full_name,
        )
        self.db.commit()
        self.db.refresh(user)
        return user

    def login(self, email: str, password: str) -> TokenResponse:
        user = self.users.get_by_email(email)
        if (
            user is None
            or not user.is_active
            or not verify_password(password, user.hashed_password)
        ):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid email or password.",
            )
        if user.totp_enabled and user.totp_secret:
            return TokenResponse(
                access_token="",
                refresh_token="",
                requires_2fa=True,
                mfa_token=create_mfa_token(str(user.id)),
            )
        tokens = self._issue_tokens(user.id)
        self.db.commit()
        return tokens

    def verify_2fa_login(self, mfa_token: str, code: str) -> TokenResponse:
        try:
            payload = decode_token(mfa_token)
        except jwt.InvalidTokenError as exc:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or expired 2FA challenge token.",
            ) from exc
        if payload.get("type") != "mfa" or "sub" not in payload:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid 2FA challenge token.",
            )
        user = self.users.get_by_id(uuid.UUID(payload["sub"]))
        if user is None or not user.is_active or not user.totp_enabled or not user.totp_secret:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="2FA is not active for this user.",
            )
        if not verify_totp_code(user.totp_secret, code):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid 6-digit authenticator code.",
            )
        tokens = self._issue_tokens(user.id)
        self.db.commit()
        return tokens

    def setup_2fa(self, user: User) -> TwoFactorSetupResponse:
        secret = generate_totp_secret()
        user.totp_secret = secret
        user.totp_enabled = False
        self.db.add(user)
        self.db.commit()
        return TwoFactorSetupResponse(
            secret=secret,
            otpauth_uri=get_otpauth_uri(secret, user.email),
        )

    def enable_2fa(self, user: User, code: str) -> bool:
        if not user.totp_secret:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Call 2FA setup first before enabling.",
            )
        if not verify_totp_code(user.totp_secret, code):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid 6-digit authenticator code.",
            )
        user.totp_enabled = True
        self.db.add(user)
        self.db.commit()
        return True

    def disable_2fa(self, user: User, code: str) -> bool:
        if not user.totp_enabled or not user.totp_secret:
            return False
        if not verify_totp_code(user.totp_secret, code):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid 6-digit authenticator code.",
            )
        user.totp_enabled = False
        user.totp_secret = None
        self.db.add(user)
        self.db.commit()
        return False

    def refresh(self, refresh_token: str) -> TokenResponse:
        payload = self._decode_refresh_payload(refresh_token)
        jti = payload["jti"]
        user_id = uuid.UUID(payload["sub"])

        session = self.users.get_refresh_session_by_jti(jti)
        if session is None or session.is_revoked:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Refresh token has been revoked or is invalid.",
            )

        expires_at = session.expires_at
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=timezone.utc)
        if expires_at <= datetime.now(timezone.utc):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Refresh token has expired.",
            )

        user = self.users.get_by_id(user_id)
        if user is None or not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="User account is inactive.",
            )

        # Rotate refresh token: revoke old session and issue a new pair.
        self.users.revoke_refresh_session(session)
        tokens = self._issue_tokens(user.id)
        self.db.commit()
        return tokens

    def logout(self, refresh_token: str) -> None:
        payload = self._decode_refresh_payload(refresh_token)
        session = self.users.get_refresh_session_by_jti(payload["jti"])
        if session is not None and not session.is_revoked:
            self.users.revoke_refresh_session(session)
            self.db.commit()

    def request_password_reset(self, email: str) -> dict:
        user = self.users.get_by_email(email)
        if user is None or not user.is_active:
            return {"status": "sent", "message": "If the account exists, a reset email has been queued."}
        token = create_action_token(
            subject=str(user.id),
            token_type="password_reset",
            expires_minutes=30,
        )
        settings = get_settings()
        reset_url = f"{settings.FRONTEND_URL}/login?reset_token={token}"
        delivery = EmailService().send_email(
            to_email=user.email,
            subject="PayMind AI — Password Reset",
            body=f"Use this link within 30 minutes to reset your password:\n{reset_url}\n\nToken: {token}",
        )
        result: dict = {"status": "sent", "mode": delivery["mode"]}
        if settings.APP_ENV in {"development", "test"} and delivery["mode"] == "dev_outbox":
            result["dev_reset_token"] = token
        return result

    def reset_password(self, token: str, new_password: str) -> None:
        try:
            payload = decode_token(token)
        except jwt.PyJWTError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid or expired password reset token.",
            ) from exc
        if payload.get("type") != "password_reset" or "sub" not in payload:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid password reset token.",
            )
        user = self.users.get_by_id(uuid.UUID(payload["sub"]))
        if user is None or not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="User account not found.",
            )
        user.hashed_password = hash_password(new_password)
        self.db.add(user)
        self.db.commit()

    def accept_invite(self, token: str, full_name: str, password: str) -> TokenResponse:
        try:
            payload = decode_token(token)
        except jwt.PyJWTError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid or expired invitation token.",
            ) from exc
        if payload.get("type") != "org_invite" or "org_id" not in payload:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid invitation token.",
            )
        email = payload["sub"]
        org_id = uuid.UUID(payload["org_id"])
        role_name = payload.get("role", "developer")

        user = self.users.get_by_email(email)
        if user is None:
            user = self.users.create(
                email=email,
                hashed_password=hash_password(password),
                full_name=full_name,
            )
            self.db.flush()

        orgs = OrganizationRepository(self.db)
        if orgs.get_membership(user.id, org_id) is None:
            role = orgs.get_or_create_role(role_name)
            orgs.create_membership(
                user_id=user.id,
                organization_id=org_id,
                role_id=role.id,
            )
        tokens = self._issue_tokens(user.id)
        self.db.commit()
        return tokens

    def _issue_tokens(self, user_id: uuid.UUID) -> TokenResponse:
        settings = get_settings()
        jti = uuid.uuid4().hex
        expires_at = datetime.now(timezone.utc) + timedelta(
            days=settings.REFRESH_TOKEN_EXPIRE_DAYS
        )
        self.users.create_refresh_session(
            user_id=user_id, jti=jti, expires_at=expires_at
        )
        access_token = create_access_token(subject=str(user_id))
        refresh_token = create_refresh_token(subject=str(user_id), jti=jti)
        return TokenResponse(
            access_token=access_token,
            refresh_token=refresh_token,
        )

    @staticmethod
    def _decode_refresh_payload(refresh_token: str) -> dict:
        try:
            payload = decode_token(refresh_token)
        except jwt.PyJWTError as exc:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or expired refresh token.",
            ) from exc
        if payload.get("type") != "refresh" or not payload.get("jti"):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid token type.",
            )
        return payload
