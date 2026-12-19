import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class RegisterRequest(BaseModel):
    """User registration payload."""

    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=1, max_length=255)


class LoginRequest(BaseModel):
    """User login payload."""

    email: EmailStr
    password: str


class RefreshRequest(BaseModel):
    """Refresh token rotation payload."""

    refresh_token: str


class LogoutRequest(BaseModel):
    """Logout payload to revoke a refresh session."""

    refresh_token: str


class TokenResponse(BaseModel):
    """Access and refresh token pair (or MFA challenge when 2FA is enabled)."""

    access_token: str = ""
    refresh_token: str = ""
    token_type: str = "bearer"
    requires_2fa: bool = False
    mfa_token: str | None = None


class TwoFactorSetupResponse(BaseModel):
    """TOTP secret and otpauth URI for authenticator app enrollment."""

    secret: str
    otpauth_uri: str


class TwoFactorCodeRequest(BaseModel):
    """6-digit TOTP verification code."""

    code: str = Field(min_length=6, max_length=12)


class TwoFactorLoginVerifyRequest(BaseModel):
    """Complete 2FA login using MFA challenge token and 6-digit TOTP code."""

    mfa_token: str
    code: str = Field(min_length=6, max_length=12)


class TwoFactorStatusResponse(BaseModel):
    """2FA enrollment status."""

    totp_enabled: bool


class ForgotPasswordRequest(BaseModel):
    """Request a password reset email."""

    email: EmailStr


class ResetPasswordRequest(BaseModel):
    """Reset password using a signed reset token."""

    token: str
    new_password: str = Field(min_length=8, max_length=128)


class AcceptInviteRequest(BaseModel):
    """Accept an organization invitation (creates account if needed)."""

    token: str
    full_name: str = Field(min_length=1, max_length=255)
    password: str = Field(min_length=8, max_length=128)


class UserResponse(BaseModel):
    """Public user representation (never exposes password hash or TOTP secret)."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: EmailStr
    full_name: str
    is_active: bool
    totp_enabled: bool = False
    created_at: datetime
